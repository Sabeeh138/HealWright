"""Live-heal preset: saucedemo.com, a public site built for test-automation practice.

Logs in with the site's PUBLIC demo account (shown on its login page), opens one
product and adds it to the cart. Nothing is ever bought and no personal data is
entered: the flow stops at the cart badge.

The target is the "Add to cart" button on the product's own page, the only one
there, so "the right button" is unambiguous. The site's URL comes from
``--base-url`` (``healwright live --url``). Plain sync Playwright, literal selectors.

    healwright live --url https://www.saucedemo.com --flow flows/saucedemo_cart.py \
        --mutation rename --watch
"""

from playwright.sync_api import Page, expect

# The step ``healwright live`` breaks (its ``--target`` default).
CHAOS_TARGET = "#add-to-cart"
# What the test does, in plain words (the commentary's first caption in watch mode).
STORY = "it logs in and tries to add a backpack to the cart"


def test_add_backpack_to_cart(page: Page) -> None:
    page.goto("/")
    page.fill("#user-name", "standard_user")
    page.fill("#password", "secret_sauce")
    page.click("#login-button")
    page.click("#item_4_title_link")
    # wait for the product page (HealWright fingerprints the target before the click)
    expect(page.locator(".inventory_details_name")).to_have_text("Sauce Labs Backpack")
    page.click("#add-to-cart")
    expect(page.locator(".shopping_cart_badge")).to_have_text("1")
