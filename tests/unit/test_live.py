"""healwright live: expectations, report card, pacing, pause clock, caption checks (no browser)."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from healwright.cli import main as cli_main
from healwright.live import overlay
from healwright.live.runner import expectation, flow_constant, flow_target, wording_file
from healwright.live.show import PACES, build_report, plan_for, site_name
from healwright.live.wording import Wording, cache_key, valid
from tests import factories as f

pytestmark = pytest.mark.unit

FLOW = Path(__file__).resolve().parents[2] / "flows" / "saucedemo_cart.py"


def _event(status: str, ident: str = "cta-7f3a", diff: str | None = "--- a\n+++ b\n") -> object:
    chosen = f.candidate(fingerprint=f.fingerprint(attributes={"id": ident}))
    decision = f.decision(status=status, chosen=chosen if status == "healed" else None)
    return f.heal_event(decision=decision, diff=diff if status == "healed" else None)


def test_flow_constants_are_read_without_importing() -> None:
    assert flow_target(FLOW) == "#add-to-cart"
    assert flow_constant(FLOW, "STORY") == "it logs in and tries to add a backpack to the cart"
    assert flow_constant(FLOW, "MISSING") is None
    assert wording_file(FLOW).name == "saucedemo_cart.wording.json"


@pytest.mark.parametrize(
    ("mutation", "passed", "status", "ident", "met"),
    [
        ("rename", True, "healed", "cta-7f3a", True),
        ("rename", False, "needs_human", "", False),
        ("distractor", True, "healed", "cta-7f3a", True),
        ("distractor", True, "healed", "add-to-cart-v2", False),  # the look-alike: false heal
        ("distractor", False, "regression_suspected", "", True),  # staying red is safe
        ("regression", False, "regression_suspected", "", True),
        ("regression", True, "healed", "back-to-products", False),
    ],
)
def test_expectations(mutation: str, passed: bool, status: str, ident: str, met: bool) -> None:
    ok, _why = expectation(mutation, passed, [_event(status, ident)])  # type: ignore[list-item]
    assert ok is met


def test_report_card_badges() -> None:
    healed = build_report("rename", "Add to cart", True, [_event("healed")])  # type: ignore[list-item]
    assert healed["badge"] == "PASSED"
    rows = dict(healed["rows"])
    assert rows["Fix"] == "Prepared for review"
    assert rows["As expected"] == "Yes"
    assert "demo pauses excluded" in rows["Heal time"]
    red = build_report("regression", "Add to cart", False, [_event("regression_suspected")])  # type: ignore[list-item]
    assert red["badge"] == "FAILED"
    assert dict(red["rows"])["As expected"] == "Yes"
    review = build_report("rename", "Add to cart", False, [_event("needs_human")])  # type: ignore[list-item]
    assert review["badge"] == "NEEDS REVIEW"


def test_plans_and_pacing() -> None:
    assert plan_for("rename") == ["test", "break", "search", "ai", "check", "result"]
    assert "lookalike" in plan_for("distractor")
    assert "refuse" in plan_for("regression")
    slow = PACES["slow"]
    assert slow.action_ms == 800
    assert slow.hold_ms("three short words") == 3000  # floor
    assert slow.hold_ms(" ".join(["w"] * 20)) == 6000  # 0.3 s per word
    assert PACES["fast"].hold_ms("x") < slow.hold_ms("x")
    assert site_name("https://www.saucedemo.com/inventory.html") == "saucedemo.com"


def test_pause_clock_is_plain_monotonic_until_pauses_are_added() -> None:
    before = overlay.paused_total()
    assert abs(overlay.work_clock() - (time.monotonic() - before)) < 0.05
    overlay.add_paused(1.5)
    try:
        assert overlay.paused_total() == pytest.approx(before + 1.5)
        overlay.add_paused(-3)  # negative durations are ignored
        assert overlay.paused_total() == pytest.approx(before + 1.5)
    finally:
        overlay._paused_s = before


def test_emit_is_a_no_op_without_a_handler_and_never_raises() -> None:
    assert overlay.active is None
    overlay.emit("failed", object())  # type: ignore[arg-type]  # no handler: returns at once

    class Boom:
        def handle(self, stage: str, page: object, data: dict[str, object]) -> None:
            raise RuntimeError("overlay broke")

    class FakePage:
        def is_closed(self) -> bool:
            return False

    overlay.active = Boom()
    try:
        overlay.emit("failed", FakePage())  # type: ignore[arg-type]
    finally:
        overlay.active = None


def test_caption_polish_validation() -> None:
    facts = {"button": "Add to cart", "site": "saucedemo.com"}
    template = "We renamed the 'Add to cart' button. The test can no longer find it."
    assert valid(
        "The 'Add to cart' button was renamed, so the test cannot find it.", facts, template
    )
    assert not valid("The button was renamed 3 times.", facts, template)  # new number
    assert not valid("Amazon renamed the button.", facts, template)  # new name
    assert not valid("The 'Checkout' button was renamed.", facts, template)  # new quoted text
    assert not valid(" ".join(["word"] * 26), facts, template)  # too long
    assert not valid("line one\nline two", facts, template)


def test_wording_uses_template_offline_and_valid_cache(tmp_path: Path) -> None:
    template = "The test passes."
    cache = tmp_path / "w.json"
    assert Wording(cache).say("result", {}, template) == template  # no cache, no live call
    key = cache_key("result", {}, template)
    cache.write_text(f'{{"{key}": "The test passes now."}}', encoding="utf-8")
    assert Wording(cache).say("result", {}, template) == "The test passes now."
    cache.write_text(f'{{"{key}": "The test passes 100 percent."}}', encoding="utf-8")
    assert Wording(cache).say("result", {}, template) == template  # invalid cached reply


def test_cli_rejects_unknown_mutation_and_pace() -> None:
    with pytest.raises(SystemExit):
        cli_main(["live", "--url", "https://x", "--flow", "f.py", "--mutation", "explode"])
    with pytest.raises(SystemExit):
        cli_main(
            ["live", "--url", "https://x", "--flow", "f.py", "--mutation", "all", "--pace", "x"]
        )


def test_native_report_shows_the_real_error() -> None:
    from healwright.live.show import native_report

    err = "playwright._impl._errors.TimeoutError: Page.click: Timeout 5000ms exceeded."
    card = native_report("rename", "Add to cart", False, err, 6.6)
    assert card["badge"] == "FAILED"
    rows = dict(card["rows"])
    assert rows["HealWright"] == "Off"
    assert rows["Error"] == err
    assert rows["Time lost"].startswith("6.6 s")


def test_narration_rejects_jargon_and_exclamations() -> None:
    template = "HealWright compared the buttons on the page."
    assert not valid("HealWright compared every candidate on the page.", {}, template)
    assert not valid("HealWright compared the buttons on the page!", {}, template)
    assert valid("HealWright compared the buttons on the page.", {}, template)


def test_first_error_line_is_taken_from_pytest_output() -> None:
    from healwright.live.runner import _first_error

    out = "F\n=== FAILURES ===\n>   page.click('#x')\nE   playwright._impl._errors.TimeoutError: Page.click: Timeout 5000ms exceeded.\nE   Call log:\n"
    assert _first_error(out).startswith("playwright._impl._errors.TimeoutError")
    assert _first_error("1 passed") == ""
