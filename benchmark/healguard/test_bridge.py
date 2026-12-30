import hashlib
import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Page, sync_playwright

from benchmark import run
from benchmark.healguard import bridge, runner
from chaos_store.scenario import iter_scenarios

HERE = Path(__file__).parent


def test_freeze_history() -> None:
    manifest = json.loads((HERE.parent / "eval_freeze.json").read_text())
    files = run.ROOT / "chaos_store/scenarios/eval"
    assert len(manifest["files"]) == 50
    assert {
        f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in files.glob("*.yaml")
    } == manifest["files"]
    assert len([s for s in iter_scenarios() if s.split == "dev"]) == 16
    systems = set()
    for f in run.RESULTS.glob("20*/*-eval*/results.json"):
        data = json.loads(f.read_text(encoding="utf-8"))
        systems.add(data["system"])
        agg = run.aggregate(data["rows"])
        for k in ("true_heals", "false_heals_on_traps", "outcomes"):
            assert agg[k] == data["aggregate"][k]
    assert systems == set(run.SYSTEMS) - {"healguard"}


def test_isolation(tmp_path: Path) -> None:
    a, b = [runner.configure({}, tmp_path, "verify") for _ in range(2)]
    assert a != b
    a.write_text('{"call":"failed","errors":["node failed"],"events":[]}')
    for report in (a, b):
        with pytest.raises(RuntimeError, match=r"failed|unusable"):
            runner.read_report(report, 1, {})


def test_bad_install(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bridge, "SCRIPT", tmp_path / "bridge.cjs")
    bridge.SCRIPT.write_bytes((HERE / "bridge.cjs").read_bytes())
    with pytest.raises(RuntimeError, match="Cannot find module"):
        bridge.request("capture")
    pkg = tmp_path / "node_modules/healguard"
    pkg.mkdir(parents=True)
    (pkg / "package.json").write_text('{"name":"healguard","version":"1.0.0"}')
    with pytest.raises(RuntimeError, match=r"1\.0\.0"):
        bridge.request("capture")
    bridge.SCRIPT.write_text("console.log('invalid')")
    with pytest.raises(ValueError, match="Expecting value"):
        bridge.request("capture")
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(FileNotFoundError):
        bridge.request("capture")


def test_timeout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    script = tmp_path / "stall.cjs"
    script.write_text("setInterval(()=>{},1000)")
    monkeypatch.setattr(bridge, "SCRIPT", script)
    real = subprocess.run

    def short(*args: Any, **kw: Any) -> Any:
        assert kw["timeout"] == 12
        kw["timeout"] = 0.25
        return real(*args, **kw)

    monkeypatch.setattr(subprocess, "run", short)
    with pytest.raises(subprocess.TimeoutExpired):
        bridge.request("capture")


def test_invalid() -> None:
    with pytest.raises(RuntimeError, match="Error"):
        bridge.request("source", original={})


def test_native() -> None:
    cmd = ["node", str(HERE / "native.cjs")]
    if os.getenv("HG_TEST_BROWSER"):
        cmd.append(os.environ["HG_TEST_BROWSER"])
    data = json.loads(subprocess.check_output(cmd, timeout=45))
    assert (
        bridge.request("compare", original=data["original"], now=data["now"]) == data["comparison"]
    )
    assert data["policies"] == {
        "default": {"continue": True, "verdict": "uncertain"},
        "strict": {"continue": False, "verdict": "uncertain"},
    }
    return_data = data["decision"]
    assert return_data["status"] == "abstained"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page()
            page.set_content("<button>Cancel this order</button>")
            actual = bridge.decide(page, data["original"])["decision"]
            for decision in (actual, return_data):
                decision.pop("at")
            assert actual == return_data
        finally:
            browser.close()


def test_decisions(page: Page) -> None:
    source = bridge.request("capture")["source"]
    page.set_content("<button id=a>Cancel order</button>")
    fp = page.locator("#a").evaluate(source)
    for html, want in [
        ("<button id=a>Cancel order</button>", "accepted"),
        ("<button id=b class=new>Cancel order</button>", "accepted"),
        ("<button>Cancel this order</button>", "abstained"),
        ("<button>Cancelar pedido</button>", "blocked"),
        ("<button>Confirm order</button>", "blocked"),
        ("<button>Cancel order</button>" * 2, "blocked"),
        ("<p>Gone</p>", "rejected"),
    ]:
        page.set_content(html)
        d = bridge.decide(page, fp)["decision"]
        if want == "blocked":
            assert d["status"] != "accepted"
        else:
            assert d["status"] == want
    page.set_content("<button>Quitar cupón</button>")
    assert page.locator("button").evaluate(source)["name"] == "quitar cupón"


def test_wrong_action(page: Page) -> None:
    from chaos_store.serve import serve_in_thread

    with serve_in_thread() as url:
        page.goto(url + "/product/1")
        session = next(c["value"] for c in page.context.cookies() if c["name"] == "cw_session")
        with page.expect_response("**/api/wishlist"):
            page.click("text=Add to wishlist")
        fired = run.actions(url, session)
    assert fired == ["add_to_wishlist"]
    assert run.classify(iter_scenarios()[0], False, fired, ["add_to_cart"], True) == "false_heal"
