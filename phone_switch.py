"""Phone access on/off from the Mac's own page: starts or stops the launchd agent that
scripts/tunnel.sh installed (com.stanley.tunnel). Fixed commands only, nothing taken from a request.
"""
from __future__ import annotations

import os
import datetime as dt
import re
import subprocess
import sys
from pathlib import Path

# The label is fixed; STANLEY_TUNNEL_LABEL exists only so the tests can point at an agent that isn't there.
LABEL = os.environ.get("STANLEY_TUNNEL_LABEL", "com.stanley.tunnel")
PLIST = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def _domain() -> str:
    return f"gui/{os.getuid()}"


def status() -> dict:
    """installed: tunnel.sh install was run · on: the agent is loaded · connected: ssh is up · since."""
    out = {"installed": PLIST.exists(), "on": False, "connected": False, "since": ""}
    if sys.platform != "darwin":  # the tunnel is a macOS launchd agent; elsewhere it is never set up
        return {**out, "installed": False}
    r = subprocess.run(["launchctl", "print", f"{_domain()}/{LABEL}"], capture_output=True, text=True, timeout=10)
    if r.returncode != 0:
        return out
    out["on"] = True
    m = re.search(r"^\s*pid = (\d+)", r.stdout, re.M)
    if not m:
        return out
    pid = m.group(1)
    est = subprocess.run(["lsof", "-a", "-p", pid, "-iTCP", "-sTCP:ESTABLISHED", "-Fn"],
                         capture_output=True, text=True, timeout=10)
    out["connected"] = "\nn" in "\n" + est.stdout
    started = subprocess.run(["ps", "-o", "lstart=", "-p", pid], capture_output=True, text=True, timeout=10,
                             env={**os.environ, "LC_ALL": "C"})
    try:
        out["since"] = dt.datetime.strptime(" ".join(started.stdout.split()), "%a %b %d %H:%M:%S %Y").isoformat()
    except ValueError:
        pass
    return out


def set_on(on: bool) -> dict:
    cur = status()
    if on and not cur["on"]:
        if sys.platform != "darwin":
            raise RuntimeError("Phone access from this page needs a Mac for now (docs/phone-tunnel.md)")
        if not cur["installed"]:
            raise RuntimeError("Phone access is not set up yet: run scripts/tunnel.sh install your-server once")
        subprocess.run(["launchctl", "bootstrap", _domain(), str(PLIST)], capture_output=True, timeout=15)
    elif not on and cur["on"]:
        subprocess.run(["launchctl", "bootout", f"{_domain()}/{LABEL}"], capture_output=True, timeout=15)
    return status()
