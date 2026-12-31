"""Benchmark only. Loaded explicitly with the product plugin disabled."""

import hashlib
import json
import os
import time
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Error, Page

from healwright.models import StepKey
from healwright.plugin.proxy import ActionTracker, PageProxy, RunStats

from .bridge import decide, request


def path_for(key: StepKey) -> Path:
    digest = hashlib.sha256(key.model_dump_json().encode()).hexdigest()
    return Path(os.environ["HG_ROOT"]) / digest


class Adapter:
    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []
        self.errors: list[str] = []
        self.source = request("capture")["source"] if os.environ["HG_PHASE"] == "record" else None

    def before_goto(self, page: Page) -> None:
        pass

    def before_action(self, page: Page, key: StepKey, target: Any, source_line: int | None) -> None:
        fp = target.evaluate(self.source, timeout=5000)
        path = path_for(key)
        if not path.exists():
            path.write_text(json.dumps(fp), encoding="utf-8")

    def probe_kwargs(self, kwargs: dict[str, Any]) -> dict[str, Any]:
        return kwargs

    def handle(
        self,
        tracker: ActionTracker,
        page: Page,
        key: StepKey,
        via: str,
        selector: str,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        error: Error,
        retry: Any,
    ) -> Any:
        start = time.perf_counter()
        try:
            original = json.loads(path_for(key).read_text(encoding="utf-8"))
            details = decide(page, original)
        except Exception as exc:  # retain any IPC, baseline or browser failure
            self.errors.append(
                f"{type(exc).__name__} after {time.perf_counter() - start:.3f}s: {exc}"
            )
            raise
        d = details["decision"]
        event = {
            "status": "healed" if d["status"] == "accepted" else d["status"],
            "tier": None,
            "reason": d["explanation"],
            "bridge_ms": (time.perf_counter() - start) * 1000,
            "step": key.model_dump(),
            "via": via,
            **details,
        }
        self.events.append(event)
        event["total_ms"] = event["bridge_ms"]
        if d["status"] != "accepted":
            raise error
        try:
            result = getattr(Page.locator(page, d["selector"]), key.action)(*args, **kwargs)
        except Error as exc:
            event["action_error"] = str(exc)
            raise
        finally:
            event["total_ms"] = (time.perf_counter() - start) * 1000
        tracker.healed = True
        return result


@pytest.hookimpl(trylast=True)
def pytest_configure(config: pytest.Config) -> None:
    config.pluginmanager.register(Fixtures())


class Fixtures:
    @pytest.fixture
    def page(self, page: Page, request: Any) -> Page:
        adapter = Adapter()
        record = adapter.source is not None
        tracker = ActionTracker(
            request.node.nodeid,
            RunStats(),
            observers=[adapter] if record else (),
            healer=None if record else adapter,
        )
        request.node._hg = (adapter, tracker)
        return PageProxy(page, tracker)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: Any, call: Any) -> Generator[None, Any, None]:
    result = yield
    report = result.get_result()
    if not hasattr(item, "_hg"):
        return
    adapter, tracker = item._hg
    if report.when != "call" and not report.passed:
        adapter.errors.append(f"pytest {report.when} failed")
    if report.when == "call":
        item._hg_call = report.outcome
        if call.excinfo and not call.excinfo.errisinstance((Error, AssertionError)):
            adapter.errors.append(str(call.excinfo.value))
    if report.when == "teardown":
        if tracker.stats.recording_errors or not getattr(item, "_hg_call", None):
            adapter.errors.append("incomplete recording or test")
        Path(os.environ["HG_REPORT"]).write_text(
            json.dumps(
                {
                    "events": adapter.events,
                    "errors": adapter.errors,
                    "call": getattr(item, "_hg_call", None),
                }
            ),
            encoding="utf-8",
        )
