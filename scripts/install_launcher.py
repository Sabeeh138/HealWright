"""Register the ``healwright://`` link so the web app can start the engine on this laptop.

    uv run python scripts/install_launcher.py            # install (current Windows user only)
    uv run python scripts/install_launcher.py --remove   # uninstall

Windows only. Writes HKEY_CURRENT_USER\\Software\\Classes\\healwright (no admin rights).
Opening any ``healwright://...`` link (the Try it page does this when the engine is not
reachable) runs ONE fixed command: start ``uv run healwright serve`` in this repository, in
a minimised window. The rest of the link is ignored (never passed to the command), so a
web page cannot make it run anything else. If the engine is already running, the new one
fails to bind port 8000 and exits; nothing else happens. Chrome asks the first time
("Open HealWright engine?"); tick "Always allow" for healwright.vercel.app.
"""

from __future__ import annotations

import argparse
import contextlib
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEY = r"Software\Classes\healwright"


def command() -> str:
    uv = shutil.which("uv")
    if uv is None:
        sys.exit("uv not found on PATH")
    cmd = Path(r"C:\Windows\System32\cmd.exe")
    # the link (%1) is deliberately NOT part of the command
    return (
        f'"{cmd}" /c cd /d "{ROOT}" && start "HealWright engine" /min "{uv}" run healwright serve'
    )


def install() -> None:
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY) as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "URL:HealWright engine")
        winreg.SetValueEx(k, "URL Protocol", 0, winreg.REG_SZ, "")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY + r"\shell\open\command") as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, command())
    print(f"installed: healwright:// -> {command()}")


def remove() -> None:
    import winreg

    for sub in (r"\shell\open\command", r"\shell\open", r"\shell", ""):
        with contextlib.suppress(FileNotFoundError):
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, KEY + sub)
    print("removed healwright://")


def main() -> int:
    if sys.platform != "win32":
        sys.exit("Windows only: start the engine with `uv run healwright serve` instead")
    ap = argparse.ArgumentParser(description="healwright:// link that starts the local engine")
    ap.add_argument("--remove", action="store_true")
    args = ap.parse_args()
    remove() if args.remove else install()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
