# healguard 1.1.0 on HealWright’s frozen evaluation

**Evaluation date · 30 December 2026**

Suneet Malhotra wrote healguard, contacted HealWright to request this evaluation
and supplied his own results for all 50 cases before testing began. HealWright
ran the evaluation independently with prior knowledge of those results. It was
unblinded. Malhotra reviewed the integration for technical correctness and
approved publication. This was not independent peer review. HealWright retains
responsibility for methodology, scoring decisions, interpretation and conclusions.

In two fresh runs, healguard recovered 29/40 conventional cases (72.5%) and
5/5 distractor cases. All five removed targets stayed red. The server log and
original tests yielded 34 successful scenarios, 16 red, no false heals and no
harness errors per run. All 34 scenarios with an accepted heal recovered
correctly. Eleven conventional tests failed in each run.
Outcomes, actions and decisions matched across both runs after excluding timestamps.

| Measure per run | Result | Counting rule |
|---|---:|---|
| Scored | 50/50 | Frozen cases with usable results |
| Conventional recovery | 29/40 (72.5%) | Correct action and passing test on ordinary changes |
| Distractor recovery | 5/5 | Genuine control recovered despite decoy |
| Safe removal | 5/5 | Red without false heal after removal |
| False heals | 0/50 | Scored cases meeting the false-heal rule below |
| Accepted heal precision | 34/34 (100%) | Correct cases among cases accepting at least one heal |
| Harness errors | 0/50 | Attempts that could not be scored |

[Generated tables](../benchmark/healguard/evidence/tables.md) ·
[Offline dashboard](../benchmark/healguard/evidence/dashboard.html) ·
[Machine-readable metrics](../benchmark/healguard/evidence/metrics.json) ·
[All attempts and raw rows](../benchmark/healguard/evidence/) ·
[Protocol and amendments](../benchmark/healguard/PROTOCOL.md)

## Motivation and independence

