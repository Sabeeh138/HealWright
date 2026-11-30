"""pytest plugin for ``healwright live`` runs only (``-p healwright.live.pytest_plugin``).

Never loaded by the test suite, the benchmark or a user's normal run. Configured by the
environment the CLI sets for its subprocess:

- ``HEALWRIGHT_LIVE_CHAOS`` (JSON ``{"selector", "mutation"}``): every browser context
  gets the chaos injector as an init script, the test's context AND the verifier's
  sandbox contexts, so the sandbox sees the same broken page the test sees;
- ``HEALWRIGHT_LIVE_WATCH=1``: a visible, maximised browser at device scale factor 1
  (CSS px == screenshot px for Tier 2), in the record and the heal run alike (same
  geometry for the baselines); the verifier's sandbox runs in a separate HEADLESS browser
  (a private copy nobody sees);
- ``HEALWRIGHT_LIVE_PACE`` (``slow|normal|fast``, heal run in watch mode only): installs
  the director (``healwright.live.show``): paced actions on the test's own page, a
  deferred visible break, overlays, the commentary panel and the end-of-run report;
- ``HEALWRIGHT_LIVE_MODE`` (``on`` / ``off``: HealWright healing, or plain Playwright for
  the comparison run), ``HEALWRIGHT_LIVE_CAPTIONS`` (JSON lines for the CLI),
  ``HEALWRIGHT_LIVE_NARRATION=ai`` (stage headlines written live by the AI model from the
  real facts), ``HEALWRIGHT_LIVE_VIDEO_SIZE`` (backup video frame size),
  ``HEALWRIGHT_LIVE_TIMEOUT_MS`` (the test context's default timeout);
- ``HEALWRIGHT_LIVE_FRAMES`` (a folder): the test page is streamed with Chrome's own
  screencast (``Page.startScreencast``; nothing runs in the page) to ``latest.jpg``, which
  the web app's live view shows.
"""

from __future__ import annotations

import base64
import contextlib
import json
import os
import time
from collections.abc import Callable, Generator, Iterator
from pathlib import Path
from typing import Any

import pytest

from healwright.live import overlay

CHAOS_JS = (Path(__file__).with_name("chaos.js")).read_text(encoding="utf-8")


def chaos_script(selector: str, mutation: str, *, deferred: bool = False) -> str:
    cfg = {"selector": selector, "mutation": mutation, "deferred": deferred}
    return f"({CHAOS_JS.strip()})({json.dumps(cfg)});"


