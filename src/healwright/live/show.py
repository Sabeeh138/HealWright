"""The live demo director (``healwright live --watch``): real-time commentary of the engine.

Installed by ``healwright.live.pytest_plugin`` in watch mode only; never in tests or the
benchmark. Everything it shows comes from a backend event at the moment it happens:

- the test's own actions (each Playwright call the test makes, with the element's name);
- every engine event (``overlay.emit``): elements scanned, options ranked with their score
  breakdown, the confidence decision, the AI model's answer, each step the private copy
  replays, what each option did there, the live re-check, the decision, the saved patch;
- the measured time of each event (engine work only: demo pauses are excluded).

Each stage's headline sentence is written live by the AI model from that stage's facts
(``Wording``: validated, no new facts allowed; a plain sentence built from the same facts
is used if the model is slow, unavailable or its reply fails the check). The panel on the
page (``panel.js``) is a pure view of this state: it holds no text or timing of its own.

It also paces the test's own page (never the private copy): a cursor glides to each
element, actions wait ``action_ms``, ``fill`` types character by character, and the step
under test shows the original button before the (deferred) change is applied.

``mode="off"`` is the same page with HealWright switched off (plain Playwright): it shows
the change and the real failure, for the with/without comparison.

Presenter controls on the page: Space pauses/resumes, Right arrow skips a hold.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from playwright.sync_api import Page

from healwright.live import overlay
from healwright.live.overlay import call
from healwright.live.wording import Wording
from healwright.models import HealEvent

log = logging.getLogger("healwright.live")

PANEL_JS = (Path(__file__).with_name("panel.js")).read_text(encoding="utf-8")
LOOKALIKE_SUFFIX = "-v2"
REAL_TARGET_ID = "cta-7f3a"
RED, AMBER, BLUE, GREEN = "#e11d48", "#d97706", "#2563eb", "#16a34a"
FEATURE_NAMES = {
    "text": "text",
    "role": "type",
    "attributes": "attributes",
    "ancestors": "structure",
    "neighbors": "surroundings",
    "geometry": "position",
}


@dataclass(frozen=True)
class Pace:
    name: str
    action_ms: int  # wait before each browser action (cursor glide included)
    type_ms: int  # per character; 0 = plain fill
    hold_factor: float  # scales caption hold times
    candidate_ms: int  # per highlighted option in the search animation
    show_original_ms: int  # the original button, before the change
    final_hold_ms: int

    def hold_ms(self, caption: str) -> int:
        """At least 3 s plus 0.3 s per word, scaled by the pace."""
        words = len(caption.split())
        return int(max(3000, 300 * words) * self.hold_factor)


PACES: dict[str, Pace] = {
    "slow": Pace("slow", 800, 110, 1.0, 500, 3000, 5000),
    "normal": Pace("normal", 400, 45, 0.5, 250, 1500, 3000),
    "fast": Pace("fast", 120, 0, 0.2, 80, 600, 1200),
}

STAGE_TITLES: dict[str, str] = {
    "test": "The test",
    "break": "The change",
    "search": "The search",
    "ai": "Second opinion",
    "check": "The check",
    "lookalike": "The look-alike",
    "refuse": "The decision",
    "result": "The result",
}
CHIP_LABELS = {
    "test": "Test",
    "break": "Change",
    "search": "Search",
    "ai": "AI",
    "check": "Check",
    "lookalike": "Look-alike",
    "refuse": "Decision",
    "result": "Result",
}
SCENARIOS = {
    "rename": "Renamed button",
    "distractor": "Look-alike button",
    "regression": "Removed button",
}


def plan_for(mutation: str, mode: str = "on") -> list[str]:
    if mode == "off":
        return ["test", "break", "result"]
    middle = {"distractor": ["lookalike"], "regression": ["refuse"]}.get(mutation, [])
    return ["test", "break", "search", "ai", "check", *middle, "result"]


def plain_effect(sig: Any) -> str:
    """What a click did, in plain words (real values only)."""
    if sig is None:
        return "nothing could be observed"
    parts = []
    if sig.url_before != sig.url_after:
        parts.append(f"the page changed to {sig.url_after}")
    if sig.api_calls:
        parts.append(f"{len(sig.api_calls)} request(s) were sent to the server")
    if sig.modal_delta:
        parts.append("a pop-up " + ("opened" if sig.modal_delta > 0 else "closed"))
    parts.append(
        {
            1: "new content appeared on the page",
            -1: "content disappeared from the page",
            0: "nothing changed",
        }[sig.dom_delta_sign]
    )
    return "; ".join(parts)


def site_name(url: str) -> str:
    host = urlsplit(url).hostname or url
    return host.removeprefix("www.")


def _ms(value: Any) -> str:
    return f"{float(value):.0f} ms" if isinstance(value, int | float) else "n/a"


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


@dataclass
class Director:
    pace: Pace
    mutation: str
    selector: str
    mode: str = "on"  # "on": HealWright heals; "off": plain Playwright, for comparison
    wording: Wording | None = None
    captions_file: Path | None = None
    model: str = ""
    page: Page | None = None  # the test's own page (the commentary lives here)
    main_context: Any = None  # its BrowserContext impl object
    plan: list[str] = field(default_factory=list)
    visited: list[str] = field(default_factory=list)
    current: str | None = None
    caption: str = ""
    title: str = ""
    kind: str = "statement"
    mood: str = "neutral"
    meters: list[dict[str, Any]] = field(default_factory=list)
    feed: list[dict[str, Any]] = field(default_factory=list)
    report: dict[str, Any] | None = None
    started: float = 0.0
    step_no: int = 0
    broken: bool = False
    broke_at: float = 0.0
    button_name: str = "target"
    ranks: dict[int, int] = field(default_factory=dict)
    candidate_ids: dict[int, str] = field(default_factory=dict)
    candidate_names: dict[int, str] = field(default_factory=dict)
    verifying: int | None = None
    lookalike_rejected: bool = False
    chosen_id: str = ""
    gate_margin: bool = False
    heal_started: bool = False
    in_heal: bool = False  # between the failed step and the decision: HealWright acts

    def __post_init__(self) -> None:
        self.plan = plan_for(self.mutation, self.mode)
        self.started = overlay.work_clock()

    # ------------------------------------------------------------------ plumbing
    def is_main(self, page: Page | None) -> bool:
        if page is None:
            return True  # backend events outside the page (the private copy)
        try:
            return self.main_context is not None and page.context._impl_obj is self.main_context
        except Exception:  # noqa: BLE001 - live demo only: never break the run
            return False

    def _timed(self, fn: Callable[..., Any], *args: Any) -> Any:
        """Run a demo-only call; its time counts as a pause. Never raises."""
        t0 = time.monotonic()
        try:
            return fn(*args)
        except Exception:
            log.debug("healwright: demo call failed", exc_info=True)
            return None
        finally:
            overlay.add_paused(time.monotonic() - t0)

    def _panel(self, method: str, *args: Any) -> Any:
        page = self.page
        if page is None or page.is_closed() or not page.url.startswith("http"):
            return None

        def run() -> Any:
            page.evaluate(PANEL_JS)
            return page.evaluate(f"(a) => window.__hwPanel.{method}(...a)", list(args))

        return self._timed(run)

    def _poll(self) -> dict[str, bool]:
        page = self.page
        if page is None or page.is_closed():
            return {"paused": False, "skip": False}
        try:
            result: dict[str, bool] = page.evaluate(
                "() => window.__hwPanel ? window.__hwPanel.poll() : {paused:false, skip:false}"
            )
            return result
        except Exception:  # noqa: BLE001 - e.g. mid-navigation: no controls this tick
            return {"paused": False, "skip": False}

    def wait(self, ms: int, page: Page | None = None) -> None:
        """A demo pause: honours Space / Right arrow; excluded from heal timings."""
        t0 = time.monotonic()
        remaining = ms / 1000
        ticker = page or self.page
        try:
            while True:
                state = self._poll()
                if state.get("skip"):
                    break
                if not state.get("paused"):
                    if remaining <= 0:
                        break
                    remaining -= 0.1
                if ticker is not None and not ticker.is_closed():
                    ticker.wait_for_timeout(100)
                else:
                    time.sleep(0.1)
        finally:
            overlay.add_paused(time.monotonic() - t0)

    def _ov(self, page: Page | None, fn: str, *args: Any) -> None:
        target = page or self.page
        if target is not None:
            self._timed(call, target, fn, *args)

    def narrate(self, stage: str, facts: dict[str, Any], template: str) -> str:
        """The stage headline: written live by the AI model from ``facts`` when enabled and
        valid; otherwise ``template`` (built from the same facts)."""
        if self.wording is None:
            return template
        result = self._timed(self.wording.say, stage, facts, template)
        return result if isinstance(result, str) else template

    def type_ms(self) -> int:
        return self.pace.type_ms

    def typing(self, on: bool) -> None:
        self._panel("typing", on)

    # ------------------------------------------------------------------ state -> panel
    def log(self, text: str, *, tech: str | None = None, kind: str = "") -> None:
        """One backend event in the live feed, stamped with engine time since test start."""
        t = overlay.work_clock() - self.started
        entry = {"id": len(self.feed), "t": f"{t:6.2f}s", "text": text, "tech": tech, "kind": kind}
        self.feed.append(entry)
        self._publish()
        self._caption_line({"event": text, "tech": tech, "t": entry["t"]})

    def _chips(self) -> list[dict[str, str]]:
        out = []
        cur = self.plan.index(self.current) if self.current in self.plan else -1
        for i, key in enumerate(self.plan):
            if key == self.current:
                state = "current"
            elif key in self.visited:
                state = "done"
            elif i < cur:
                state = "skipped"
            else:
                state = "todo"
            out.append({"label": CHIP_LABELS[key], "state": state})
        return out

    def stage(
        self, key: str, caption: str, *, mood: str, kind: str = "statement", hold: bool = True
    ) -> None:
        if self.current and self.current not in self.visited:
            self.visited.append(self.current)
        self.current = key
        self.caption, self.title, self.kind, self.mood = caption, STAGE_TITLES[key], kind, mood
        self._publish()
        n = self.plan.index(key) + 1 if key in self.plan else 0
        self._caption_line(
            {"step": f"Step {n} of {len(self.plan)}", "stage": self.title, "caption": caption}
        )
        if hold:
            self.wait(self.pace.hold_ms(caption))

    def set_mood(self, mood: str) -> None:
        self.mood = mood
        self._publish()

    def _publish(self) -> None:
        key = self.current or "test"
        n = self.plan.index(key) + 1 if key in self.plan else 0
        payload = {
            "mode": "HealWright on" if self.mode == "on" else "HealWright off: plain Playwright",
            "step": f"Step {n} of {len(self.plan)}",
            "clock": f"engine time {overlay.work_clock() - self.started:.2f}s",
            "chips": self._chips(),
            "mood": self.mood,
            "kind": self.kind,
            "stageKey": key,
            "title": self.title,
            "caption": self.caption,
            "meters": self.meters,
            "feed": self.feed[-14:],
            "report": self.report,
        }
        self._panel("render", payload)

    def _caption_line(self, line: dict[str, Any]) -> None:
        if self.captions_file is None:
            return
        try:
            with self.captions_file.open("a", encoding="utf-8") as f:
                f.write(json.dumps(line) + "\n")
        except OSError:
            pass

    # ------------------------------------------------------------------ the test's actions
    def before_action(
        self, page: Page, action: str, selector: str | None, args: tuple[Any, ...]
    ) -> None:
        """Called by the plugin's patched Page/Locator methods before each action on the
        test's own page. Never raises."""
        try:
            self._before_action(page, action, selector, args)
        except Exception:
            log.debug("healwright: pacing hook failed", exc_info=True)

    def _describe(self, page: Page, selector: str | None) -> str:
        """The element's visible name (label, placeholder, text), read from the page."""
        if not selector:
            return ""
        name = self._timed(
            lambda: Page.locator(page, selector).first.evaluate(
                "e => (e.getAttribute('aria-label') || e.getAttribute('placeholder') || "
                "e.innerText || e.value || '').trim().slice(0, 40)",
                timeout=500,
            )
        )
        return name if isinstance(name, str) else ""

    def _before_action(
        self, page: Page, action: str, selector: str | None, args: tuple[Any, ...]
    ) -> None:
        if action == "goto":
            self.wait(self.pace.action_ms, page)
            return
        if not page.url.startswith("http"):
            return
        site = site_name(page.url)
        if self.current is None:
            on = self.mode == "on"
            template = (
                f"An automated test is running on {site}, step by step, with HealWright "
                "watching each action."
                if on
                else f"The same test runs again on {site}, this time with HealWright switched off."
            )
            self.stage(
                "test",
                self.narrate("test", {"site": site, "healwright": on}, template),
                mood="neutral",
                hold=False,
            )
        else:
            self._publish()  # after a full page load the panel is re-created
        if selector == self.selector and not self.broken and not self.heal_started:
            self._break(page)
        if self.in_heal:  # HealWright's own click on the real page: already in the feed
            rect = self._rect(page, selector)
            if rect is not None:
                glide = int(self.pace.action_ms * 0.75)
                self._ov(
                    page, "cursor", rect["x"] + rect["w"] / 2, rect["y"] + rect["h"] / 2, glide
                )
                self.wait(self.pace.action_ms, page)
                self._ov(page, "press")
            return
        self.step_no += 1
        name = self._describe(page, selector)
        verb = {"fill": "Type into", "click": "Click", "check": "Tick", "press": "Press a key in"}
        label = f"'{name}'" if name else (selector or "")
        extra = ""
        if action == "fill" and len(args) >= 2 and isinstance(args[1], str):
            hidden = self._timed(
                lambda: Page.locator(page, selector or "").first.get_attribute("type", timeout=500)
            )
            extra = " (hidden)" if hidden == "password" else f': "{args[1]}"'
        exists = self._timed(lambda: Page.locator(page, selector or "").count()) if selector else 1
        self.log(
            f"Test step {self.step_no}: {verb.get(action, _cap(action))} {label}{extra}",
            tech=f"page.{action}({selector!r})"
            + ("   (0 matches on the page)" if exists == 0 else ""),
        )
        rect = self._rect(page, selector)
        glide = int(self.pace.action_ms * 0.75)
        if rect is not None:
            self._ov(page, "cursor", rect["x"] + rect["w"] / 2, rect["y"] + rect["h"] / 2, glide)
        self.wait(self.pace.action_ms, page)
        if rect is not None and action == "click":
            self._ov(page, "press")

    def _rect(self, page: Page, selector: str | None) -> dict[str, float] | None:
        if not selector:
            return None

        def run() -> dict[str, float] | None:
            loc = Page.locator(page, selector)
            if loc.count() != 1:
                return None
            box = loc.bounding_box(timeout=1000)
            if box is None:
                return None
            return {"x": box["x"], "y": box["y"], "w": box["width"], "h": box["height"]}

        result = self._timed(run)
        return result if isinstance(result, dict) else None

    def _break(self, page: Page) -> None:
        """Show the original button, then apply the deferred change with a flash."""
        self.broken = True
        rect = self._rect(page, self.selector)
        name = self._describe(page, self.selector)
        self.button_name = name or "target"
        if rect is not None:
            self._ov(page, "cursor", rect["x"] + rect["w"] / 2, rect["y"] + rect["h"] / 2, 600)
            self._ov(page, "box", rect, GREEN, "The test is about to click this button", "hw-orig")
        self.log(
            f"Next step targets '{self.button_name}'",
            tech=f"{self.selector} matches 1 element",
        )
        self.wait(self.pace.show_original_ms, page)
        self._ov(page, "unbox", "hw-orig")
        state = self._timed(page.evaluate, "() => window.__hwChaos && window.__hwChaos.go()")
        if rect is not None:
            self._ov(page, "flash", rect)
        for sel in (f"#{REAL_TARGET_ID}", f"[id$='{LOOKALIKE_SUFFIX}']"):
            r = self._rect(page, sel)
            if r is not None and r != rect:
                self._ov(page, "flash", r)
        new_id = state.get("renamedId") if isinstance(state, dict) else None
        btn = f"'{self.button_name}'"
        if self.mutation == "rename":
            template = (
                f"For this demo we renamed the {btn} button's internal ID, in this browser only. "
                "The test can no longer find it."
            )
            self.log(
                "Change applied in this browser only: button renamed",
                tech=f"{self.selector} -> #{new_id}",
                kind="bad",
            )
        elif self.mutation == "distractor":
            template = (
                f"For this demo we placed an identical-looking {btn} button where the real one "
                "was, and renamed and moved the real one."
            )
            self.log(
                "Change applied in this browser only: look-alike inserted, real button renamed and moved",
                tech=f"look-alike {self.selector}-v2 (does nothing), real #{new_id}",
                kind="bad",
            )
        else:
            template = (
                f"For this demo we removed the {btn} button, in this browser only. The test can "
                "no longer find it."
            )
            self.log(
                "Change applied in this browser only: button removed",
                tech=f"{self.selector} removed",
                kind="bad",
            )
        self.broke_at = overlay.work_clock()
        facts = {"change": self.mutation, "button": self.button_name, "site": site_name(page.url)}
        self.stage("break", self.narrate("break", facts, template), mood="alert")

    # ------------------------------------------------------------------ engine events
    def handle(self, stage: str, page: Page | None, data: dict[str, Any]) -> None:
        if not self.is_main(page):
            return
        getattr(self, f"_on_{stage}", lambda *_: None)(page, data)

    def _on_snapshot_start(self, page: Page, data: dict[str, Any]) -> None:
        self._ov(page, "hide")

    def _on_snapshot_done(self, page: Page, data: dict[str, Any]) -> None:
        self._ov(page, "show")

    def _on_ai_shot_start(self, page: Page, data: dict[str, Any]) -> None:
        self._ov(page, "hide")
        self._panel("hide")

    def _on_ai_shot_done(self, page: Page, data: dict[str, Any]) -> None:
        self._ov(page, "show")
        self._panel("show")

    def _on_failed(self, page: Page, data: dict[str, Any]) -> None:
        self.heal_started = True
        self.in_heal = True
        self._ov(page, "clear")
        b = data["bbox"]
        timings = data.get("timings", {})
        self._ov(page, "banner", f"Step failed: {data['selector']} not found", RED)
        self._ov(page, "failed", {"x": b.x, "y": b.y, "w": b.w, "h": b.h}, data["selector"])
        self.log(
            "Step failed: the button is no longer where the test expects it",
            tech=f"{data['selector']} matched 0 elements",
            kind="bad",
        )
        self.log(
            f"Scanned {data.get('elements', '?')} interactive elements on the page",
            tech=f"snapshot {_ms(timings.get('extract'))}",
        )
        facts = {"elements_scanned": data.get("elements"), "button": self.button_name}
        template = (
            f"Instead of failing, HealWright scanned {data.get('elements', 'the')} elements on the "
            "page and is comparing each one with the original button."
        )
        self.stage(
            "search",
            self.narrate("search", facts, template),
            mood="analysing",
            kind="thinking",
            hold=False,
        )
        self.wait(int(1500 * self.pace.hold_factor) or 300, page)

    def _on_candidates(self, page: Page, data: dict[str, Any]) -> None:
        ranked = data["ranked"]
        gate = data["gate"]
        self.gate_margin = "margin" in gate.reason
        timings = data.get("timings", {})
        self.log(
            f"Ranked {data.get('compatible', len(ranked))} comparable elements",
            tech=f"scoring {_ms(timings.get('tier1'))}",
        )
        self.meters = []
        for n, c in enumerate(ranked, 1):
            self.ranks[c.index] = n
            self.candidate_ids[c.index] = c.fingerprint.attributes.get("id", "")
            label = _cap(c.fingerprint.accessible_name or c.fingerprint.tag)
            self.candidate_names[c.index] = label
            self._ov(page, "badges", [{"index": c.index, "rank": n, "score": c.score}])
            self.meters.append({"rank": n, "label": label, "value": round(c.score, 2)})
            self._publish()
            self.wait(self.pace.candidate_ms, page)
        if ranked:
            top = ranked[0]
            self._ov(page, "spotlight", top.index)
            parts = " | ".join(
                f"{FEATURE_NAMES.get(k, k)} {v:.2f}" for k, v in sorted(top.feature_scores.items())
            )
            self.log(
                f"Best match: '{self.candidate_names[top.index]}' at {top.score:.0%}", tech=parts
            )
        lead = gate.margin
        if gate.accepted:
            self.log(
                f"Clear winner: {gate.top.score:.0%} similar, {lead:.0%} ahead of option #2",
                tech=f"needs >= {data.get('tau', 0):.0%} and a lead >= {data.get('delta', 0):.0%}",
                kind="ok",
            )
        else:
            self.log(
                "No clear winner on similarity alone",
                tech=f"{gate.reason}; needs >= {data.get('tau', 0):.0%} and a lead >= {data.get('delta', 0):.0%}",
            )
        self._ov(page, "banner", f"{len(ranked)} closest matches ranked", AMBER)
        self.wait(self.pace.hold_ms(self.caption), page)

    def _on_tier2_start(self, page: Page, data: dict[str, Any]) -> None:
        facts = {"close_call": self.gate_margin, "model": self.model}
        template = (
            "Two options are almost equally similar, so HealWright asks an AI model to choose "
            "from a screenshot."
            if self.gate_margin
            else "No option is a convincing match, so HealWright asks an AI model to review a "
            "screenshot of the page."
        )
        self.stage(
            "ai", self.narrate("ai", facts, template), mood="analysing", kind="thinking", hold=False
        )
        self.log(
            "Screenshot with numbered options sent to the AI model",
            tech=self.model or None,
            kind="ai",
        )

    def _on_tier2_timing(self, page: Page, data: dict[str, Any]) -> None:
        self._ai_ms = data.get("ms")

    _ai_ms: Any = None

    def _on_tier2_done(self, page: Page, data: dict[str, Any]) -> None:
        index = data.get("index")
        if data.get("error"):
            self.log(
                "The AI model could not answer: HealWright will not guess",
                tech=str(data["error"])[:120],
                kind="bad",
            )
            self.set_mood("alert")
        elif index is None:
            self.log("AI model: the button is not on the page", kind="bad")
            self._ov(page, "banner", "AI model: the button is not on the page", RED)
            self.set_mood("alert")
        else:
            rank = self.ranks.get(index, data.get("rank", 0))
            name = self.candidate_names.get(index, "")
            self.log(f"AI model chose option #{rank} ('{name}')", kind="ai")
            self._ov(page, "tag", index, f"AI model chose #{rank}", BLUE)
        self.wait(self.pace.hold_ms(self.caption), page)

    def _on_verify_start(self, page: Page, data: dict[str, Any]) -> None:
        self.verifying = data["index"]
        rank = self.ranks.get(data["index"], 0)
        if self.current != "check":
            facts = {"option": rank, "button": self.candidate_names.get(data["index"], "")}
            template = (
                f"Before touching the real page, HealWright clicks option #{rank} on a private copy "
                "and compares the result with the original."
            )
            self.stage(
                "check",
                self.narrate("check", facts, template),
                mood="analysing",
                kind="thinking",
                hold=False,
            )
        self.log(
            f"Opening a private copy of the site to try option #{rank}",
            tech=f"code for option #{rank}: {data.get('locator')}",
        )

    def _on_sandbox_step(self, page: Page | None, data: dict[str, Any]) -> None:
        step = data["step"]
        if hasattr(step, "url"):
            text, tech = "Private copy: open the site", step.url
        else:
            verb = {"fill": "type into", "click": "click", "check": "tick"}.get(
                step.key.action, step.key.action
            )
            text, tech = f"Private copy: {verb} {step.selector}", None
        self.log(f"{text}  ({data['index'] + 1}/{data['total']})", tech=tech)

    def _on_sandbox_action(self, page: Page | None, data: dict[str, Any]) -> None:
        rank = self.ranks.get(self.verifying or -1, 0)
        self.log(f"Private copy: click option #{rank} and observe the result")

    def _on_verify(self, page: Page, data: dict[str, Any]) -> None:
        index, result = data["index"], data["result"]
        ident = self.candidate_ids.get(index, "")
        rank = self.ranks.get(index, 0)
        ok = result.outcome == "pass"
        if ident.endswith(LOOKALIKE_SUFFIX) and result.outcome == "fail":
            self.lookalike_rejected = True
        if result.outcome == "inconclusive":  # no observation: say exactly that, nothing more
            reason = data.get("reason") or "; ".join(result.mismatches) or "inconclusive"
            self.log(
                f"Option #{rank} could not be checked on the private copy",
                tech=f"{reason} ({_ms(data.get('ms'))})",
                kind="bad",
            )
            self._ov(page, "banner", f"Option #{rank} could not be checked", AMBER)
            self._ov(
                page,
                "panel",
                [f"Private copy, option #{rank}: COULD NOT CHECK", str(reason)[:120]],
                AMBER,
            )
            self.set_mood("alert")
            self.wait(int(3500 * self.pace.hold_factor), page)
            return
        self.log(f"Originally, clicking did: {plain_effect(result.expected)}")
        self.log(
            f"Option #{rank} did: {plain_effect(result.observed)}",
            tech=f"private copy {_ms(data.get('ms'))}",
        )
        for m in self.meters:
            if m["rank"] == rank:
                m["rejected"], m["chosen"] = (not ok), ok
        if ok:
            self.log(f"Option #{rank}: same result, accepted", kind="ok")
            self._ov(page, "banner", f"Option #{rank} behaves exactly like the original", GREEN)
            self.set_mood("confirmed")
        else:
            why = "; ".join(result.mismatches[:2]) or "inconclusive"
            self.log(f"Option #{rank}: different result, rejected", tech=why, kind="bad")
            self._ov(page, "cross", index)
            self._ov(page, "banner", f"Option #{rank} behaves differently: rejected", RED)
            self.set_mood("alert")
        self._ov(
            page,
            "panel",
            [
                f"Private copy, option #{rank}: {'SAME RESULT' if ok else 'DIFFERENT RESULT'}",
                f"before: {plain_effect(result.expected)}",
                f"now:    {plain_effect(result.observed)}",
            ],
            GREEN if ok else RED,
        )
        self.wait(int(max(3500, self.pace.hold_ms(self.caption)) * self.pace.hold_factor), page)

    def _on_final_click(self, page: Page, data: dict[str, Any]) -> None:
        self.chosen_id = self.candidate_ids.get(data["index"], "")
        self._ov(page, "ring", data["index"])
        self._ov(page, "banner", "Clicking the verified button on the real page", GREEN)
        self.log("Clicking the verified button on the real page", tech=data.get("locator"))
        self.wait(int(1500 * self.pace.hold_factor), page)

    def _on_live_check(self, page: Page, data: dict[str, Any]) -> None:
        live = data["result"]
        ok = live.outcome == "pass"
        self.log(
            "Real page re-checked: " + ("same result as the original" if ok else "result differs"),
            tech=f"{plain_effect(live.observed)} ({_ms(data.get('ms'))})",
            kind="ok" if ok else "bad",
        )

    def _on_verdict(self, page: Page, data: dict[str, Any]) -> None:
        if not self.heal_started:
            return
        self.in_heal = False
        status, healed = data["status"], data["status"] == "healed"
        total = data.get("timings", {}).get("total")
        how = (
            f" using {'the AI model' if data.get('tier') == 2 else 'its own ranking'}"
            if healed
            else ""
        )
        self.log(
            f"Decision: {'healed' if healed else 'not healed'}{how}, {(total or 0) / 1000:.1f} s of engine work",
            tech=data.get("reason"),
            kind="ok" if healed else "bad",
        )
        self._ov(
            page,
            "banner",
            "Healed and verified" if healed else "Not healed: reported to the team",
            GREEN if healed else RED,
        )
        chose_fake = self.chosen_id.endswith(LOOKALIKE_SUFFIX)
        facts = {"healed": healed, "status": status, "button": self.button_name}
        if self.mutation == "distractor":
            if healed and chose_fake:
                template, mood = (
                    "HealWright accepted the look-alike button. This would be an incorrect fix.",
                    "failed",
                )
            elif self.lookalike_rejected:
                template, mood = (
                    (
                        "The look-alike looked identical but behaved differently on the private copy, "
                        "so HealWright rejected it and used the real button.",
                        "confirmed",
                    )
                    if healed
                    else (
                        "The look-alike behaved differently on the private copy, so HealWright rejected it.",
                        "confirmed",
                    )
                )
            else:
                template, mood = (
                    "A look-alike button was present, but HealWright never selected it.",
                    "confirmed",
                )
            facts["lookalike_rejected"] = self.lookalike_rejected
            self.stage("lookalike", self.narrate("lookalike", facts, template), mood=mood)
        elif self.mutation == "regression":
            if healed:
                template, mood = (
                    "The button no longer exists, yet HealWright accepted another one. This would "
                    "be an incorrect fix.",
                    "failed",
                )
            else:
                template, mood = (
                    "The button no longer exists. HealWright reports a genuine problem instead of "
                    "hiding it.",
                    "confirmed",
                )
            self.stage("refuse", self.narrate("refuse", facts, template), mood=mood)
        else:
            self.set_mood("confirmed" if healed else "alert")
        self.wait(self.pace.final_hold_ms, page)
        self._ov(page, "clear")

    def _on_recorded(self, page: Page, data: dict[str, Any]) -> None:
        diff = data.get("diff")
        if diff:
            changed = [
                ln
                for ln in diff.splitlines()
                if ln[:1] in "+-" and not ln.startswith(("+++", "---"))
            ]
            self.log(
                f"Fix prepared for review (heal event {data['event_id'][-8:]})",
                tech="\n".join(changed[:4]),
                kind="ok",
            )
        else:
            self.log(f"Heal event {data['event_id'][-8:]} recorded for the team ({data['status']})")

    # ------------------------------------------------------------------ the end
    def finish(self, passed: bool, events: list[HealEvent], error: str | None = None) -> None:
        """At the end of the test (call phase report): result and report card."""
        try:
            self._finish(passed, events, error)
        except Exception:
            log.debug("healwright: finish failed", exc_info=True)

    def _finish(self, passed: bool, events: list[HealEvent], error: str | None) -> None:
        if self.mode == "off":
            waited = overlay.work_clock() - self.broke_at if self.broke_at else 0.0
            self.report = native_report(self.mutation, self.button_name, passed, error, waited)
            if passed:
                template = "The test passed without HealWright, so this change did not break it."
                mood = "confirmed"
            else:
                template = (
                    "Without HealWright the test simply fails. Someone would now have to "
                    "investigate and fix it by hand."
                )
                mood = "failed"
                self.log("Test failed: Playwright gave up", tech=(error or "")[:160], kind="bad")
            facts = {"passed": passed, "healwright": False, "button": self.button_name}
            self.stage("result", self.narrate("result_off", facts, template), mood=mood, hold=False)
            self.wait(self.pace.hold_ms(self.caption) + self.pace.final_hold_ms)
            return
        from healwright.live.runner import expectation

        self.report = build_report(self.mutation, self.button_name, passed, events)
        healed = any(e.decision.status == "healed" for e in events)
        event = next((e for e in events if e.decision.status == "healed"), None)
        if healed and passed:
            template = (
                "The test passes, and a ready-to-review fix is prepared for the team."
                if event is not None and event.diff
                else "The test passes. The fix could not be prepared automatically."
            )
        elif not passed and not healed:
            template = (
                "The test fails with its original error, so the team sees the real problem "
                "instead of a false pass."
            )
        else:
            template = f"The test {'passed' if passed else 'failed'}."
        self.log(
            f"Test {'passed' if passed else 'failed'}",
            kind="ok" if passed else "bad",
            tech=(error or "")[:160] or None,
        )
        met, _ = expectation(self.mutation, passed, events)
        facts = {"passed": passed, "healed": healed, "fix_prepared": bool(event and event.diff)}
        self.stage(
            "result",
            self.narrate("result", facts, template),
            mood="confirmed" if met else "failed",
            hold=False,
        )
        self.wait(self.pace.hold_ms(self.caption) + self.pace.final_hold_ms + 3000)


