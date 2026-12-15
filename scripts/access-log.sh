#!/usr/bin/env bash
# Who reached Stanley through the phone address: newest first.
#   scripts/access-log.sh [N]      last N entries (default 50)
#   scripts/access-log.sh -f       follow new entries as they come
set -euo pipefail
DIR="$(cd "$(dirname "$0")/.." && pwd)"
[ -f "$DIR/.env" ] && { set -a; . "$DIR/.env"; set +a; }
cd "$DIR"
exec python3 - "${1:-50}" <<'PY'
import json, sys, time
import access_log as A

def show(rows):
    for e in rows:
        who = "you     " if e["you"] else "stranger"
        flag = "  <-- " if e["result"] in ("wrong-password", "locked") else ""
        print(f'{e["time"][:19].replace("T", " ")}  {who} {e["ip"]:<15} {e["agent"]:<18} {e["req"]:<28} {e["result"]}{flag}')

arg = sys.argv[1]
if arg == "-f":
    seen = len(A.recent(100000)["rows"])
    while True:
        rows = A.recent(100000)["rows"]
        if len(rows) > seen:
            show(list(reversed(rows[: len(rows) - seen])))
            seen = len(rows)
        time.sleep(2)
a = A.recent(int(arg))
s = a["summary"]
print(f'today: {s["logins"]} sign-ins, {s["failed"]} wrong passwords, {s["strangers"]} unknown addresses ({s["addresses"]} in all)')
print(f'your devices: ' + (", ".join(f'{ip} ({d["agent"]})' for ip, d in a["devices"].items()) or "none yet"))
print()
show(a["rows"])
PY
