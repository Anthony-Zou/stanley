#!/bin/bash
# One-line installer for Stanley on a new Mac:
#   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Anthony-Zou/stanley/main/get.sh)"
# Installs Homebrew (and with it Apple's command line tools) if missing, downloads Stanley to
# ~/Stanley, then runs install.sh. Safe to run again: it updates instead of reinstalling.
set -euo pipefail
REPO="${STANLEY_REPO:-https://github.com/Anthony-Zou/stanley.git}"
DEST="${STANLEY_HOME:-$HOME/Stanley}"
say() { printf '\n\033[1;34m==>\033[0m \033[1m%s\033[0m\n' "$*"; }

[ "$(uname -s)" = Darwin ] || { echo "Stanley runs on macOS only."; exit 1; }
[ "$(uname -m)" = arm64 ] || { echo "Stanley needs a Mac with Apple Silicon (M1 or newer)."; exit 1; }

if ! command -v brew >/dev/null; then
  if [ -x /opt/homebrew/bin/brew ]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
  else
    say "Installing Homebrew (it will ask for your Mac password once)"
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
    eval "$(/opt/homebrew/bin/brew shellenv)"
    grep -q 'brew shellenv' "$HOME/.zprofile" 2>/dev/null ||
      echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> "$HOME/.zprofile"
  fi
fi
command -v git >/dev/null && git --version >/dev/null 2>&1 || brew install git

if [ -d "$DEST/.git" ]; then
  say "Updating Stanley in $DEST"
  git -C "$DEST" pull --ff-only
else
  say "Downloading Stanley to $DEST"
  git clone --depth 1 "$REPO" "$DEST"
fi

exec "$DEST/install.sh" "$@"
