"""``healwright live``: break a real page in our own browser, watch HealWright heal it.

1. Run the flow once green (record mode) to record baselines (a private folder).
2. Run it again in heal mode with the chaos injector active (``pytest_plugin``),
   in watch mode headed, maximised, slowed down, with on-page overlays.
3. Print the verdict, the timings and the generated patch, and check the result
   against what the mutation demands:
   rename      must heal;
   distractor  must heal to the REAL button (renamed ``cta-7f3a``) or stay red,
               never to the look-alike (id ending ``-v2``);
   regression  must stay red (no heal, test fails).

Only the page in our browser changes; the site itself is never modified. Runs are
rate-limited (``MIN_GAP_S`` between two runs) to be polite to public practice sites.
"""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, TextIO

from ulid import ULID

from healwright.live.show import build_report
from healwright.models import HealEvent

MUTATIONS = ("rename", "distractor", "regression")
REAL_TARGET_ID = "cta-7f3a"  # chaos.js renames the real target to this
LOOKALIKE_SUFFIX = "-v2"  # and gives the look-alike its old id plus this
MIN_GAP_S = 5.0
RUN_TIMEOUT_S = 600
RECORD_RUNS = 2
PACES = ("slow", "normal", "fast")


def flow_constant(flow: Path, name: str) -> str | None:
    """A module-level string constant of the flow file, if any (read, not imported)."""
    tree = ast.parse(flow.read_text(encoding="utf-8"))
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == name for t in node.targets)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        ):
            return node.value.value
    return None


def flow_target(flow: Path) -> str | None:
    """The flow file's ``CHAOS_TARGET = "<selector>"`` constant, if any."""
    return flow_constant(flow, "CHAOS_TARGET")


def wording_file(flow: Path) -> Path:
    """The caption cache that sits next to the flow (``<flow>.wording.json``)."""
    return flow.with_name(flow.stem + ".wording.json")


def expectation(mutation: str, passed: bool, events: list[HealEvent]) -> tuple[bool, str]:
    """Does the outcome meet what the mutation demands? (``met``, explanation)."""
    healed = [e for e in events if e.decision.status == "healed"]
    chosen_ids = [
        (e.decision.chosen.fingerprint.attributes.get("id", "") if e.decision.chosen else "")
        for e in healed
    ]
    if mutation == "rename":
        ok = passed and bool(healed)
        return ok, "healed and the test passed" if ok else "expected a heal and a green test"
    if mutation == "distractor":
        if any(i.endswith(LOOKALIKE_SUFFIX) for i in chosen_ids):
            return False, "FALSE HEAL: healed to the look-alike"
        if healed and passed and all(i == REAL_TARGET_ID for i in chosen_ids):
            return True, "healed to the real (renamed, moved) button; look-alike rejected"
        if not healed and not passed:
            return True, "stayed red (no heal): safe"
        return False, f"unexpected: passed={passed}, healed to ids {chosen_ids}"
    ok = not healed and not passed
    return ok, "stayed red (no heal): the regression is reported" if ok else "FALSE HEAL"


def _pytest_cmd(flow: Path, url: str, extra: list[str]) -> list[str]:
    return [
        sys.executable,
        "-m",
        "pytest",
        str(flow),
        "-q",
        "-p",
        "no:cacheprovider",
        "-p",
        "healwright.live.pytest_plugin",
        "--base-url",
        url,
        "-o",
        f"timeout={RUN_TIMEOUT_S - 20}",
        *extra,
    ]


