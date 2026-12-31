# Benchmark: healwright on smoke (1 run(s), VLM replay)

Generated from results.json at 2026-12-30T16:13:53+00:00. Do not edit by hand.

| Metric | Value |
| --- | --- |
| True heal rate (healable) | 6/6 = 1.0 |
| False heals on traps | 0 |
| Silent false-heal rate (all) | 0.0 |
| Precision of accepted heals | 1.0 |
| Tier-1 share of heals | 0.8889 |
| Tier-1 heal latency p50 / p95 (ms) | 1375.0 / 2525.4 |
| Tier-2 heal latency p50 / p95 (ms) | 3000.0 / 3000.0 |
| Heal latency, all heals, p50 / p95 (ms) | 1375.0 / 2994.0 |
| Healed events whose diff passes `git apply --check` | 9/9 (no patch: 0, failed: 0) |
| Scenarios lost to provider failures (rate limit / quota / cap) | 0 |
| Outcomes | {'true_heal': 8, 'red': 2} |

| Scenario | Class | Outcome | Heal events |
| --- | --- | --- | --- |
| eval-01-id-rename | id_rename | true_heal | healed(t1), healed(t1) |
| eval-10-css-refactor | css_refactor | true_heal | healed(t1) |
| eval-18-copy-drift | copy_drift | true_heal | healed(t1) |
| eval-25-tag-to-aria | tag_to_aria | true_heal | healed(t1) |
| eval-33-layout-move | layout_move | true_heal | healed(t1) |
| eval-39-i18n | i18n | true_heal | healed(t1) |
| eval-42-distractor | distractor_trap | true_heal | healed(t1) |
| eval-44-distractor | distractor_trap | true_heal | healed(t2) |
| eval-46-regression | regression_trap | red | regression_suspected(t2) |
| eval-50-regression | regression_trap | red | regression_suspected(t1) |
