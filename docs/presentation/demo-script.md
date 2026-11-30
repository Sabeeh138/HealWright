# HealWright demo script

Length: about 7 minutes live, plus questions. Everything runs offline in replay mode (recorded model replies), so Wi-Fi is not needed. Backup: `docs/presentation/healwright-demo.webm` (play it if anything goes wrong; do not debug live).

Setup before the talk (see the demo-day checklist in `docs/RUNBOOK.md`):

```bash
uv run healwright serve          # http://127.0.0.1:8000
```

Open three tabs: `/` (overview), `/demo`, `/benchmarks`. Do one warm-up run of dev-01 on `/demo`.

---

## 1. The problem (45 s) · tab `/`

> "UI tests break all the time for reasons that are not bugs: an id gets renamed, a class is refactored, a button's text changes. Self-healing tools promise to fix that automatically. The catch: most of them pick the closest-looking element and call it fixed. On a page with a look-alike button, that turns a real bug into a green test. That is worse than a red test."

Point at the headline number on the overview: heal rate, and zero false heals.

## 2. How HealWright works (60 s) · tab `/`, "How it works"

> "On every green run, HealWright records two things for each step: a fingerprint of the element and the network calls the click causes. When a selector breaks, it scores every candidate element against the fingerprint. If one clearly wins, that's Tier 1, no AI. If it's a close call, a vision model picks a numbered mark, never code. Then the important part: the chosen element is clicked in a sandboxed copy of the page, and its network effect must match the recording. Only then does the test continue, and HealWright writes a patch you review."

## 3. Live: a harmless UI change heals (90 s) · tab `/demo`

1. Pick **dev-01-id-rename**. Say: "the Add-to-cart button's id was renamed".
2. Click **Open the broken shop**: a new tab shows the shop with the change applied. Close it.
3. Tick **Watch it happen**, then **Break it and run the test**.
4. A browser window opens, slowed down: the store loads, the old selector fails, HealWright clicks the right button.
5. Back in the app, the progress steps tick through; the screenshots fill in (clean run, page at failure, after heal); the verdict says **Healed**.

> "The verdict is not HealWright's opinion: it comes from the store's own server log: the right action fired."

## 4. Live: the look-alike trap (60 s) · tab `/demo`

1. Pick **dev-07-distractor** (untick Watch it happen to save time), run it.

> "Here the real button was renamed and an identical-looking Cancel button sits in its place. A greedy healer clicks Cancel. HealWright's verifier sees the click would send a DELETE instead of the recorded POST, and refuses it."

Result: healed to the **true** target (or red). Never the look-alike.

## 5. The evidence for one heal (60 s) · click "Open heal event"

Walk the heal event page top to bottom:

- before / Set-of-Mark screenshots
- the decision timeline: Tier 1 → (Tier 2) → sandbox verification → live re-check → patch
- the candidate table with per-feature scores and the gate margin
- expected vs observed behaviour: the network calls compared
- the patch, and **Accept** / **Apply** (apply is optional; it edits the test file)

## 6. Results (75 s) · tab `/benchmarks` (or the chart PNGs in `docs/presentation/charts/`)

> "We built a benchmark of 50 frozen scenarios, 10 of them traps that must stay red, and ran six systems."

- **Heal rate**: HealWright 99.2% (3 runs).
- **False heals**: greedy healing 6 per run, HealWright 0 in every run.
- **The verifier experiment**: same recorded AI answers, verifier on vs off: 0 vs 3 false heals. That one switch is the difference.
- **No-AI share**: 92% of heals need no model call.
- Every HealWright patch applies cleanly with `git apply --check`.

## 7. Close (20 s)

> "HealWright fixes the selectors that broke for harmless reasons, proves each fix against recorded behaviour, and leaves the test red when it can't prove it. Self-healing tests that never lie."

---

## 8. Live heal on a real website (about 3 minutes per scenario) · terminal + browser

A real public practice site (saucedemo.com, built for test-automation practice), a real
Playwright test (`flows/saucedemo_cart.py`: public demo login, open the Sauce Labs
Backpack, add it to the cart; nothing is ever bought). We break the page **in our own
browser only** and HealWright heals it live. The panel on the right of the page is the
engine's live commentary: every line is a backend event at the moment it happens, with
its engine time (demo pauses excluded). Needs internet (the site, and Groq for the AI
second opinion and the live-written headlines).

Before: close desktop Chrome and other heavy apps (8 GB RAM). Terminal in the repo root.

**The three commands** (each runs: a normal green run that records how the page works,
then the same test on the changed page WITHOUT HealWright (plain Playwright fails for
real), then WITH HealWright):

```bash
uv run healwright live --url https://www.saucedemo.com --flow flows/saucedemo_cart.py --mutation rename --watch
uv run healwright live --url https://www.saucedemo.com --flow flows/saucedemo_cart.py --mutation distractor --watch
uv run healwright live --url https://www.saucedemo.com --flow flows/saucedemo_cart.py --mutation regression --watch
```

Or all three in a row with one combined report at the end (about 8 to 9 minutes):

```bash
uv run healwright live --url https://www.saucedemo.com --flow flows/saucedemo_cart.py --mutation all --watch
```