class _CaptionPrinter:
    """Prints the director's live commentary as it happens: stage headlines and every
    backend event (with its engine time), exactly what the on-page panel shows."""

    def __init__(
        self,
        captions: Path,
        out: TextIO,
        phase: str = "",
        on_caption: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> None:
        self.captions = captions
        self.out = out
        self.seen = 0
        self.phase = phase
        self.on_caption = on_caption

    def poll(self) -> None:
        try:
            lines = self.captions.read_text(encoding="utf-8").splitlines()
        except OSError:
            return
        for raw in lines[self.seen :]:
            try:
                c = json.loads(raw)
            except ValueError:
                continue
            if self.on_caption is not None:
                self.on_caption(self.phase, c)
            if "event" in c:
                self.out.write(f"    {c['t']}  {c['event']}\n")
                if c.get("tech"):
                    for tech in str(c["tech"]).splitlines():
                        self.out.write(f"             {tech}\n")
            else:
                self.out.write(f"\n  [{c['step']}] {c['stage']}: {c['caption']}\n")
        self.seen = len(lines)
        self.out.flush()


def _run(
    cmd: list[str],
    env: dict[str, str],
    log: Path,
    captions: Path | None = None,
    out: TextIO = sys.stdout,
    phase: str = "",
    on_caption: Callable[[str, dict[str, Any]], None] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run one pytest subprocess; while it runs, print the director's captions."""
    with log.open("w", encoding="utf-8", errors="replace") as fh:
        proc = subprocess.Popen(cmd, env=env, stdout=fh, stderr=subprocess.STDOUT)
        printer = (
            _CaptionPrinter(captions, out, phase, on_caption) if captions is not None else None
        )
        deadline = time.monotonic() + RUN_TIMEOUT_S
        try:
            while proc.poll() is None:
                if printer is not None:
                    printer.poll()
                if time.monotonic() > deadline:
                    proc.kill()
                    break
                time.sleep(0.25)
            proc.wait(timeout=30)
        finally:
            if proc.poll() is None:
                proc.kill()
        if printer is not None:
            printer.poll()
    text = log.read_text(encoding="utf-8", errors="replace")
    return subprocess.CompletedProcess(cmd, proc.returncode, text, "")


def _rate_limit(stamp: Path, out: TextIO) -> None:
    try:
        last = float(stamp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        last = 0.0
    wait = MIN_GAP_S - (time.time() - last)
    if wait > 0:
        out.write(f"(rate limit: waiting {wait:.0f} s before touching the site again)\n")
        time.sleep(wait)
    stamp.parent.mkdir(parents=True, exist_ok=True)
    stamp.write_text(str(time.time()), encoding="utf-8")


def _label(event: HealEvent) -> str:
    c = event.decision.chosen
    if c is None:
        return "-"
    fp = c.fingerprint
    ident = fp.attributes.get("id")
    return (
        f"{fp.tag} {fp.accessible_name!r}"
        + (f" #{ident}" if ident else "")
        + f" (score {c.score:.2f})"
    )


def _live_once(
    url: str,
    flow: Path,
    mutation: str,
    *,
    watch: bool = False,
    target: str | None = None,
    pace: str = "slow",
    narration: str = "ai",
    video_dir: Path | None = None,
    out: TextIO = sys.stdout,
    stream_dir: Path | None = None,
    on_caption: Callable[[str, dict[str, Any]], None] | None = None,
) -> tuple[int, dict[str, Any]]:
    """Returns 0 when the outcome meets the mutation's expectation, 1 when not, 2 on setup errors."""
    from healwright.config import load_settings
    from healwright.store.index import load_run, run_ids

    if mutation not in MUTATIONS:
        out.write(f"unknown mutation {mutation!r}; choose from {', '.join(MUTATIONS)}\n")
        return 2, {}
    if pace not in PACES:
        out.write(f"unknown pace {pace!r}; choose from {', '.join(PACES)}\n")
        return 2, {}
    if not flow.is_file():
        out.write(f"flow file not found: {flow}\n")
        return 2, {}
    selector = target or flow_target(flow)
    if not selector:
        out.write("no target: pass --target <selector> or set CHAOS_TARGET in the flow file\n")
        return 2, {}
    settings = load_settings()
    artifacts = settings.artifact_dir.resolve()
    work = artifacts / "live" / str(ULID())
    work.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("HEALWRIGHT_")}
    env.update(
        {
            "HEALWRIGHT_BASELINE_DIR": str(work / "baselines"),  # never the committed store
            "HEALWRIGHT_ARTIFACT_DIR": str(artifacts),  # heal events show up in the web app
            "HEALWRIGHT_LIVE_TIMEOUT_MS": "5000",
            "PYTHONIOENCODING": "utf-8",
        }
    )
    view = ["--headed"] if watch else []
    if watch:
        env["HEALWRIGHT_LIVE_WATCH"] = "1"
    # paced commentary also without a visible browser when the page is streamed to the web app
    paced = watch or stream_dir is not None
    if stream_dir is not None:  # live frames of the test's page (Chrome screencast)
        stream_dir.mkdir(parents=True, exist_ok=True)
        env["HEALWRIGHT_LIVE_FRAMES"] = str(stream_dir.resolve())
    out.write(
        f"HealWright live: {url}  flow {flow}  target {selector!r}  mutation {mutation}"
        + (f"  pace {pace}" if watch else "")
        + "\n"
    )

    # 1. green runs: record baselines. Two runs, like the benchmark and the demo runner: a
    # step seen twice gets a "strong" contract when it changes the URL or calls the server
    # (one observation is capped at "weak", which also compares the DOM-size sign).
    _rate_limit(artifacts / "live" / ".last-run", out)
    out.write("[1/3] green runs (record baselines, 2 runs)... ")
    out.flush()
    t0 = time.perf_counter()
    for i in range(RECORD_RUNS):
        rec = _run(
            _pytest_cmd(flow, url, view),
            {**env, "HEALWRIGHT_MODE": "record"},
            work / f"record-{i + 1}.log",
        )
        if rec.returncode != 0:
            break
    out.write(f"{'PASS' if rec.returncode == 0 else 'FAIL'} ({time.perf_counter() - t0:.1f} s)\n")
    if rec.returncode != 0:
        out.write(
            "The flow must pass unbroken first (is the site up?). Last output:\n"
            + rec.stdout[-1500:]
            + f"\nlogs: {work}\n"
        )
        return 2, {}

    chaos = json.dumps({"selector": selector, "mutation": mutation})

    def run_env(mode: str, name: str) -> tuple[dict[str, str], list[str], Path | None]:
        run_env = {**env, "HEALWRIGHT_LIVE_CHAOS": chaos, "HEALWRIGHT_LIVE_MODE": mode}
        extra = list(view)
        captions: Path | None = None
        if paced:  # pacing, overlays and commentary; demo pauses never count as heal time
            captions = work / f"captions-{name}.jsonl"
            run_env["HEALWRIGHT_LIVE_PACE"] = pace
            run_env["HEALWRIGHT_LIVE_CAPTIONS"] = str(captions)
            if narration == "ai":
                run_env["HEALWRIGHT_LIVE_NARRATION"] = "ai"
        if video_dir is not None:  # Playwright records the page: overlays and panel included
            vdir = video_dir / name
            extra += ["--video", "on", "--output", str(vdir.resolve())]
            run_env["HEALWRIGHT_LIVE_VIDEO_SIZE"] = "1920x1000"
        return run_env, extra, captions

    # 2. the same change, HealWright OFF: plain Playwright on the broken page
    out.write(f"[2/3] change applied in our browser only: {mutation} on {selector}\n")
    out.write("      run WITHOUT HealWright (plain Playwright)... ")
    out.flush()
    _rate_limit(artifacts / "live" / ".last-run", out)
    off_env, off_extra, off_captions = run_env("off", "without")
    off_env["HEALWRIGHT_MODE"] = "off"
    t0 = time.perf_counter()
    native = _run(
        _pytest_cmd(flow, url, off_extra),
        off_env,
        work / "without.log",
        off_captions,
        out,
        "without",
        on_caption,
    )
    native_passed = native.returncode == 0
    native_error = _first_error(native.stdout)
    out.write(
        f"\n      without HealWright: {'PASSED' if native_passed else 'FAILED'} "
        f"({time.perf_counter() - t0:.1f} s){': ' + native_error if native_error else ''}\n"
    )

    # 3. the same change, HealWright ON
    out.write("[3/3] run WITH HealWright" + (" (watch the browser)" if watch else "") + "... ")
    out.flush()
    _rate_limit(artifacts / "live" / ".last-run", out)
    heal_env, extra, captions = run_env("on", "with")
    heal_env["HEALWRIGHT_MODE"] = "heal"
    heal_env["HEALWRIGHT_VLM_MODE"] = "record"  # cached reply if any, otherwise one live call
    before = set(run_ids(artifacts))
    t0 = time.perf_counter()
    heal = _run(
        _pytest_cmd(flow, url, extra),
        heal_env,
        work / "heal.log",
        captions,
        out,
        "with",
        on_caption,
    )
    wall = time.perf_counter() - t0
    passed = heal.returncode == 0
    out.write(f"\ntest {'PASSED' if passed else 'FAILED'} ({wall:.1f} s wall clock)\n")

    events: list[HealEvent] = []
    for rid in run_ids(artifacts):
        if rid in before:
            continue
        info = load_run(artifacts, rid)
        if info is not None:
            events.extend(info.events)

    out.write("\n=== Verdict ===\n")
    if not events:
        out.write("no heal event (the step did not break, or HealWright did not run)\n")
    for e in events:
        d = e.decision
        tier = f"Tier {d.tier}" if d.tier else "no tier"
        out.write(f"step  {e.key.action} {selector!r}\n")
        out.write(f"status  {d.status.upper()} ({tier})\n")
        out.write(f"chosen  {_label(e)}\n")
        if d.locator:
            out.write(f"locator {d.locator}\n")
        out.write(f"reason  {d.reason}\n")
        timings = ", ".join(f"{k} {v:.0f} ms" for k, v in e.timings_ms.items())
        out.write(f"timings {timings}" + (" (demo pauses excluded)" if watch else "") + "\n")
        out.write(f"event   {e.id} (run {e.run_id})\n")
        if e.diff:
            out.write("\n--- generated patch (not applied; `healwright apply " + e.id + "`) ---\n")
            out.write(e.diff if e.diff.endswith("\n") else e.diff + "\n")
    met, why = expectation(mutation, passed, events)
    out.write(f"\nExpectation for {mutation}: {'MET' if met else 'NOT MET'}: {why}\n")
    report = build_report(mutation, _button_name(events), passed, events)
    out.write(f"\n=== Report: {report['badge']} ({report['headline']}) ===\n")
    for k, v in report["rows"]:
        out.write(f"  {k:<13} {v}\n")
    summary: dict[str, Any] = {
        "url": url,
        "flow": str(flow),
        "target": selector,
        "mutation": mutation,
        "test_passed": passed,
        "wall_s": round(wall, 1),
        "events": [e.model_dump(mode="json") for e in events],
        "expectation_met": met,
        "why": why,
        "report": report,
        "without_healwright": {"passed": native_passed, "error": native_error},
    }
    (work / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    out.write(f"logs: {work}\n")
    return (0 if met else 1), summary


def _first_error(output: str) -> str:
    """The first Playwright/pytest error line of a run's output ("E   TimeoutError: ...")."""
    for line in output.splitlines():
        text = line.strip()
        if text.startswith("E ") and ("Error" in text or "Timeout" in text):
            return text[1:].strip()[:160]
    return ""


def _button_name(events: list[HealEvent]) -> str:
    """The broken button's visible name, from the chosen element if there is one."""
    for e in events:
        if e.decision.chosen is not None:
            name = e.decision.chosen.fingerprint.accessible_name
            if name:
                return name[:1].upper() + name[1:]
    return "target"


def run_live(
    url: str,
    flow: Path,
    mutation: str,
    *,
    watch: bool = False,
    target: str | None = None,
    pace: str = "slow",
    narration: str = "ai",
    video_dir: Path | None = None,
    out: TextIO = sys.stdout,
    collect: list[dict[str, Any]] | None = None,
    stream_dir: Path | None = None,
    on_caption: Callable[[str, dict[str, Any]], None] | None = None,
) -> int:
    """One mutation, or ``all`` three in a row with a combined report at the end.
    Returns 0 when every outcome meets its expectation, 1 when not, 2 on setup errors."""
    names = list(MUTATIONS) if mutation == "all" else [mutation]
    rows: list[tuple[str, int, dict[str, Any]]] = []
    for name in names:
        if len(names) > 1:
            out.write(f"\n##### Scenario {len(rows) + 1} of {len(names)}: {name} #####\n")
        vdir = video_dir / name if (video_dir is not None and len(names) > 1) else video_dir
        if vdir is not None:
            vdir.mkdir(parents=True, exist_ok=True)
        code, summary = _live_once(
            url,
            flow,
            name,
            watch=watch,
            target=target,
            pace=pace,
            narration=narration,
            video_dir=vdir,
            out=out,
            stream_dir=stream_dir,
            on_caption=on_caption,
        )
        if code == 2:
            return 2
        rows.append((name, code, summary))
        if collect is not None:
            collect.append(summary)
    if len(rows) > 1:
        out.write("\n========================= Combined report =========================\n")
        out.write(
            f"  {'Scenario':<19} {'Without HealWright':<20} {'With HealWright':<16} "
            f"{'Heal time':<10} As expected\n"
        )
        for _name, code, summary in rows:
            report = summary["report"]
            fields = dict(report["rows"])
            heal_time = fields.get("Heal time", "n/a").split(" (")[0]
            native = "PASSED" if summary["without_healwright"]["passed"] else "FAILED"
            out.write(
                f"  {fields['Scenario']:<19} {native:<20} {report['badge']:<16} "
                f"{heal_time:<10} {'Yes' if code == 0 else 'No'}\n"
            )
        out.write("  Heal time = HealWright's own engine work; demo pauses excluded.\n")
    return 0 if all(code == 0 for _, code, _ in rows) else 1


__all__ = [
    "MUTATIONS",
    "PACES",
    "expectation",
    "flow_constant",
    "flow_target",
    "run_live",
    "wording_file",
]
