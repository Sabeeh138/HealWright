"""One JSON request per bounded Node process. No files or browser ownership."""

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

SCRIPT = Path(__file__).with_suffix(".cjs")


def request(op: str, **payload: Any) -> dict[str, Any]:
    proc = subprocess.run(
        ["node", str(SCRIPT)],
        input=json.dumps({"op": op, **payload}, allow_nan=False),
        capture_output=True,
        encoding="utf-8",
        timeout=12,
        env={
            k: v
            for k, v in os.environ.items()
            if k.upper() in {"PATH", "SYSTEMROOT", "TEMP", "TMP"}
        },
    )
    if proc.returncode:
        raise RuntimeError(proc.stderr[:1000] or f"node exit {proc.returncode}")
    reply = json.loads(proc.stdout)
    if not isinstance(reply, dict) or reply.get("version") != "1.1.0":
        raise ValueError("invalid bridge envelope")
    result = reply.get("result")
    if not isinstance(result, dict):
        raise ValueError("missing result")
    if op in ("source", "capture") and not (
        isinstance(result.get("source"), str) and result["source"]
    ):
        raise ValueError("missing capture expression")
    if op == "compare" and result.get("verdict") not in ("same", "uncertain", "different"):
        raise ValueError("invalid verdict")
    return result


def decide(page: Any, original: dict[str, Any]) -> dict[str, Any]:
    source = request("source", original=original)["source"]
    data = page.evaluate(source)
    result = request("decide", original=original, snapshot={"source": source, "data": data})
    d = result["decision"]
    if (
        d["status"] not in ("accepted", "abstained", "rejected")
        or not isinstance(d["candidates"], list)
        or not isinstance(d["explanation"], str)
        or d.get("proposerErrors")
    ):
        raise ValueError(f"invalid or failed decision: {d}")
    if d["status"] == "accepted" and not re.fullmatch(r'\[data-hg-c="\d+"\]', d["selector"]):
        raise ValueError("invalid accepted selector")
    return {"decision": d, "snapshot": data, "original": original}
