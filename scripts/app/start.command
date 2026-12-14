#!/bin/bash
# Opened in Terminal by Stanley.app: start Stanley with Claude Code (or Codex) in your home folder.
[ -x /opt/homebrew/bin/brew ] && eval "$(/opt/homebrew/bin/brew shellenv)"
DIR="$(cd "$(dirname "$0")/../.." && pwd)"
AGENT=claude; command -v claude >/dev/null || { command -v codex >/dev/null && AGENT=codex; }
cd "$HOME" && exec "$DIR/up.sh" "${STANLEY_WORKDIR:-$HOME}" "$AGENT"
