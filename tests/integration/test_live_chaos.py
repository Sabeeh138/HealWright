"""healwright live in a real browser, offline: chaos injector and commentary panel.

The page is served by ``page.route`` (no network). Checks that the three mutations do what
the live demo claims, that the look-alike is inert, that a deferred break waits for
``go()``, and that the commentary panel is invisible to HealWright's page scan.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import BrowserContext, Page, Route

from healwright.live.pytest_plugin import chaos_script
from healwright.live.show import PANEL_JS
from healwright.recorder.extract import extract, row_as_dict

pytestmark = pytest.mark.integration

URL = "https://hw-live.test/"
HTML = """<!doctype html><html><body>
<main><h1>Backpack</h1><div id="box"><span class="price">$29.99</span>
<button id="add-to-cart" data-test="add-to-cart" class="btn btn_primary">Add to cart</button>
</div><p id="count">0</p></main>
<script>
document.getElementById("add-to-cart").addEventListener("click", () => {
  const c = document.getElementById("count"); c.textContent = String(Number(c.textContent) + 1);
});
</script></body></html>"""


@pytest.fixture
def site(context: BrowserContext) -> BrowserContext:
    def serve(route: Route) -> None:
        route.fulfill(status=200, content_type="text/html", body=HTML)

    context.route("https://hw-live.test/**", serve)
    return context


def _open(site: BrowserContext, mutation: str, *, deferred: bool = False) -> Page:
    site.add_init_script(script=chaos_script("#add-to-cart", mutation, deferred=deferred))
    page = site.new_page()
    page.goto(URL)
    return page


def test_rename_changes_id_testid_and_classes_only(site: BrowserContext) -> None:
    page = _open(site, "rename")
    assert page.locator("#add-to-cart").count() == 0
    real = page.locator("#cta-7f3a")
    assert real.get_attribute("data-test") == "cta-primary"
    assert "btn_primary" not in (real.get_attribute("class") or "")
    assert real.inner_text() == "Add to cart"
    real.click()
    assert page.locator("#count").inner_text() == "1"


def test_distractor_clone_sits_first_and_does_nothing(site: BrowserContext) -> None:
    page = _open(site, "distractor")
    assert page.locator("#add-to-cart").count() == 0
    ids = page.eval_on_selector_all("#box button", "els => els.map(e => e.id)")
    assert ids == ["add-to-cart-v2", "cta-7f3a"]  # look-alike in the old place, real one after
    page.click("#add-to-cart-v2")
    assert page.locator("#count").inner_text() == "0"  # inert
    page.click("#cta-7f3a")
    assert page.locator("#count").inner_text() == "1"


def test_regression_removes_the_target(site: BrowserContext) -> None:
    page = _open(site, "regression")
    assert page.locator("#box button").count() == 0


def test_deferred_break_waits_for_go(site: BrowserContext) -> None:
    page = _open(site, "rename", deferred=True)
    assert page.locator("#add-to-cart").count() == 1  # the original is shown first
    state = page.evaluate("() => window.__hwChaos.go()")
    assert state["renamedId"] == "cta-7f3a"
    assert page.locator("#add-to-cart").count() == 0


def test_late_rendered_target_is_mutated_too(site: BrowserContext) -> None:
    page = _open(site, "regression")
    page.evaluate(
        """() => { const b = document.createElement('button'); b.id = 'add-to-cart';
        b.textContent = 'Add to cart'; document.body.appendChild(b); }"""
    )
    page.wait_for_timeout(50)
    assert page.locator("#add-to-cart").count() == 0


def test_commentary_panel_is_invisible_to_healwright(site: BrowserContext) -> None:
    page = site.new_page()
    page.goto(URL)
    before = extract(page)
    page.evaluate(PANEL_JS)
    payload = {
        "step": "Step 3 of 6",
        "chips": [{"label": "Search", "state": "current"}],
        "mood": "analysing",
        "kind": "thinking",
        "title": "The search",
        "caption": "HealWright compares every button on the page.",
        "details": ["`#add-to-cart"],
        "meters": [{"rank": 1, "label": "Add to cart", "value": 0.88}],
        "report": None,
    }
    page.evaluate("(p) => window.__hwPanel.render(p)", payload)
    after = extract(page)
    names = lambda snap: [row_as_dict(r)["name"] for r in snap["rows"]]  # noqa: E731
    assert names(after) == names(before)  # the panel's buttons are never options
    assert after["state"]["nodes"] == before["state"]["nodes"] + 1  # one constant host
    assert after["has_shadow_roots"] is False  # closed root: not even visible as a root
    page.evaluate(PANEL_JS)  # idempotent
    assert page.locator("[data-healwright-commentary]").count() == 1
    page.click("#add-to-cart")  # clicks pass through the panel host
    assert page.locator("#count").inner_text() == "1"


def test_lookalike_never_matches_a_class_selector(context: BrowserContext) -> None:
    def serve(route: Route) -> None:
        route.fulfill(
            status=200,
            content_type="text/html",
            body='<div id="h"><a class="cart_link" href="#cart">Cart</a></div>',
        )

    context.route("https://hw-live.test/**", serve)
    context.add_init_script(script=chaos_script(".cart_link", "distractor"))
    page = context.new_page()
    page.goto(URL)
    assert page.locator(".cart_link").count() == 0  # neither the real one nor the look-alike
    assert page.locator("#h a").count() == 2
