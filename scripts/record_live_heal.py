"""Record the live-heal backup video: rename, distractor, regression on saucedemo.com.

    uv run --with imageio-ffmpeg python scripts/record_live_heal.py

Runs exactly the demo command, ``healwright live --mutation all --watch --pace slow``,
with Playwright recording the test page (site, overlays and commentary panel are all in
the page, so nothing else on the screen is captured), then joins the three recordings
into ``docs/presentation/healwright-live-heal.webm`` (git-ignored, like the other video).
Close desktop Chrome and other heavy apps first (8 GB RAM).
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MUTATIONS = ("rename", "distractor", "regression")


def ffmpeg_exe(explicit: str | None) -> str:
    if explicit:
        return explicit
    try:
        import imageio_ffmpeg

        return str(imageio_ffmpeg.get_ffmpeg_exe())
    except ImportError:
        found = shutil.which("ffmpeg")
        if not found:
            sys.exit("ffmpeg not found: run with `uv run --with imageio-ffmpeg` or pass --ffmpeg")
        return found


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--url", default="https://www.saucedemo.com")
    ap.add_argument("--flow", type=Path, default=ROOT / "flows" / "saucedemo_cart.py")
    ap.add_argument("--work", type=Path, default=ROOT / ".healwright" / "live" / "video")
    ap.add_argument(
        "--out", type=Path, default=ROOT / "docs/presentation/healwright-live-heal.webm"
    )
    ap.add_argument("--ffmpeg", default=None)
    args = ap.parse_args()
    ff = ffmpeg_exe(args.ffmpeg)

    from healwright.live.runner import run_live

    shutil.rmtree(args.work, ignore_errors=True)
    args.work.mkdir(parents=True)
    code = run_live(args.url, args.flow, "all", watch=True, pace="slow", video_dir=args.work)
    # per scenario: the run without HealWright (real failure), then the run with it
    parts = [
        next((args.work / m / side).rglob("video.webm"))
        for m in MUTATIONS
        for side in ("without", "with")
    ]
    listing = args.work / "parts.txt"
    listing.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
         "-c", "copy", str(args.out)],
        check=True,
    )  # fmt: skip
    print(f"\nall expectations met: {code == 0}")
    print(f"video: {args.out}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
