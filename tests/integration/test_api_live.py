"""Try it API with a fake engine run (no browser, no network).

The fake runner behaves like ``live.runner.run_live`` from the outside: it writes output
lines, reports director events through ``on_caption``, writes a screencast frame and a
summary. The API must pass all of it through unchanged.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from healwright.api import create_app
from healwright.api.app import Paths
from healwright.api.demo import DemoRunner
from healwright.api.live import SITES, LiveLab
from healwright.api.public import VERCEL_SITE, PublicOptions

pytestmark = pytest.mark.integration

API = "/api/v1"
ROOT = Path(__file__).resolve().parents[2]


class FakeRunner:
    def __init__(self) -> None:
        self.release = threading.Event()
        self.release.set()
        self.calls: list[dict[str, Any]] = []
        self.code = 0

    def __call__(self, url: str, flow: Path, mutation: str, **kw: Any) -> int:
        self.calls.append({"url": url, "flow": flow, "mutation": mutation, **kw})
        out, on_caption, stream = kw["out"], kw["on_caption"], kw["stream_dir"]
        out.write("[1/3] green run (record baselines)... PASS (1.0 s)\n")
        out.write("[2/3] change applied in our browser only: rename on #add-to-cart\n")
        on_caption("without", {"step": "Step 1 of 3", "stage": "The test", "caption": "c1"})
        out.write("[3/3] run WITH HealWright...")
        on_caption(
            "with",
            {"event": "Scanned 8 interactive elements", "tech": "snapshot 60 ms", "t": "  1.00s"},
        )
        if stream is not None:  # headless runs stream frames; visible-window runs do not
            stream.mkdir(parents=True, exist_ok=True)
            (stream / "latest.jpg").write_bytes(b"\xff\xd8fake-jpeg")
        self.release.wait(10)
        kw["collect"].append({"mutation": mutation, "report": {"badge": "PASSED", "rows": []}})
        out.write("\ntest PASSED (2.0 s wall clock)\n")
        return self.code


@pytest.fixture
def env(tmp_path: Path) -> dict[str, Any]:
    paths = Paths(
        repo_root=ROOT,
        artifact_root=tmp_path / "artifacts",
        results_root=tmp_path / "results",
        frontend_dist=tmp_path / "dist",
        demo_work=tmp_path / "demo",
    )
    runner = FakeRunner()
    lab = LiveLab(ROOT, tmp_path / "live-web", runner=runner)
    demo = DemoRunner(tmp_path / "artifacts", tmp_path / "demo")
    return {
        "client": TestClient(create_app(paths, demo, live=lab)),
        "runner": runner,
        "paths": paths,
    }


def _wait_done(client: TestClient, run_id: str) -> dict[str, Any]:
    for _ in range(100):
        data: dict[str, Any] = client.get(f"{API}/live/runs/{run_id}").json()
        if not data["running"]:
            return data
        time.sleep(0.05)
    raise AssertionError("live run did not finish")


def test_sites_list_only_practice_sites_with_existing_flows() -> None:
    for site in SITES:
        assert site["url"].startswith("https://")
        for test in site["tests"]:
            assert (ROOT / test["flow"]).is_file(), test["flow"]


def test_run_passes_engine_output_through_unchanged(env: dict[str, Any]) -> None:
    client = env["client"]
    listed = client.get(f"{API}/live/sites").json()
    assert listed["enabled"] is True
    assert "flow" not in listed["items"][0]["tests"][0]  # file paths stay server-side
    res = client.post(
        f"{API}/live/runs",
        json={"site": "saucedemo", "test": "saucedemo-cart", "mutation": "rename", "watch": False},
    )
    assert res.status_code == 202
    run = _wait_done(client, res.json()["id"])
    assert run["stage"] == "done"
    assert run["phase"] == "complete"
    assert run["lines"][0].startswith("[1/3] green run")
    assert run["events"][0] == {
        "phase": "without",
        "scenario": "",
        "step": "Step 1 of 3",
        "stage": "The test",
        "caption": "c1",
    }
    assert run["events"][1]["event"] == "Scanned 8 interactive elements"
    assert run["summaries"][0]["report"]["badge"] == "PASSED"
    assert "CHAOS_TARGET" in run["flow_code"]
    call = env["runner"].calls[0]
    assert call["url"] == "https://www.saucedemo.com"
    assert call["flow"] == Path("flows/saucedemo_cart.py")
    assert call["pace"] == "normal"
    assert call["watch"] is False
    frame = client.get(f"{API}/live/runs/{run['id']}/frame")
    assert frame.status_code == 200
    assert frame.headers["content-type"] == "image/jpeg"
    assert frame.headers["cache-control"] == "no-store"
    tail = client.get(f"{API}/live/runs/{run['id']}", params={"since": 2, "events_since": 1}).json()
    assert tail["lines"] == run["lines"][2:]
    assert len(tail["events"]) == 1


def test_one_run_at_a_time_and_unknown_tests(env: dict[str, Any]) -> None:
    client, runner = env["client"], env["runner"]
    runner.release.clear()
    first = client.post(f"{API}/live/runs", json={"site": "saucedemo", "test": "saucedemo-login"})
    assert first.status_code == 202
    assert client.get(f"{API}/live/current").json()["run"]["id"] == first.json()["id"]
    busy = client.post(f"{API}/live/runs", json={"site": "saucedemo", "test": "saucedemo-login"})
    assert busy.status_code == 409
    assert busy.json()["error"]["code"] == "LIVE_BUSY"
    runner.release.set()
    _wait_done(client, first.json()["id"])
    assert client.get(f"{API}/live/current").json()["run"] is None
    wrong = client.post(f"{API}/live/runs", json={"site": "no-such-site", "test": "saucedemo-cart"})
    assert wrong.status_code == 404
    bad = client.post(
        f"{API}/live/runs", json={"site": "x", "test": "y", "url": "https://evil.example"}
    )
    assert bad.status_code == 422  # no free URLs: extra fields are rejected


def test_a_flow_that_does_not_pass_first_is_reported(env: dict[str, Any]) -> None:
    env["runner"].code = 2
    res = env["client"].post(
        f"{API}/live/runs", json={"site": "saucedemo", "test": "saucedemo-cart"}
    )
    run = _wait_done(env["client"], res.json()["id"])
    assert run["stage"] == "error"
    assert "did not pass on the unchanged site" in run["error"]


def test_hosted_web_app_may_reach_the_local_engine(env: dict[str, Any]) -> None:
    pre = env["client"].options(
        f"{API}/live/sites",
        headers={
            "Origin": VERCEL_SITE,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Private-Network": "true",
        },
    )
    assert pre.status_code == 200, pre.text
    assert pre.headers["access-control-allow-origin"] == VERCEL_SITE
    assert pre.headers["access-control-allow-private-network"] == "true"


def test_public_mode_disables_live_runs(env: dict[str, Any], tmp_path: Path) -> None:
    lab = LiveLab(ROOT, tmp_path / "w", runner=FakeRunner())
    demo = DemoRunner(tmp_path / "artifacts", tmp_path / "demo")
    client = TestClient(create_app(env["paths"], demo, public=PublicOptions(public=True), live=lab))
    assert client.get(f"{API}/live/sites").json()["enabled"] is False
    res = client.post(f"{API}/live/runs", json={"site": "saucedemo", "test": "saucedemo-cart"})
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "LIVE_DISABLED"


def test_without_a_url_the_engine_picks_a_saucedemo_test(env: dict[str, Any]) -> None:
    res = env["client"].post(f"{API}/live/runs", json={"mutation": "rename"})
    assert res.status_code == 202
    run = _wait_done(env["client"], res.json()["id"])
    assert run["site"]["id"] == "saucedemo"
    assert env["runner"].calls[-1]["url"] == "https://www.saucedemo.com"


def test_try_it_runs_open_a_visible_browser_by_default(env: dict[str, Any]) -> None:
    res = env["client"].post(f"{API}/live/runs", json={"mutation": "rename"})
    _wait_done(env["client"], res.json()["id"])
    call = env["runner"].calls[-1]
    assert call["watch"] is True
    assert call["stream_dir"] is None  # the test runs in its own Chrome window: no frames


def test_any_saucedemo_url_runs_its_test_and_others_are_refused(env: dict[str, Any]) -> None:
    client = env["client"]
    plan = client.get(f"{API}/live/plan", params={"url": "https://www.saucedemo.com/cart.html"})
    assert plan.status_code == 200
    assert plan.json()["page"] == "cart"
    bad = client.get(f"{API}/live/plan", params={"url": "https://example.com/"})
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "BAD_URL"
    refused = client.post(f"{API}/live/runs", json={"url": "https://example.com/"})
    assert refused.status_code == 422
    res = client.post(
        f"{API}/live/runs",
        json={"url": "https://www.saucedemo.com/inventory-item.html?id=0", "mutation": "rename"},
    )
    assert res.status_code == 202
    run = _wait_done(client, res.json()["id"])
    assert run["test"]["label"] == "Add the Sauce Labs Bike Light to the cart"
    assert "#item_0_title_link" in run["flow_code"]
    call = env["runner"].calls[-1]
    assert call["url"] == "https://www.saucedemo.com"
    flow = ROOT / call["flow"]
    assert flow.read_text(encoding="utf-8") == run["flow_code"]
    flow.unlink()  # generated into the repo's git-ignored flows/generated/
