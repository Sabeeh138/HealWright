"""Try it: live heals on public test-automation practice sites, run by the local engine.

GET  /api/v1/live/sites                    the practice sites and their ready-made tests
POST /api/v1/live/runs                     {site, test, mutation, watch, pace, narration}
GET  /api/v1/live/runs/{id}?since=&events_since=   status, phase, new lines and events, reports
GET  /api/v1/live/runs/{id}/frame          the latest frame of the test's browser (JPEG)
GET  /api/v1/live/current                  the run in progress, if any

The engine runs on the user's own machine (``healwright serve``); the web app (local or
the hosted site) only displays what it reports. A run is exactly ``healwright live``
(``live.runner.run_live``) with three phases: a normal run, the changed page WITHOUT
HealWright, the changed page WITH HealWright. The page receives, unmodified:

- the runner's own output lines (what the terminal shows);
- the director's structured events (``captions-*.jsonl``: stage headlines and every engine
  event with its engine time), the same data as the panel inside the tested page;
- frames of the test's browser from Chrome's own screencast;
- the runner's summaries (report cards, heal events, patches).

Only the listed practice sites, each built for test-automation practice, with their
public demo accounts; never real data, payments or orders. One run at a time (409
LIVE_BUSY). Off in public mode (403 LIVE_DISABLED): it drives a browser on this machine.
"""

from __future__ import annotations

import logging
import random
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query, Response
from fastapi import Path as PathParam
from pydantic import BaseModel, ConfigDict, StringConstraints
from ulid import ULID

from healwright.api.errors import ApiError

log = logging.getLogger("healwright.api.live")

SITES: list[dict[str, Any]] = [
    {
        "id": "saucedemo",
        "name": "Sauce Demo",
        "url": "https://www.saucedemo.com",
        "about": "A demo shop made for practising test automation. Uses its public demo "
        "login (standard_user / secret_sauce). Nothing can be bought.",
        "tests": [
            {
                "id": "saucedemo-cart",
                "label": "Add the Sauce Labs Backpack to the cart",
                "flow": "flows/saucedemo_cart.py",
                "target": "the product page's 'Add to cart' button",
            },
            {
                "id": "saucedemo-login",
                "label": "Log in with the public demo account",
                "flow": "flows/saucedemo_login.py",
                "target": "the 'Login' button",
            },
        ],
    },
]
TESTS: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {
    t["id"]: (site, t) for site in SITES for t in site["tests"]
}
GENERATED = Path("flows") / "generated"
NOT_GREEN = (
    "The test did not pass on the unchanged site, so nothing was changed or healed. "
    "The site may be down or slow; try again in a minute."
)

Ulid = Annotated[str, PathParam(pattern=r"^[0-9A-HJKMNP-TV-Z]{26}$")]
Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,40}$")]


class LiveBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # a saucedemo.com page: the engine maps it to a ready-made test (live.saucedemo)
    url: Annotated[str, StringConstraints(max_length=300)] | None = None
    # both omitted and no url: the engine picks a test
    site: Slug | None = None
    test: Slug | None = None
    mutation: Literal["rename", "distractor", "regression", "all"] = "all"
    watch: bool = True  # the test runs in a visible Chrome window on this machine
    pace: Literal["slow", "normal", "fast"] = "normal"
    narration: Literal["ai", "template"] = "ai"


