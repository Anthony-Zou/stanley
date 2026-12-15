#!/usr/bin/env bash
# Keep a reverse tunnel from this Mac to your own server, so your phone can open Stanley at
# https://stanley.<domain> (Stanley must run with STANLEY_PASSWORD set; the tunnel lands on the
# login-only port 7789). Uses only macOS ssh + launchd (restarts on drop, starts at login).
#   scripts/tunnel.sh key                  make .state/tunnel_key and print the public key
#   scripts/tunnel.sh install HOST [PORT]  install + start the launchd agent (default port 2222)
#   scripts/tunnel.sh status | logs | uninstall
set -euo pipefail
DIR="$(cd "$(dirname "$0")/.." && pwd)"
KEY="${STANLEY_TUNNEL_KEY:-$DIR/.state/tunnel_key}"; LABEL=com.stanley.tunnel
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"; LOG="$HOME/Library/Logs/stanley-tunnel.log"
case "${1:-}" in
  key)
    mkdir -p "$(dirname "$KEY")"
    [ -f "$KEY" ] || ssh-keygen -q -t ed25519 -N "" -C "stanley-tunnel" -f "$KEY"
    [ -f "$DIR/.state/password" ] || { openssl rand -base64 18 | tr -d '/+=\n' | cut -c1-16 > "$DIR/.state/password"; chmod 600 "$DIR/.state/password"; echo "phone login password saved in .state/password" >&2; }
    cat "$KEY.pub" ;;
  install)
    HOST="${2:?server address}"; PORT="${3:-2222}"
    [ -f "$KEY" ] || { echo "run: scripts/tunnel.sh key  (and put the key on the server) first"; exit 1; }
    mkdir -p "$(dirname "$PLIST")"
    cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array>
    <string>/usr/bin/ssh</string><string>-N</string><string>-T</string>
    <string>-i</string><string>$KEY</string><string>-p</string><string>$PORT</string>
    <string>-o</string><string>ExitOnForwardFailure=yes</string>
    <string>-o</string><string>ServerAliveInterval=30</string>
    <string>-o</string><string>ServerAliveCountMax=3</string>
    <string>-o</string><string>StrictHostKeyChecking=accept-new</string>
    <string>-o</string><string>IdentitiesOnly=yes</string>
    <string>-R</string><string>0.0.0.0:7788:127.0.0.1:7789</string>
    <string>tunnel@$HOST</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>10</integer>
  <key>StandardErrorPath</key><string>$LOG</string>
</dict></plist>
PL
    launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
    launchctl bootstrap "gui/$(id -u)" "$PLIST"
    echo "tunnel started → $HOST:$PORT (log: $LOG)" ;;
  status) launchctl print "gui/$(id -u)/$LABEL" 2>/dev/null | grep -E "state|pid|last exit" || echo "not installed" ;;
  logs) tail -n 30 "$LOG" ;;
  uninstall) launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true; rm -f "$PLIST"; echo removed ;;
  *) sed -n 2,7p "$0"; exit 1 ;;
esac
