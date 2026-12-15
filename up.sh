#!/usr/bin/env bash
# Start Stanley: the server (in tmux session `stanley`, so it keeps running) + the avatar page.
#   ./up.sh
# Stanley listens, takes notes and talks; it does not drive any terminal agent.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"; SESSION=stanley
export STANLEY_VAULT_DIR="${STANLEY_VAULT_DIR:-$HOME/Documents/Stanley Vault}"
PY="$DIR/.venv/bin/python"; [ -x "$PY" ] || PY=python3
[ -x /opt/homebrew/bin/brew ] && eval "$(/opt/homebrew/bin/brew shellenv)"

if ! tmux has-session -t "$SESSION" 2>/dev/null; then
  # free ports held by a stale Stanley server / whisper-server from an earlier run
  for port in 7788 8178 8179; do
    pids=$(lsof -ti "tcp:$port" -sTCP:LISTEN 2>/dev/null || true)
    [ -n "$pids" ] && { echo "stopping stale process on :$port"; kill $pids; sleep 0.5; }
  done
  tmux new-session -d -s "$SESSION" -n server -c "$DIR" "STANLEY_VAULT_DIR='$STANLEY_VAULT_DIR' $PY '$DIR/server.py'"
fi
( for i in $(seq 1 40); do curl -s -o /dev/null localhost:7788/healthz && break; sleep 0.5; done
  open http://localhost:7788 ) &
exec tmux attach -t "$SESSION:server"
