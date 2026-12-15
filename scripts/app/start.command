#!/bin/bash
# Opened in Terminal by Stanley.app: start Stanley.
[ -x /opt/homebrew/bin/brew ] && eval "$(/opt/homebrew/bin/brew shellenv)"
DIR="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$HOME" && exec "$DIR/up.sh"
