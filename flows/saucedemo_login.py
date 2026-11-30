"""Live-heal preset: saucedemo.com (a public practice site for test automation): log in.

Uses the site's PUBLIC demo account (shown on its login page). The step HealWright
breaks is the Login button. Plain sync Playwright, literal selectors.
"""

import re

from playwright.sync_api import Page, expect

CHAOS_TARGET = "#login-button"
STORY = "it logs in with the public demo account"


def test_log_in(page: Page) -> None:
    page.goto("/")
    page.fill("#user-name", "standard_user")
    page.fill("#password", "secret_sauce")
    page.click("#login-button")
    expect(page).to_have_url(re.compile(r"/inventory\.html$"))
