"""Create a fresh, append-only attempt directory per invocation."""

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]
from playwright.sync_api import sync_playwright

from benchmark.run import ROOT
from chaos_store.serve import serve_in_thread

HERE = Path(__file__).resolve().parent
EVAL = ROOT / "chaos_store/scenarios/eval"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_freeze() -> str:
    manifest = HERE.parent / "eval_freeze.json"
    files = {p.name: sha(p) for p in EVAL.glob("*.yaml")}
    if len(files) != 50 or files != json.loads(manifest.read_bytes())["files"]:
        raise ValueError("frozen eval mismatch")
    return sha(manifest)


def output(*cmd: str) -> str:
    return subprocess.check_output(cmd, encoding="utf-8", timeout=45).strip()


def hardware() -> Any:
    if platform.system().lower() == "windows":
        return json.loads(
            output(
                "powershell.exe",
                "-NoProfile",
                "-Command",
                "[PSCustomObject]@{cpu=(Get-CimInstance Win32_Processor).Name;bytes=(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory}|ConvertTo-Json",
            )
        )
    return {
        "cpu": platform.processor() or platform.machine(),
        "bytes": os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"),  # type: ignore[attr-defined]
    }


def direct(folder: Path) -> None:
    cases = []
    for path in sorted(EVAL.glob("*.yaml")):
        text = path.read_text(encoding="utf-8")
        obj = yaml.safe_load(text)
        cases.append({"id": obj["id"], "action": obj["expected"]["action_id"], "yaml": text})
    with (
        serve_in_thread(control=True) as url,
        (folder / "direct.jsonl").open("x", encoding="utf-8") as file,
    ):
        subprocess.run(
            ["node", str(HERE / "direct.cjs"), url],
            input=json.dumps(cases),
            encoding="utf-8",
            stdout=file,
            timeout=600,
            check=True,
        )
    rows = [json.loads(line) for line in (folder / "direct.jsonl").read_bytes().splitlines()]
    if [r["id"] for r in rows] != [c["id"] for c in cases]:
        raise ValueError("incomplete replication")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["direct", "dev", "smoke", "eval", "replay"])
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    folder = args.folder.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    info: dict[str, Any] = {
        "start": datetime.now(UTC).isoformat(),
        "mode": args.mode,
        "git": output("git", "rev-parse", "HEAD"),
        "diff": output("git", "diff", "--stat", "HEAD"),
        "python": sys.version,
        "node": output("node", "-v"),
        "platform": platform.platform(),
        "hardware": hardware(),
        "threads": os.cpu_count(),
        "manifest": check_freeze(),
        "npm_lock": sha(HERE / "package-lock.json"),
        "uv_lock": sha(ROOT / "uv.lock"),
        "playwright": version("playwright"),
        "effects": False,
        "llm": False,
        "healguard": "1.1.0",
        "proposers": ["similarity", "semantic"],
        "uncertain": "abstain",
        "retries": 0,
    }
    if args.mode == "direct":
        info["check"] = ["default", "strict"]
        info["playwright"] = output(
            "node", str(HERE / "node_modules/playwright/cli.js"), "--version"
        )
        info["browser"] = output(
            "node",
            "-e",
            "require('./benchmark/healguard/node_modules/playwright').chromium.launch().then(async b=>{console.log(b.version());await b.close()})",
        )
    else:
        with sync_playwright() as p:
            b = p.chromium.launch()
            info["browser"] = b.version
            b.close()
    info["status"] = "started"

    def save() -> None:
        (folder / "metadata.json").write_text(json.dumps(info, indent=2), encoding="utf-8")

    if args.mode == "replay":
        info.update(healguard=None, proposers=None, uncertain=None, llm="replay")
    save()
    try:
        if args.mode == "direct":
            direct(folder)
        else:
            cmd = [
                sys.executable,
                "-m",
                "benchmark.run",
                "--out",
                str(folder),
                "--vlm-mode",
                "replay",
                "--system",
            ]
            cmd += ["healwright", "--smoke"] if args.mode == "replay" else ["healguard"]
            if args.mode == "smoke":
                cmd += ["--smoke"]
            elif args.mode != "replay":
                cmd += ["--split", args.mode]
            with (folder / "run.log").open("x", encoding="utf-8") as log:
                subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=14400)
            rows = json.loads(next(folder.glob("*/*/results.json")).read_bytes())["rows"]
            if len(rows) != {"dev": 16, "smoke": 10, "replay": 10, "eval": 50}[args.mode] or any(
                r["outcome"] == "error" for r in rows
            ):
                raise RuntimeError("incomplete run or harness errors")
        info["status"] = "complete"
    except Exception as exc:
        info.update(status="error", error=str(exc))
        raise
    finally:
        info.update(end=datetime.now(UTC).isoformat(), seconds=time.monotonic() - start)
        save()


if __name__ == "__main__":
    main()
