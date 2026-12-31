"""Build tables from complete raw runs. No model calls."""

import json
import sys
from collections import Counter
from html import escape
from pathlib import Path
from typing import Any

from benchmark.healguard.experiment import check_freeze
from benchmark.run import RESULTS, ROOT, aggregate, classify
from chaos_store.scenario import iter_scenarios

Row = dict[str, Any]
SCENARIOS = {s.id: s for s in iter_scenarios() if s.split == "eval"}


def read(path: Path) -> Any:
    return json.loads(path.read_bytes())


def table(headers: str, rows: list[list[Any]]) -> str:
    return (
        "\n".join(
            [
                "|" + headers + "|",
                "|" + "---|" * (headers.count("|") + 1),
                *(
                    "|" + "|".join(str(v).replace("|", "\\|").replace("\n", " ") for v in row) + "|"
                    for row in rows
                ),
            ]
        )
        + "\n"
    )


def ratio(n: int, total: int) -> str:
    return f"{n}/{total} ({100 * n / total:.1f}%)" if total else "—"


def stats(rows: list[Row]) -> Row:
    assert len(rows) == len(SCENARIOS) == 50
    assert {r["id"] for r in rows} == SCENARIOS.keys()
    valid = [r for r in rows if r["outcome"] != "error"]
    a = aggregate(valid)
    accepted = [r for r in valid if any(e["status"] == "healed" for e in r["events"])]
    removed = [r for r in valid if r["class"] == "regression_trap"]
    return dict(
        scored=len(valid),
        errors=len(rows) - len(valid),
        success=sum(r["outcome"] == "true_heal" for r in valid),
        recovered=a["true_heals"],
        conventional=a["healable"],
        trap_false=a["false_heals_on_traps"],
        traps=len(valid) - a["healable"],
        false=a["outcomes"].get("false_heal", 0),
        accepted=len(accepted),
        correct=sum(r["outcome"] == "true_heal" for r in accepted),
        refused=sum(r["outcome"] == "red" for r in removed),
        removed=len(removed),
        latency=a["latency_ms"]["all_heals"],
    )


def line(name: str, a: Row) -> list[Any]:
    return [
        name,
        a["scored"],
        a["errors"],
        a["success"],
        ratio(a["recovered"], a["conventional"]),
        ratio(a["trap_false"], a["traps"]),
        ratio(a["false"], a["scored"]),
        ratio(a["correct"], a["accepted"]),
        ratio(a["refused"], a["removed"]),
    ]