Presenter controls on the page: **Space** pauses/resumes, **Right arrow** skips the current
hold (or the Pause / Next buttons in the panel). `--pace normal` or `--pace fast` if time
is short; `--narration template` skips the AI-written headlines (no Groq needed for them).

What to say while it runs:

1. **Rename:** "The site renamed its Add to cart button. Without HealWright the test simply
   times out (you see Playwright's real error). With HealWright, it ranks every button,
   proves the best match on a private copy, clicks it, and writes the fix."
2. **Look-alike (the strongest moment):** "Now there is a fake button that looks identical,
   in the old spot. It even ranks first. HealWright tries it on the private copy, sees it
   does nothing, rejects it, and picks the real one."
3. **Removed button:** "The button is really gone. A careless tool would click something
   else and report success. HealWright asks the AI model for a second opinion, finds no
   button that behaves the same, and keeps the test red: a genuine problem, reported."

Expected result (measured 2026-11-30 on this laptop, slow pace, range over tonight's runs;
heal time is engine work only, demo pauses excluded; it varies with the site's and Groq's
response times):

| Scenario | Without HealWright | With HealWright | Heal time |
| --- | --- | --- | --- |
| Renamed button | FAILED (TimeoutError) | PASSED, healed, fix prepared | 5.1 to 8.2 s |
| Look-alike button | FAILED (TimeoutError) | PASSED, look-alike rejected | 9.4 to 10.6 s |
| Removed button | FAILED (TimeoutError) | FAILED, genuine problem reported (as expected) | 0.8 to 2.1 s |

Wall clock per scenario at slow pace: about 8 s record run, about 50 s without, about
90 to 110 s with HealWright.

**Fallback, in this order (do not debug live):**

1. Site down or no internet: the Chaos Store demo (sections 3 and 4, offline replay).
2. Then the backup videos: `docs/presentation/healwright-live-heal.webm` (all three live
   heal scenarios, with and without HealWright, panel included) and
   `docs/presentation/healwright-demo.webm` (the Chaos Store demo).
3. If Groq is unavailable: in tonight's runs the rename and look-alike heals did not need the
   AI model (decided by HealWright's own ranking), so they still run; without the model the
   removed-button case ends as NEEDS REVIEW (test still red, never a false pass). Add
   `--narration template`.

Record the backup video again: `uv run --with imageio-ffmpeg python scripts/record_live_heal.py`
(runs `--mutation all --watch --pace slow` and joins the recordings, about 10 minutes).

---

## 9. Try it: start a live heal from the web app (about 2 to 3 minutes per change)

The web app's **Try it** page starts a live heal on this laptop and streams it into the
browser. Everything on the run page comes from the engine: the frames are Chrome's own
screencast of the test browser, the commentary lines are the engine's events (the same
ones the panel inside the tested page shows), and the report cards are the runner's
results. Needs internet (saucedemo.com, and Groq for the AI second opinion and headlines).

Start the engine (it serves the local web app too):

```bash
uv run healwright serve          # http://127.0.0.1:8000/try
```

- **Local:** open http://127.0.0.1:8000/try.
- **Hosted:** open https://healwright.vercel.app/try. The page connects to the engine on
  this laptop (http://127.0.0.1:8000). If the engine is not running, the page **starts it
  automatically** through the `healwright://` link (installed once per laptop with
  `uv run python scripts/install_launcher.py`; installed on Zaid's laptop 2026-11-30): a
  minimised "HealWright engine" window opens and the page connects within seconds. Two
  one-time Chrome prompts: "Open HealWright engine?" (tick Always allow, Open) and "access
  devices on your local network" (Allow). Without the link, the page shows the start
  command (it never shows made-up data).

On the page: type any **Sauce Demo** address (or use a shortcut: login page, product list,
a product, cart). The engine shows which ready-made test it will run for that page (login;
add a product to the cart; put the backpack in the cart and press Checkout), then pick a
change (**Rename the button**, **Introduce a look-alike**, **Remove the button**, or **All
three**) and a pace, and press **Run heal**. The test opens in its own Chrome window on the
laptop (HealWright's panel inside the page) and the web page follows it live: progress,
the engine's commentary, then the report cards with the real patch lines and a link to the
heal event. Other websites are refused. Verified 2026-12-01 for every page type with all
three changes (rename healed, look-alike healed to the real button, removed button red;
without HealWright always FAILED), and end to end from the hosted page (cart, rename:
PASSED, heal 3.0 s).

Only Sauce Demo (built for test-automation practice, public demo login) is accepted;
one run at a time; the page explains which kinds of websites work and why.

---

## Likely questions

- **What if the AI is down or rate-limited?** It fails closed: the test stays red with the original error (`needs_human`). Tier 1 handles most heals without it.
- **Does it slow down green runs?** Recording adds about 21% to suite time on our laptop (measured, median of 5 runs). Zero AI calls on green runs.
- **Can it turn a passing test red?** No: release-gate invariant 2 (the 69-test suite passes 20 times in record mode and under each recorder fault).
- **Is the patch trustworthy?** Release-gate invariant 3: every dev-set patch applies on a clean checkout and the test then passes with HealWright turned off.
