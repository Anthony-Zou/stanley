#!/usr/bin/env bash
# Start Stanley: agent in tmux + server + avatar page.
#   ./up.sh [workdir] [claude|codex]
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
WORK="${1:-$PWD}"; AGENT="${2:-claude}"; SESSION=stanley
MODEL="${STANLEY_MODEL:-haiku}"   # cheapest Claude model by default; STANLEY_MODEL=sonnet ./up.sh for more power
export STANLEY_VAULT_DIR="${STANLEY_VAULT_DIR:-$HOME/Documents/Stanley Vault}"
PY="$DIR/.venv/bin/python"; [ -x "$PY" ] || PY=python3
[ -x /opt/homebrew/bin/brew ] && eval "$(/opt/homebrew/bin/brew shellenv)"
export STANLEY_AGENT_KIND="$AGENT" STANLEY_TMUX_TARGET="$SESSION:agent"

if [ "$AGENT" = claude ]; then
  AGENT_CMD="claude --model $MODEL --settings '$DIR/agent/claude-settings.json' --mcp-config '$DIR/agent/mcp.json' --append-system-prompt \"\$(sed \"s|{{VAULT}}|$STANLEY_VAULT_DIR|g\" '$DIR/agent/stanley-prompt.md')\""
else
  AGENT_CMD="$AGENT"
fi

if ! tmux has-session -t "$SESSION" 2>/dev/null; then
  # free ports held by a stale Stanley server / whisper-server from an earlier run
  for port in 7788 8178 8179; do
    pids=$(lsof -ti "tcp:$port" -sTCP:LISTEN 2>/dev/null || true)
    [ -n "$pids" ] && { echo "stopping stale process on :$port"; kill $pids; sleep 0.5; }
  done
  tmux new-session -d -s "$SESSION" -n agent -c "$WORK" "$AGENT_CMD"
  tmux new-window -d -t "$SESSION" -n server -c "$DIR" \
    "STANLEY_VAULT_DIR='$STANLEY_VAULT_DIR' STANLEY_AGENT_KIND=$AGENT STANLEY_TMUX_TARGET=$SESSION:agent $PY '$DIR/server.py'"
fi
( for i in $(seq 1 40); do curl -s -o /dev/null localhost:7788/api/state && break; sleep 0.5; done
  open http://localhost:7788 ) &
exec tmux attach -t "$SESSION:agent"