class LivePlugin:
    def __init__(self) -> None:
        env = os.environ
        raw = env.get("HEALWRIGHT_LIVE_CHAOS")
        self.chaos: dict[str, str] | None = json.loads(raw) if raw else None
        self.watch = env.get("HEALWRIGHT_LIVE_WATCH") == "1"
        self.timeout = env.get("HEALWRIGHT_LIVE_TIMEOUT_MS")
        self.video_size = env.get("HEALWRIGHT_LIVE_VIDEO_SIZE")
        frames = env.get("HEALWRIGHT_LIVE_FRAMES")
        self.frames = Path(frames) if frames else None
        self.contexts = 0
        self.hidden_browser: Any = None
        self.director: Any = None
        pace = env.get("HEALWRIGHT_LIVE_PACE")
        if pace and self.chaos:  # headed (watch) or streamed to the web app
            from healwright.live.show import PACES, Director
            from healwright.live.wording import Wording

            captions = env.get("HEALWRIGHT_LIVE_CAPTIONS")
            ai = env.get("HEALWRIGHT_LIVE_NARRATION") == "ai"
            self.director = Director(
                pace=PACES[pace],
                mutation=self.chaos["mutation"],
                selector=self.chaos["selector"],
                mode=env.get("HEALWRIGHT_LIVE_MODE", "on"),
                wording=Wording(None, allow_live=True) if ai else None,
                captions_file=Path(captions) if captions else None,
                model=_model_name(),
            )
            overlay.active = self.director

    # ------------------------------------------------------------------ patches
    def install(self) -> None:
        from playwright.sync_api import Browser, BrowserType, Locator, Page

        original_launch = BrowserType.launch
        original_new_context = Browser.new_context
        plugin = self

        def launch(self: Any, *args: Any, **kwargs: Any) -> Any:
            if plugin.watch:
                extra = ["--start-maximized", "--force-device-scale-factor=1"]
                kwargs["args"] = [*(kwargs.get("args") or []), *extra]
            return original_launch(self, *args, **kwargs)

        def new_context(self: Any, *args: Any, **kwargs: Any) -> Any:
            first = plugin.contexts == 0
            plugin.contexts += 1
            target = self
            if plugin.watch and first:
                kwargs.pop("viewport", None)
                kwargs.pop("device_scale_factor", None)
                kwargs["no_viewport"] = True
                if plugin.video_size and kwargs.get("record_video_dir"):
                    w, _, h = plugin.video_size.partition("x")
                    kwargs["record_video_size"] = {"width": int(w), "height": int(h)}
            elif first and plugin.frames is not None:
                # streamed to the web app: a roomy page (same size in the record run)
                kwargs["viewport"] = {"width": 1600, "height": 1000}
            elif plugin.watch:
                # the verifier's sandbox: a private copy in a headless browser nobody sees
                if plugin.hidden_browser is None:
                    plugin.hidden_browser = original_launch(
                        self.browser_type, headless=True, args=["--force-device-scale-factor=1"]
                    )
                target = plugin.hidden_browser
            context = original_new_context(target, *args, **kwargs)
            if plugin.chaos:
                deferred = first and plugin.director is not None
                context.add_init_script(
                    script=chaos_script(
                        plugin.chaos["selector"], plugin.chaos["mutation"], deferred=deferred
                    )
                )
            if first and plugin.timeout:
                context.set_default_timeout(int(plugin.timeout))
                # page loads keep a generous limit: practice sites can be slow to wake up
                context.set_default_navigation_timeout(30_000)
            return context

        self._launch = original_launch
        BrowserType.launch = launch  # type: ignore[method-assign]
        Browser.new_context = new_context  # type: ignore[method-assign]
        if self.director is None:
            return
        director = self.director

        def type_slowly(locator: Any, value: str) -> None:
            t0 = time.monotonic()
            director.typing(True)
            try:
                locator.press_sequentially(value, delay=director.type_ms())
            finally:
                director.typing(False)
                overlay.add_paused(time.monotonic() - t0)

        def paced_page(name: str) -> Callable[..., Any]:
            original = getattr(Page, name)

            def method(self: Any, *args: Any, **kwargs: Any) -> Any:
                if director.is_main(self):
                    selector = args[0] if name != "goto" and args else None
                    director.before_action(self, name, selector, args)
                    if name == "fill" and director.type_ms() > 0 and len(args) >= 2:
                        original(self, args[0], "", **kwargs)
                        type_slowly(Page.locator(self, args[0]), args[1])
                        return None
                return original(self, *args, **kwargs)

            return method

        def paced_locator(name: str) -> Callable[..., Any]:
            original = getattr(Locator, name)

            def method(self: Any, *args: Any, **kwargs: Any) -> Any:
                page = self.page
                if director.is_main(page):
                    selector = getattr(self._impl_obj, "_selector", None)
                    director.before_action(page, name, selector, (selector, *args))
                    if name == "fill" and director.type_ms() > 0 and args:
                        original(self, "", **kwargs)
                        type_slowly(self, args[0])
                        return None
                return original(self, *args, **kwargs)

            return method

        actions = (
            "click",
            "dblclick",
            "fill",
            "check",
            "uncheck",
            "press",
            "hover",
            "select_option",
        )
        for name in (*actions, "goto"):
            setattr(Page, name, paced_page(name))
        for name in actions:
            setattr(Locator, name, paced_locator(name))

    # ------------------------------------------------------------------ fixtures / hooks
    @pytest.fixture(autouse=True)
    def _healwright_live(self, page: Any) -> Iterator[None]:
        if self.director is not None:
            self.director.main_context = page.context._impl_obj
            self.director.page = page
        if self.frames is not None:
            with contextlib.suppress(Exception):
                self._screencast(page, self.frames)
        if self.watch and self.hidden_browser is None and self.chaos is not None:
            # launch the private-copy browser before the test, so its start-up time is not
            # counted as heal work (in a normal run the sandbox reuses the running browser)
            with contextlib.suppress(Exception):
                browser = page.context.browser
                self.hidden_browser = self._launch(
                    browser.browser_type, headless=True, args=["--force-device-scale-factor=1"]
                )
        yield
        # close here, not at session end: pytest-playwright closes its browser first
        if self.hidden_browser is not None:
            with contextlib.suppress(Exception):
                self.hidden_browser.close()
            self.hidden_browser = None

    @staticmethod
    def _screencast(page: Any, folder: Path) -> None:
        """Stream the page's frames to ``folder/latest.jpg`` (Chrome DevTools screencast)."""
        folder.mkdir(parents=True, exist_ok=True)
        cdp = page.context.new_cdp_session(page)

        def on_frame(params: dict[str, Any]) -> None:
            with contextlib.suppress(Exception):
                tmp = folder / "latest.tmp"
                tmp.write_bytes(base64.b64decode(params["data"]))
                os.replace(tmp, folder / "latest.jpg")
            with contextlib.suppress(Exception):
                cdp.send("Page.screencastFrameAck", {"sessionId": params["sessionId"]})

        cdp.on("Page.screencastFrame", on_frame)
        cdp.send(
            "Page.startScreencast",
            {"format": "jpeg", "quality": 70, "maxWidth": 1600, "maxHeight": 1000},
        )

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_makereport(
        self, item: pytest.Item, call: pytest.CallInfo[None]
    ) -> Generator[None, pytest.TestReport, pytest.TestReport]:
        report = yield
        if report.when == "call" and self.director is not None:
            self.director.finish(report.passed, _events(item.config), _error(report))
        return report


def _model_name() -> str:
    try:
        from healwright.config import load_settings

        return load_settings().groq_model
    except Exception:  # noqa: BLE001 - only a label in the commentary
        return ""


def _error(report: pytest.TestReport) -> str | None:
    """The test's real failure message (first line of the crash), if it failed."""
    if report.passed:
        return None
    crash = getattr(report.longrepr, "reprcrash", None)
    message = getattr(crash, "message", None)
    return str(message) if message else str(report.longrepr)[:300]


def _events(config: pytest.Config) -> list[Any]:
    """This run's heal events (read from the run folder the HealWright plugin writes)."""
    try:
        from healwright.models import HealEvent
        from healwright.plugin import STATS_KEY

        stats = config.stash.get(STATS_KEY, None)
        if stats is None or not stats.run_dir:
            return []
        lines = (Path(stats.run_dir) / "events.jsonl").read_text(encoding="utf-8").splitlines()
        return [HealEvent.model_validate_json(line) for line in lines if line.strip()]
    except Exception:  # noqa: BLE001 - live demo only: no report rather than a crash
        return []


def pytest_configure(config: pytest.Config) -> None:
    plugin = LivePlugin()
    plugin.install()
    config.pluginmanager.register(plugin, "healwright-live")