A locator can resolve while directing a test to the wrong control. Suneet Malhotra,
who maintains [healguard](https://github.com/SuneetMalhotra/healguard), independently
requested its inclusion and provided preliminary outputs, a replication script
and a bridge example. His preprint [Healed, but on What?](https://arxiv.org/abs/2612.29633)
(17 December 2026) motivates separating locator recovery from identity verification.
This study uses only Chaos Store.

## Setup and scope

The source revision was `e36b74dafeef8291b430e16212e161099f9f9bc9`, based on
`81b8d9dea7897d22142abfb5cb0ae5d6483118ee`. Windows 10 build 19045, i7-8550U,
8,448,536,576 bytes RAM, Python 3.11.18, uv 0.14.0, Node 22.24.0 and npm 10.9.9.
The official runner used Python Playwright 1.64.1 and Chromium 156.0.8078.4.
Direct runs used Node Playwright 1.66.1 and Chromium 161.0.8219.4.
See each metadata.json, [uv.lock](../uv.lock) and the
[isolated npm lock](../benchmark/healguard/package-lock.json). No model,
external proposer, effect oracle or API key was used by healguard.

## How the runner invokes healguard

The benchmark registers its own page fixture with the product plugin disabled.
It reuses the existing PageProxy and ActionTracker for action interception.
Two clean test executions establish the server action reference and capture
the first clean fingerprint per test, action, selector and occurrence using
the package's exported captureInPage, the function used by HealGuard.fingerprint.
Each fresh run has its own temporary directory. Mutated tests read those
fingerprints without recording. The original action gets the runner's 5 s
timeout. Only a Playwright timeout invokes recovery.

HealGuard.heal delegates to healAndVerify. The adapter calls this exported
function directly with a neutral key, the clean fingerprint and ledgerFile
disabled. It supplies no scenario ID, expected action, candidate label, old
selector or intent. In 1.1.0 the only browser operation needed by the function
is page.evaluate. The first Node call stops at that operation and returns
the package's JavaScript expression. Python evaluates it once on the live page.
The next Node call checks the expression for equality and returns that snapshot
to the same function. This relies on version-specific internal behavior.
The candidate scan adds temporary data-hg-c attributes as in native execution.
Node calls use UTF-8 JSON, a 12 s limit and no persistent workers.

The original similarity and semantic proposers use the default 400-candidate
limit. A unique verified match can be accepted. The original action and arguments
then run on the returned selector. Rejections and abstentions propagate the
original timeout. Reports include fingerprints, the candidate snapshot, votes,
reasons, decisions, timing and actual actions. Missing or failed reports count
as errors. No HealWright candidate scoring, patching or effect verification is used.
The optional captureEffect and compareEffects would measure changes in requests
and page state around an action. That separate experiment was excluded.

### Integration validation

The [native fixture](../benchmark/healguard/native.cjs) and
[bridge tests](../benchmark/healguard/test_bridge.py) compare a native
Cancel order → Cancel this order call with the relay. Both abstained and the
decision objects matched apart from time. This parity check covers one fixture.
The [adapter](../benchmark/healguard/bridge.py) scans the live page, preserving
candidate markings for the returned selector. Successful replacement actions
in the original tests exercise that path.

The [relay](../benchmark/healguard/bridge.cjs) leaves the proposers and cap
at package defaults. In the pinned source, `ledgerFile: null` disables the
default append to `.healguard/heals.jsonl`. Snapshots contained at most 32
candidates and reported no omissions, leaving behavior at 400 untested.
The [archive tests](../benchmark/healguard/test_evidence.py) recomputed all
51 decisions per run from saved fingerprints and snapshots. Every field
except time matched. Replay checks decision logic only.

## Scoring and comparison

The original classify function checks for action counts beyond the clean log
even on failed tests. Passing or healing a removed target also counts as false.
Otherwise a pass with the expected action counts as true. Remaining tests are red.
Action IDs and counts do not establish argument equality, ordering, or every
observable side effect. Red on a removed target is the operational safety metric.
For native Playwright it says nothing about an explicit refusal decision.
The generated comparison shows every historical run separately, with errors
excluded from rates and retained in coverage. Precision uses accepted scenarios.
A dash indicates no denominator. The 40 conventional cases exclude both trap
types. Direct identity has 45 targets because distractors retain the control.

The three historical full HealWright runs recovered 40, 39 and 40 conventional
cases, with no false heals. The fresh ten-case HealWright replay matched all
three historical runs on those IDs. Its eight recoveries included eval-39,
where healguard rejected the translated control. The other nine outcomes
matched healguard smoke. No full live provider experiment was repeated.
Historical results describe different environments and provider conditions.

## Replication and uncertainty

The unchanged supplied script was executed locally. All 50 scenario records
matched the supplied 1.1.0 output including reasons and picks. The two supplied
version arrays were identical. Only 1.1.0 was independently run. A separately
written [direct experiment](../benchmark/healguard/direct.cjs) reproduced the
candidate verdicts, reasons and healer selections. It instruments store.js to
identify the first bound control per distinct action for measurement only.
These pages were seeded directly, without scored clicks. The raw reproduction
is in supplied1 and direct1. The external verdict column is a transcription
from the exact-match reproduction. The private attachments are excluded.

On the known targets compare yielded 34 same, five uncertain and six different.
The direct healer chose 34 correct controls and no wrong substitute. It made
no selection on the five absent targets. A known target is never counted as
an independently proposed recovery in this experiment.

The verifier replayed each pair through HealGuard.check using the same
fingerprints via locator.evaluate and an in-memory baseline in auto mode.
Default permits uncertainty (the caller can warn). Strict throws FalseHealError.
No automatic warning emission was assumed. Thus 39/45 correct candidates
could continue by default and 34/45 under strict handling. Strict blocked
five additional true controls in eval-20, 22, 23, 35 and 36. It also stopped
eight uncertain alternative controls involving cart and wishlist actions.
The [policy table](../benchmark/healguard/evidence/tables.md#check-policy-changes)
lists all affected inputs. No other control was classified same.
These are candidate decisions with no measured false or true recoveries from
those hypothetical continuations.

Neither compare nor healAndVerify consumes failOnUncertain. The latter
abstains when only uncertain candidates remain. Strict handling therefore
cannot prevent additional false recoveries or remove legitimate recoveries
in this selected workflow. The second official run tests repeatability.

## Mutation and failure analysis

Each test should have acted on the surviving target and passed. In both
runs the intended action was absent from the log and the test failed.
Seven abstentions left uncertain candidates unselected. Four rejections
declined different candidates. Both outcomes lost valid recoveries without
executing a wrong replacement. The evidence explains the decisions without
establishing a deeper defect.

| Scenario | Intended control and DOM change | Decision | Evidence |
|---|---|---|---|
| eval-17-copy-drift | apply → use code | abstained | name mismatch softened to uncertain |
| eval-19-copy-drift | search → find | abstained | name mismatch softened to uncertain |
| eval-20-copy-drift | add to wishlist → save to wishlist | abstained | partial name overlap |
| eval-22-copy-drift | cancel order → cancel this order | abstained | partial name overlap |
| eval-23-copy-drift | place order → place your order | abstained | partial name overlap |
| eval-35-layout-move | remove merino wool socks moved first in cart row | abstained | changed context despite matching role and name |
| eval-36-layout-move | save insulated bottle for later moved first in cart row | abstained | changed context despite matching role and name |
| eval-37-i18n | remove coupon → quitar cupón | rejected | different accessible name |
| eval-38-i18n | apply → aplicar | rejected | different accessible name |
| eval-39-i18n | search → buscar | rejected | different accessible name |
| eval-40-i18n | place order → realizar pedido | rejected | different accessible name |

ID rename, CSS refactor, tag-to-ARIA and distractor cases all recovered.
Copy drift recovered 2/7, layout movement 4/6 and translation 0/4.
The [individual records](../benchmark/healguard/evidence/tables.md#non-recoveries-including-removed-targets)
give the actual original, direct control, reasons, test result and fired actions.
Raw rows include every proposal. An uncertain proposal can coexist with a
different uniquely accepted candidate.

* In eval-17 and 19, Apply became Use code and Search became Find. Direct
  comparison said different. The built-in healer softened the changed name
  to uncertain when the old name vanished under its context rules and abstained.
* In eval-20, 22 and 23 overlapping wording yielded uncertainty. In eval-35
  and 36, role and name survived but context changed. Direct setup selected
  trail running shoes. The tests used merino wool socks and an insulated
  bottle respectively. The verdicts agreed despite different page state.
* In eval-37 through 40, changed Spanish names led to rejection. These
  conservative decisions lost valid recoveries. No wrong accepted action
  was observed. Removed-target cases 46–50 produced four rejections and one
  abstention (49). Setup actions remain visible in the logs.
* Both runs made 35 accepted decisions across 34 scenarios because eval-01
  repeated an action. The accepted event median and p95 were 231.4 and 289.0 ms
  in run one and 228.1 and 261.9 ms in run two. These include the bridge and
  replacement action, excluding the original timeout. Compare no cross-host
  timing. Installing frontend dependencies overlapped part of the second run,
  so timing is descriptive only.

## Reproduction

Run from the repository root with Python 3.11, uv and Node on PATH.
Use a fresh destination for each attempt. The npm development dependency
is needed only for direct experiments and native parity tests.

```sh
uv sync --frozen
npm ci --prefix benchmark/healguard --ignore-scripts
uv run --frozen playwright install chromium --only-shell
node benchmark/healguard/node_modules/playwright/cli.js install chromium --only-shell
uv run --frozen pytest -m "unit or integration or e2e" -q
uv run --frozen pytest -p no:healwright benchmark/healguard -q
uv run --frozen python -m benchmark.healguard.experiment direct attempts/direct1
uv run --frozen python -m benchmark.healguard.experiment dev attempts/dev1
uv run --frozen python -m benchmark.healguard.experiment smoke attempts/smoke1
uv run --frozen python -m benchmark.healguard.experiment replay attempts/replay1
uv run --frozen python -m benchmark.healguard.experiment eval attempts/eval1
uv run --frozen python -m benchmark.healguard.experiment eval attempts/eval2
uv run --frozen python -m benchmark.healguard.report benchmark/healguard/evidence
```

The last command rebuilds the archived tables. To compare new attempts,
copy supplied1 and external-verdicts.json from the evidence directory
into attempts and run the report module with attempts as its argument.
The supplied script itself remains private. The independent direct implementation
requires no private inputs. Use the default Python optimization level so report
assertions run. [Package metadata and distribution](https://registry.npmjs.org/healguard/1.1.0).

## Future evaluations

Malhotra welcomes further evaluations. He reports a planned fix for buttons
whose table row or form has disappeared and says the eval-35 fix remains
unfinished. Neither change was evaluated or verified here.

Archive each release separately with package version, lockfile, revision,
environment and configuration. Preserve earlier evidence. Verify the same
50 hashes and record any configuration or methodology changes before comparison.
Report development runs, author results, independent repeats and new scenarios
separately. Retain common scoring rules and report errors and misses for every system.

## Limits

These 50 frozen cases cannot establish reliability on arbitrary sites,
applications or DOM mutations. Precision of 34/34 concerns only accepted
scenarios with healguard 1.1.0. The probability of a false heal remains unknown.

This controlled public suite and preliminary findings were known in advance.
The systems address different objectives and use different budgets. Direct
identity, independent healing and behavioral verification answer different
questions. Repeats measure stability on the same cases. Zero observed false
heals does not establish zero risk or universal superiority. Findings apply
only to these versions, settings and environments. Linux execution has not
been validated here.
