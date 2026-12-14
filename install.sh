#!/usr/bin/env bash
# Stanley installer for macOS (Apple Silicon). Safe to run again: it skips what is already there.
#   ./install.sh            core: whisper.cpp, tmux, ffmpeg, Ollama phonon voice, qmd, speech models, 3D characters
#   ./install.sh --all      also Kokoro Chinese voices (~380 MB, otherwise macOS `say` speaks Chinese)
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
ALL=0; [ "${1:-}" = "--all" ] && ALL=1
say() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }

[ "$(uname)" = Darwin ] || { echo "Stanley currently supports macOS only."; exit 1; }
command -v brew >/dev/null || { echo "Install Homebrew first: https://brew.sh"; exit 1; }

say "Homebrew packages"
for pkg in whisper-cpp ffmpeg sox tmux poppler ollama node; do
  brew list --formula "$pkg" >/dev/null 2>&1 || brew install "$pkg"
done

say "qmd (local search over your notes)"
command -v qmd >/dev/null || npm install -g @tobilu/qmd

say "Speech-to-text models (whisper large-v3-turbo, ~1.6 GB, + Silero VAD)"
M="$DIR/.models/whisper"; mkdir -p "$M"
[ -f "$M/ggml-large-v3-turbo.bin" ] || curl -fL -o "$M/ggml-large-v3-turbo.bin" \
  https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin
[ -f "$M/ggml-silero-v6.2.0.bin" ] || curl -fL -o "$M/ggml-silero-v6.2.0.bin" \
  https://huggingface.co/ggml-org/whisper-vad/resolve/main/ggml-silero-v6.2.0.bin

say "Ollama phonon voice (English TTS, Apple Silicon)"
pgrep -x ollama >/dev/null || (ollama serve >/dev/null 2>&1 &) ; sleep 2
ollama list 2>/dev/null | grep -q '^phonon' || ollama pull phonon

say "Sample 3D characters (CC0 / VRM Public License, ~110 MB)"
ls "$DIR"/avatar/models/*.vrm >/dev/null 2>&1 || "$DIR/scripts/get-models.sh"

if [ "$ALL" = 1 ]; then
  say "Kokoro Chinese voices"; "$DIR/scripts/get-kokoro.sh"
fi

VAULT="${STANLEY_VAULT_DIR:-$HOME/Documents/Stanley Vault}"
say "Memory vault: $VAULT"
mkdir -p "$VAULT/Daily"
qmd collection list 2>/dev/null | grep -q 'vault' || qmd collection add "$VAULT" --name vault || true

command -v claude >/dev/null || echo "Note: Claude Code is not installed (https://claude.com/claude-code). Codex also works: ./up.sh <dir> codex"
cat <<MSG

Done. Start Stanley inside any project folder:
  $DIR/up.sh ~/path/to/your/repo
Optional: export STANLEY_VAULT_DIR=~/path/to/your/ObsidianVault/Stanley  (default: $VAULT)
          ./install.sh --all   for natural Chinese voices (Kokoro)
MSG