@dataclass
class LiveRun:
    id: str
    site: dict[str, Any]
    test: dict[str, Any]
    mutation: str
    watch: bool
    pace: str
    stream_dir: Path
    stage: str = "queued"  # queued, running, done, error
    phase: str = "Queued"
    scenario: str = ""
    lines: list[str] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)
    summaries: list[dict[str, Any]] = field(default_factory=list)
    flow_code: str = ""
    exit_code: int | None = None
    error: str | None = None
    started_at: float = field(default_factory=time.time)
    finished_at: float | None = None

    def public(self, since: int = 0, events_since: int = 0) -> dict[str, Any]:
        return {
            "id": self.id,
            "site": {k: self.site[k] for k in ("id", "name", "url", "about")},
            "test": self.test,
            "mutation": self.mutation,
            "watch": self.watch,
            "pace": self.pace,
            "stage": self.stage,
            "running": self.stage not in ("done", "error"),
            "phase": self.phase,
            "scenario": self.scenario,
            "started_at": self.started_at,
            "elapsed_s": round((self.finished_at or time.time()) - self.started_at, 1),
            "lines_total": len(self.lines),
            "lines": self.lines[since:],
            "events_total": len(self.events),
            "events": self.events[events_since:],
            "has_frame": (self.stream_dir / "latest.jpg").is_file(),
            "flow_code": self.flow_code,
            "summaries": self.summaries,
            "exit_code": self.exit_code,
            "error": self.error,
        }


class _Sink:
    """A text stream that turns the runner's output into lines and tracks the phase."""

    PHASES = (
        ("[1/3]", "normal"),
        ("[2/3]", "without"),
        ("[3/3]", "with"),
        ("Combined report", "complete"),
    )

    def __init__(self, run: LiveRun) -> None:
        self.run = run
        self.buf = ""

    def write(self, text: str) -> int:
        self.buf += text
        while "\n" in self.buf:
            line, self.buf = self.buf.split("\n", 1)
            self._line(line)
        return len(text)

    def flush(self) -> None:
        return None

    def close(self) -> None:
        if self.buf:
            self._line(self.buf)
            self.buf = ""

    def _line(self, line: str) -> None:
        self.run.lines.append(line.rstrip())
        for marker, phase in self.PHASES:
            if marker in line:
                self.run.phase = phase
        if line.startswith("##### Scenario"):
            self.run.scenario = line.strip("# ").strip()


class LiveLab:
    def __init__(
        self,
        repo_root: Path,
        work_root: Path,
        *,
        runner: Callable[..., int] | None = None,
    ) -> None:
        self.repo_root = repo_root
        self.work_root = work_root
        self._runner = runner
        self._lock = threading.Lock()
        self._runs: dict[str, LiveRun] = {}
        self._active: str | None = None
        self._last_site: str | None = None
        self._random = random.Random()

    def get(self, run_id: str) -> LiveRun:
        run = self._runs.get(run_id)
        if run is None:
            raise ApiError(404, "NOT_FOUND", f"no live run {run_id}")
        return run

    def current(self) -> LiveRun | None:
        run = self._runs.get(self._active or "")
        return run if run is not None and run.stage not in ("done", "error") else None

    def pick(self) -> tuple[dict[str, Any], dict[str, Any]]:
        """A random site (never the previous run's when another exists), then a random test."""
        sites = [s for s in SITES if s["id"] != self._last_site] or SITES
        site = self._random.choice(sites)
        return site, self._random.choice(site["tests"])

    def start(self, body: LiveBody) -> LiveRun:
        plan = None
        if body.url is not None:
            plan = sauce_plan(body.url)
            site, test = (
                TESTS["saucedemo-cart"][0],
                {
                    "id": f"url-{plan.page}",
                    "label": plan.label,
                    "target": plan.target,
                    "start_url": plan.url,
                    "note": plan.note,
                },
            )
        elif body.site is None and body.test is None:
            site, test = self.pick()
        else:
            found = TESTS.get(body.test or "")
            if found is None or found[0]["id"] != body.site:
                raise ApiError(404, "NOT_FOUND", f"no test {body.test} for site {body.site}")
            site, test = found
        with self._lock:
            if self.current() is not None:
                raise ApiError(
                    409,
                    "LIVE_BUSY",
                    "Another heal is in progress. Please try again in a few minutes.",
                )
            run_id = str(ULID())
            if plan is not None:  # write the test for this URL (literal selectors, our code)
                folder = self.repo_root / GENERATED
                folder.mkdir(parents=True, exist_ok=True)
                name = f"test_{run_id.lower()}.py"
                (folder / name).write_text(plan.source, encoding="utf-8")
                test["flow"] = (GENERATED / name).as_posix()
            run = LiveRun(
                id=run_id,
                site=site,
                test=test,
                mutation=body.mutation,
                watch=body.watch,
                pace=body.pace,
                stream_dir=self.work_root / run_id,
                flow_code=(self.repo_root / test["flow"]).read_text(encoding="utf-8"),
            )
            self._runs[run.id] = run
            self._active = run.id
            self._last_site = site["id"]
        threading.Thread(target=self._execute, args=(run, body.narration), daemon=True).start()
        return run

    def _execute(self, run: LiveRun, narration: str) -> None:
        sink = _Sink(run)

        def on_caption(phase: str, line: dict[str, Any]) -> None:
            run.events.append({"phase": phase, "scenario": run.scenario, **line})

        try:
            run.stage, run.phase = "running", "normal"
            runner = self._runner or _default_runner()
            run.exit_code = runner(
                run.site["url"],
                Path(run.test["flow"]),
                run.mutation,
                watch=run.watch,
                pace=run.pace,
                narration=narration,
                out=sink,
                collect=run.summaries,
                stream_dir=None if run.watch else run.stream_dir,  # headless: stream frames
                on_caption=on_caption,
            )
            sink.close()
            if run.exit_code == 2:
                run.error, run.stage = NOT_GREEN, "error"
            else:
                run.stage, run.phase = "done", "complete"
        except Exception as exc:
            sink.close()
            log.exception("live run %s failed", run.id)
            run.error = f"{type(exc).__name__}: {str(exc)[:200]}"
            run.stage = "error"
        finally:
            run.finished_at = time.time()


