"""Try it: any saucedemo.com URL maps to a ready-made test; every other site is refused."""

from __future__ import annotations

import ast

import pytest

from healwright.live.saucedemo import UrlError, plan_for_url

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("url", "page", "selector"),
    [
        ("https://www.saucedemo.com/", "login", "#login-button"),
        ("saucedemo.com", "login", "#login-button"),
        ("https://www.saucedemo.com/inventory.html", "product", "#add-to-cart"),
        ("https://www.saucedemo.com/inventory-item.html?id=0", "product", "#add-to-cart"),
        ("https://www.saucedemo.com/cart.html", "cart", "#checkout"),
        ("https://www.saucedemo.com/checkout-step-two.html", "cart", "#checkout"),
        ("https://www.saucedemo.com/some/unknown/page", "login", "#login-button"),
    ],
)
def test_saucedemo_pages_map_to_ready_tests(url: str, page: str, selector: str) -> None:
    plan = plan_for_url(url)
    assert plan.page == page
    assert plan.selector == selector
    assert plan.url.startswith("https://www.saucedemo.com/")
    tree = ast.parse(plan.source)  # valid Python
    consts = {
        n.targets[0].id: n.value.value  # type: ignore[attr-defined]
        for n in tree.body
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)
    }
    assert consts["CHAOS_TARGET"] == selector
    assert f"page.click({selector!r})" in plan.source.replace('"', "'")


def test_product_pages_name_the_right_product() -> None:
    plan = plan_for_url("https://www.saucedemo.com/inventory-item.html?id=2")
    assert plan.label == "Add the Sauce Labs Onesie to the cart"
    assert "#item_2_title_link" in plan.source
    assert "'Sauce Labs Onesie'" in plan.source


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/",
        "https://www.saucedemo.com.evil.example/",
        "https://evil.example/?u=https://www.saucedemo.com/",
        "ftp://www.saucedemo.com/",
        "",
        "https://www.saucedemo.com/inventory-item.html?id=9",
        "https://www.saucedemo.com/inventory-item.html?id=1;import os",
    ],
)
def test_everything_else_is_refused(url: str) -> None:
    with pytest.raises(UrlError):
        plan_for_url(url)
