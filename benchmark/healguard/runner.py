"""Per-execution reports and isolated clean fingerprints."""

import json
import tempfile
from pathlib import Path
from typing import Any


def configure(env: dict[str, str], work: Path, phase: str) -> Path:
    root = work / "healguard"
    root.mkdir(parents=True, exist_ok=True)
    report = Path(tempfile.mkdtemp(dir=root)) / "report.json"
    env.update(
        {
            "__args": "-p no:healwright -p benchmark.healguard.plugin",
            "HG_ROOT": str(root),
            "HG_PHASE": phase,
            "HG_REPORT": str(report),
        }
    )
    return report


def read_report(path: Path, code: int, row: dict[str, Any]) -> None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        row["events"] = data["events"]
        if data["errors"] or data["call"] != {0: "passed", 1: "failed"}.get(code, "invalid"):
            row["infrastructure_errors"] = data["errors"] or ["pytest status mismatch"]
            raise RuntimeError(str(row["infrastructure_errors"]))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise RuntimeError(f"unusable healguard report: {exc}") from exc


def score(result: dict[str, Any], aggregate: Any) -> None:
    rows = result["rows"]
    scored = [r for r in rows if r["outcome"] != "error"]
    metrics = aggregate(scored)
    metrics.pop("patches")
    metrics.pop("tier1_share_of_heals")
    metrics["latency_ms"] = {"all_heals": metrics["latency_ms"]["all_heals"]}
    result["aggregate"] = dict(
        metrics, errors=len(rows) - len(scored), scenarios_scored=len(scored)
    )


def summary(result: dict[str, Any]) -> str:
    a = result["aggregate"]
    return "\n".join(
        [
            f"# healguard 1.1.0 · {result['split']}",
            "",
            f"Scored {a['scenarios_scored']}/{len(result['rows'])}. Harness errors {a['errors']}.",
            f"Conventional recoveries {a['true_heals']}/{a['healable']}. False heals on traps {a['false_heals_on_traps']}.",
            "",
            "| Scenario | Outcome | Decisions |",
            "| --- | --- | --- |",
            *(
                f"| {r['id']} | {r['outcome']} | {', '.join(e['decision']['status'] for e in r.get('events', [])) or '-'} |"
                for r in result["rows"]
            ),
            "",
        ]
    )