def _default_runner() -> Callable[..., int]:
    from healwright.live.runner import run_live

    return run_live


def sauce_plan(url: str) -> Any:
    from healwright.live.saucedemo import UrlError, plan_for_url

    try:
        return plan_for_url(url)
    except UrlError as exc:
        raise ApiError(422, "BAD_URL", str(exc)) from exc


def live_router(lab: LiveLab, *, public: bool) -> APIRouter:
    r = APIRouter()

    def allowed() -> None:
        if public:
            raise ApiError(
                403,
                "LIVE_DISABLED",
                "Live heals drive a browser on the host machine; they are off on the public demo.",
            )

    @r.get("/live/sites")
    def sites() -> dict[str, Any]:
        items = [
            {**{k: v for k, v in s.items() if k != "tests"}, "tests": [
                {k: t[k] for k in ("id", "label", "target")} for t in s["tests"]
            ]}
            for s in SITES
        ]  # fmt: skip
        return {"items": items, "enabled": not public}

    @r.get("/live/plan")
    def plan(url: Annotated[str, Query(max_length=300)]) -> dict[str, Any]:
        """Which test a saucedemo.com URL maps to (shown before the run starts)."""
        p = sauce_plan(url)
        return {"url": p.url, "page": p.page, "label": p.label, "target": p.target, "note": p.note}

    @r.get("/live/current")
    def current() -> dict[str, Any]:
        allowed()
        run = lab.current()
        return {"run": run.public(len(run.lines), len(run.events)) if run else None}

    @r.post("/live/runs", status_code=202)
    def start(body: LiveBody) -> dict[str, Any]:
        allowed()
        return lab.start(body).public()

    @r.get("/live/runs/{run_id}")
    def get(
        run_id: Ulid,
        since: Annotated[int, Query(ge=0)] = 0,
        events_since: Annotated[int, Query(ge=0)] = 0,
    ) -> dict[str, Any]:
        allowed()
        return lab.get(run_id).public(since, events_since)

    @r.get("/live/runs/{run_id}/frame")
    def frame(run_id: Ulid) -> Response:
        allowed()
        path = lab.get(run_id).stream_dir / "latest.jpg"
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise ApiError(404, "NOT_FOUND", "no frame yet") from exc
        return Response(data, media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    return r


__all__ = ["SITES", "TESTS", "LiveBody", "LiveLab", "LiveRun", "live_router"]
