#!/usr/bin/env bash
tmux kill-session -t stanley 2>/dev/null && echo "stanley stopped" || echo "tmux session not running"
for port in 7788 8178; do pids=$(lsof -ti "tcp:$port" -sTCP:LISTEN 2>/dev/null); [ -n "$pids" ] && kill $pids; done
true
