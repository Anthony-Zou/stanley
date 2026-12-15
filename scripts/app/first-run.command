#!/bin/bash
# Opened in Terminal by Stanley.app the first time: install everything, then start.
DIR="$(cd "$(dirname "$0")/../.." && pwd)"
clear
cat <<'MSG'
  Welcome to Stanley.

  This one-time setup installs what Stanley needs (Homebrew, speech models, voices, 3D
  characters and the Claude CLI if you don't have it). It takes 5-15 minutes, mostly downloads.
  Homebrew may ask for your Mac password: type it and press Return (nothing shows while you type).

MSG
if ! command -v brew >/dev/null && [ ! -x /opt/homebrew/bin/brew ]; then
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)" || exit 1
  grep -q 'brew shellenv' "$HOME/.zprofile" 2>/dev/null ||
    echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> "$HOME/.zprofile"
fi
[ -x /opt/homebrew/bin/brew ] && eval "$(/opt/homebrew/bin/brew shellenv)"
if "$DIR/install.sh"; then
  touch "$DIR/.installed"
  VAULT="${STANLEY_VAULT_DIR:-$HOME/Documents/Stanley Vault}"
  # register the notes folder as an Obsidian vault and show the welcome note
  [ -d /Applications/Obsidian.app ] && open "obsidian://open?path=$(python3 -c 'import sys,urllib.parse;print(urllib.parse.quote(sys.argv[1]))' "$VAULT/Welcome to Stanley.md")" 2>/dev/null || true
  echo; read -r -p "Press Return to start Stanley… " _
  exec "$DIR/scripts/app/start.command"
else
  echo; echo "Setup stopped with an error (above). Fix it and open Stanley again; it continues where it left off."
  read -r -p "Press Return to close… " _
fi