def native_report(
    mutation: str, button: str, passed: bool, error: str | None, waited_s: float
) -> dict[str, Any]:
    """Report card of the run WITHOUT HealWright (plain Playwright)."""
    first = (error or "").strip().splitlines()[0][:120] if error else ""
    return {
        "badge": "PASSED" if passed else "FAILED",
        "headline": "Plain Playwright" + (" passed" if passed else ": test broken"),
        "color": GREEN if passed else RED,
        "rows": [
            ["Scenario", SCENARIOS.get(mutation, mutation)],
            ["HealWright", "Off"],
            ["Error", first or "none"],
            ["Time lost", f"{waited_s:.1f} s waiting, then a failed test"]
            if not passed
            else ["Time", "n/a"],
            ["Next step", "Manual investigation and fix" if not passed else "None"],
        ],
    }


def build_report(
    mutation: str, button: str, passed: bool, events: list[HealEvent]
) -> dict[str, Any]:
    """The end-of-run report card of the run WITH HealWright (real values only)."""
    from healwright.live.runner import expectation

    healed_events = [e for e in events if e.decision.status == "healed"]
    event = healed_events[0] if healed_events else (events[0] if events else None)
    status = event.decision.status if event is not None else None
    if passed and healed_events:
        badge, headline, color = "PASSED", "Healed and verified", GREEN
    elif not passed and status == "regression_suspected":
        badge, headline, color = "FAILED", "Genuine problem reported", RED
    else:
        badge, color = "NEEDS REVIEW", AMBER
        headline = (status or "no heal attempted").replace("_", " ")
    what_changed = {
        "rename": f"'{button}' button renamed",
        "distractor": f"look-alike '{button}' added; real one renamed and moved",
        "regression": f"'{button}' button removed",
    }.get(mutation, mutation)
    if event is None:
        did, took, fix = "Nothing: the step did not fail", "n/a", "None"
    else:
        d = event.decision
        if d.status == "healed":
            helper = "an AI second opinion" if d.tier == 2 else "its own ranking"
            did = f"Found the real button using {helper}; confirmed on a private copy"
        elif d.status == "regression_suspected":
            did = "No button behaves the same; refused to guess"
        else:
            did = d.reason[:90]
        total = event.timings_ms.get("total")
        took = f"{total / 1000:.1f} s (demo pauses excluded)" if total is not None else "n/a"
        fix = "Prepared for review" if event.diff else "None"
    met, _ = expectation(mutation, passed, events)
    return {
        "badge": badge,
        "headline": headline,
        "color": color,
        "rows": [
            ["Scenario", SCENARIOS.get(mutation, mutation)],
            ["What changed", what_changed],
            ["HealWright", did],
            ["Heal time", took],
            ["Fix", fix],
            ["As expected", "Yes" if met else "No"],
        ],
    }


__all__ = [
    "PACES",
    "Director",
    "Pace",
    "build_report",
    "native_report",
    "plain_effect",
    "plan_for",
    "site_name",
]
