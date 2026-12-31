# Protocol v1 · 2026-12-30 · before independent runs

Base 81b8d9dea7897d22142abfb5cb0ae5d6483118ee. Preliminary findings known.
Preserve the manifest, all 16 dev and 50 eval cases and historical data.
No LLM, effect oracle, tuning, intent, old selector hint or custom proposers.

1. Direct replication follows the supplied script. Identify the first bound control per
   action solely for measurement on freshly seeded pages. Compare target and other
   controls. Apply both HealGuard.check policies to identical captured inputs.
   Report absent targets separately. Count decisions only, never recoveries.
   Also measure the independent built-in proposal without clicking.
2. Official system healguard uses original example tests, two clean passes,
   first clean fingerprint per step, unmodified 5 s action timeout and only on
   Playwright timeout calls healAndVerify using the fingerprint and live page.
   Similarity and semantic proposers, default limit 400, no ledger. Execute the
   original action on acceptance only. Strictness affects check, never this API.
   No synthetic strict arm. Repeat in a fresh process. Compare paired outcomes.
3. Use run.classify unchanged. Preserve actual server actions including extras on
   red tests. Report infrastructure errors separately with any observed extra
   actions. Score over non-error rows with coverage. True heal denominator is
   40 conventional cases, trap denominator 10. Report safe reds separately
   for five removed and five distractor traps. Precision counts accepted scenarios.
   Direct identity denominator is 45 present targets. Never pool repeats.
4. Gate on tests, independent direct replication, dev, smoke, then full and repeat.
   Use historical six-system rows and replay checks. Do not compare cross-host
   timing. Keep every attempt and document any subsequent change here.

## Amendments

None at freeze. The following entries track subsequent changes.

* 2026-12-30, before replication. The first dev-01 diagnostic produced no
  adapter report because pytest selected the ordinary page fixture. Registered
  the benchmark fixture last, retaining the missing-report error guard.
  The repeat recovered add_to_cart. No decision or scoring rule changed.
  Report formatting now excludes inapplicable tier and patch fields, records
  scored coverage and uses only the pytest status line to avoid local paths.
  Tested with the bundled Python Chromium for browser parity. The replication
  uses the separate Node Playwright browser.
* 2026-12-30, after both full runs. Added report generation, a local HTML
  viewer, documentation and evidence tests. The viewer is separate from the
  product interface. The report distinguishes direct and test-specific names
  because the cart items differed. Reviewed repeat decisions without timestamps
  and noted frontend installation overlapping the second run. No changes to
  candidate selection, acceptance, scoring, scenario membership or retries.
* 2026-12-31, publication review. Suneet Malhotra completed technical review
  and approved publication. Added disclosures, individual conventional misses,
  versioning guidance and a saved-decision replay test to the material archived
  at `8f63b50`. No change to the protocol, raw measurements or metrics.
  See the [report](../../docs/HEALGUARD_EVALUATION.md) for review scope.