def generate(base: Path) -> None:
    check_freeze()
    result = {}
    for system in sorted((RESULTS / "eval-combined").glob("*/combined.json")):
        for run in read(system)["per_run"]:
            path = ROOT / run["folder"]
            a = stats(read(path / "results.json")["rows"])
            assert a["recovered"] == run["aggregate"]["true_heals"]
            result[path.name] = a
    runs = []
    for name in ("eval1", "eval2"):
        raw = read(next((base / name).glob("*/*/results.json")))
        assert raw["system"] == "healguard"
        rows = raw["rows"]
        result[name] = stats(rows)
        for r in rows:
            if r["outcome"] == "error":
                continue
            assert (
                classify(
                    SCENARIOS[r["id"]],
                    r["test_passed"],
                    r["fired"],
                    r["clean"],
                    any(e["status"] == "healed" for e in r["events"]),
                )
                == r["outcome"]
            )
        runs.append({r["id"]: r for r in rows})
    direct = {
        r["id"]: r
        for r in map(json.loads, (base / "direct1/direct.jsonl").read_bytes().splitlines())
    }
    supplied = {r["scenario"]: r for r in read(base / "supplied1/output.json")["scenarios"]}
    external = read(base / "external-verdicts.json")
    assert direct.keys() == supplied.keys() == external.keys() == SCENARIOS.keys()
    paired: Counter[tuple[str, str]] = Counter()
    changes = []
    classes: dict[str, Counter[str]] = {}
    details = []
    reproduction = []
    decisions = []
    for key, r in runs[0].items():
        second = runs[1][key]
        paired[(r["outcome"], second["outcome"])] += 1
        d = direct[key]
        target = d["controls"].get(d["wanted"])
        verdict = target["comparison"]["verdict"] if target else "absent"
        reasons = " / ".join(target["comparison"]["reasons"]) if target else "No target binding"
        s = supplied[key]
        assert s["own_healer"]["status"] == d["decision"]["status"]
        assert s["own_healer"].get("picked") == d["picked"]
        for action, ctrl in d["controls"].items():
            match = s["true_target"] if action == d["wanted"] else s["other_controls"][action]
            assert all(ctrl["comparison"][k] == match[k] for k in ["verdict", "reasons"])
            assert all(ctrl["fp"][k] == match[k] for k in ["role", "name"])
            if ctrl["policies"]["default"] != ctrl["policies"]["strict"]:
                changes.append(
                    [
                        key,
                        action,
                        "target" if action == d["wanted"] else "other",
                        ctrl["fp"]["name"],
                    ]
                )
        reproduction.append(
            [
                key,
                r["class"],
                external[key],
                verdict,
                external[key] == verdict,
                reasons,
                d["decision"]["status"],
            ]
        )
        events = r.get("events", [])
        statuses = [e["decision"]["status"] for e in events]
        c = classes.setdefault(r["class"], Counter())
        c.update(["n", r["outcome"]])
        c["reject"] += verdict == "different"
        c["uncertain"] += verdict == "uncertain"
        c["abstain"] += "abstained" in statuses
        c["blocked"] += "rejected" in statuses
        c["safe_removed"] += r["class"] == "regression_trap" and r["outcome"] == "red"
        c["uncertain_candidate"] += any(
            p["verdict"] == "uncertain" for e in events for p in e["decision"]["candidates"]
        )
        decisions.append(
            [
                key,
                ", ".join(statuses) or "none",
                r["outcome"],
                second["outcome"],
                r.get("test_passed"),
                ", ".join(r.get("clean", [])) or "—",
                ", ".join(r.get("fired", [])) or "—",
            ]
        )
        if r["outcome"] != "true_heal":
            details.append(
                [
                    key,
                    ", ".join(e["original"]["name"] for e in events),
                    d["original"]["name"],
                    target["fp"]["name"] if target else "absent",
                    verdict,
                    reasons,
                    " / ".join(e["reason"] for e in events) or r.get("error", "no decision"),
                    r.get("test_passed"),
                    ", ".join(r.get("fired", [])) or "—",
                ]
            )
    sections = [
        (
            "Overall",
            "Run|Scored|Errors|True outcomes|Conventional|Trap false|All false|Precision|Removed red",
            [line(n, a) for n, a in result.items()],
        ),
        (
            "Mutation classes",
            "Class|N|True|False|Red|Error|Removed red|Direct different|Direct uncertain|Uncertain proposal|Abstained|Rejected",
            [
                [
                    k,
                    *[
                        v[m]
                        for m in [
                            "n",
                            "true_heal",
                            "false_heal",
                            "red",
                            "error",
                            "safe_removed",
                            "reject",
                            "uncertain",
                            "uncertain_candidate",
                            "abstain",
                            "blocked",
                        ]
                    ],
                ]
                for k, v in classes.items()
            ],
        ),
        ("Paired outcomes", "Run 1|Run 2|N", [[a, b, n] for (a, b), n in paired.items()]),
        (
            "Direct replication",
            "Scenario|Class|External|Independent|Agree|Reason|Direct healer",
            reproduction,
        ),
        ("Check policy changes", "Scenario|Action|Binding|Name", changes),
        ("Official observations", "Scenario|Decisions|First|Repeat|Passed|Clean|Fired", decisions),
        (
            "Non-recoveries including removed targets",
            "Scenario|Official original|Direct original|Direct target|Direct verdict|Direct reason|Official explanation|Passed|Fired",
            details,
        ),
    ]
    dashboard = [
        """<!doctype html><meta charset="utf-8"><title>HealWright · healguard 1.1.0</title>
<style>body{font:16px system-ui;color:#183439;margin:4vw}h1,h2{font-family:Georgia,serif}
table{border-collapse:collapse;width:100%}td,th{padding:.65em;border-bottom:1px solid #cedbd9;text-align:left}
th{position:sticky;top:0;background:#164e50;color:white}tr:nth-child(even){background:#f0f7f5}
input{padding:.6em;font:inherit}section{overflow:auto;max-height:65vh}td{min-width:5em}</style>
<h1>HealWright &times; healguard 1.1.0</h1>
<p>Suneet Malhotra wrote healguard, contacted HealWright to request this evaluation
and supplied his own results for all 50 cases before testing began. HealWright
ran the evaluation independently with prior knowledge of those results. It was
unblinded. Malhotra reviewed the integration for technical correctness and
approved publication. This was not independent peer review. HealWright retains
responsibility for methodology, scoring decisions, interpretation and conclusions.</p>
<p>Eleven conventional targets went unrecovered in each run. eval1 and eval2 are repeated healguard runs. Other systems are historical.
Removed red counts red tests on removed targets. Direct comparisons do not execute actions.</p>
<label>Filter scenario rows <input type="search" id="query" placeholder="eval-35"></label>
<script>document.getElementById('query').oninput=function(){
for(const row of document.querySelectorAll('tbody tr')){
const id=row.cells[0].textContent;
row.hidden=id.startsWith('eval-')&&!row.textContent.toLowerCase().includes(this.value.toLowerCase())
}}</script>"""
    ]
    for title, headers, values in sections:
        dashboard.append(f"<h2>{escape(title)}</h2><section><table><thead><tr>")
        dashboard.extend(f"<th>{escape(h)}</th>" for h in headers.split("|"))
        dashboard.append("</tr></thead><tbody>")
        for cells in values:
            dashboard.append(
                "<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in cells) + "</tr>"
            )
        dashboard.append("</tbody></table></section>")
    (base / "dashboard.html").write_text("\n".join(dashboard), encoding="utf-8")
    (base / "metrics.json").write_text(
        json.dumps(dict(overall=result, classes=classes), indent=2) + "\n", encoding="utf-8"
    )
    (base / "tables.md").write_text(
        "# Generated evidence · healguard 1.1.0\n\n"
        """Suneet Malhotra wrote healguard, contacted HealWright to request this evaluation
and supplied his own results for all 50 cases before testing began. HealWright
ran the evaluation independently with prior knowledge of those results. It was
unblinded. Malhotra reviewed the integration for technical correctness and
approved publication. This was not independent peer review. HealWright retains
responsibility for methodology, scoring decisions, interpretation and conclusions.

Both runs missed 11 of 40 conventional targets. See the
[report](../../../docs/HEALGUARD_EVALUATION.md) and
[failure analysis](../../../docs/HEALGUARD_EVALUATION.md#mutation-and-failure-analysis).

"""
        + "\n".join(
            "## " + title + "\n\n" + table(headers, values) for title, headers, values in sections
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
