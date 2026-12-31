"""Checks on the archived review snapshot, kept outside default pytest discovery."""

import json
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Page

from benchmark.healguard import bridge, plugin
from benchmark.healguard.report import read
from healwright.models import StepKey

BASE = Path(__file__).parent / "evidence"


def test_repeats() -> None:
    def normalized(name: str) -> list[Any]:
        data = read(next((BASE / name).glob("*/*/results.json")))
        rows = data["rows"]
        assert len(rows) == 50
        assert data["aggregate"]["errors"] == 0
        for r in rows:
            for e in r["events"]:
                del e["decision"]["at"]
        return [
            (
                r["id"],
                r["clean"],
                r["fired"],
                r["outcome"],
                r["test_passed"],
                [e["decision"] for e in r["events"]],
            )
            for r in rows
        ]

    assert normalized("eval1") == normalized("eval2")


def test_snapshot_replay() -> None:
    for name in ("eval1", "eval2"):
        rows = read(next((BASE / name).glob("*/*/results.json")))["rows"]
        for row in rows:
            for event in row["events"]:
                original = event["original"]
                source = bridge.request("source", original=original)["source"]
                snapshot = {"source": source, "data": event["snapshot"]}
                assert snapshot["data"]["omitted"] == 0
                actual = bridge.request("decide", original=original, snapshot=snapshot)["decision"]
                expected = event["decision"]
                actual.pop("at")
                expected.pop("at")
                assert actual == expected, row["id"]


def test_identical_policy_inputs() -> None:
    for line in (BASE / "direct1/direct.jsonl").read_bytes().splitlines():
        for ctrl in json.loads(line)["controls"].values():
            v = ctrl["comparison"]["verdict"]
            for mode, check in ctrl["policies"].items():
                assert check["verdict"] == v
                assert check["continue"] == (
                    v == "same" or (mode == "default" and v == "uncertain")
                )


def test_capture_isolation(page: Page, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HG_ROOT", str(tmp_path))
    monkeypatch.setenv("HG_PHASE", "record")
    key = StepKey(test_nodeid="private-test", selector="#base", action="click", occurrence=0)
    adapter = plugin.Adapter()
    page.set_content("<button id=base>Original</button>")
    adapter.before_action(page, key, page.locator("button"), None)
    before = plugin.path_for(key).read_bytes()
    page.set_content("<button id=other>Replacement</button>")
    adapter.before_action(page, key, page.locator("button"), None)
    real = bridge.request

    def inspect(op: str, **payload: Any) -> dict[str, Any]:
        assert set(payload) == ({"original", "snapshot"} if op == "decide" else {"original"})
        assert "private-test" not in json.dumps(payload)
        return real(op, **payload)

    monkeypatch.setattr(bridge, "request", inspect)
    bridge.decide(page, json.loads(before))
    assert plugin.path_for(key).read_bytes() == before


def test_dashboard(page: Page) -> None:
    page.goto((BASE / "dashboard.html").resolve().as_uri())
    assert page.locator("section").count() == 7
    page.locator("input").fill("eval-35")
    assert page.locator("section").nth(5).locator("tbody tr:visible").count() == 1
