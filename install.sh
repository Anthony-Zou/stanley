#!/usr/bin/env bash
# Stanley installer for macOS (Apple Silicon). Safe to run again: it skips what is already there.
#   ./install.sh            everything Stanley needs, plus Claude Code if you have no agent yet
#   ./install.sh --all      also Kokoro Chinese voices (~380 MB; otherwise macOS voices speak Chinese)
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
ALL=0; [ "${1:-}" = "--all" ] && ALL=1
say() { printf '\n\033[1;34m==>\033[0m \033[1m%s\033[0m\n' "$*"; }
ok()  { printf '    \033[32m✓\033[0m %s\n' "$*"; }

[ "$(uname)" = Darwin ] || { echo "Stanley currently supports macOS only."; exit 1; }
if ! command -v brew >/dev/null; then
  [ -x /opt/homebrew/bin/brew ] && eval "$(/opt/homebrew/bin/brew shellenv)" ||
    { echo "Homebrew is missing. Run get.sh instead (see README), or install it from https://brew.sh"; exit 1; }
fi

say "1/7 Tools from Homebrew"
for pkg in python@3.12 whisper-cpp ffmpeg sox tmux poppler ollama node; do
  if brew list --formula "$pkg" >/dev/null 2>&1; then ok "$pkg"; else brew install "$pkg"; fi
done
PY="$(brew --prefix)/bin/python3.12"

say "2/7 Python environment"
[ -x "$DIR/.venv/bin/python" ] || "$PY" -m venv "$DIR/.venv"
"$DIR/.venv/bin/pip" install -q --upgrade pip numpy && ok "numpy in .venv"

say "3/7 qmd (local search over your notes)"
if command -v qmd >/dev/null; then ok qmd; else npm install -g @tobilu/qmd; fi

say "4/7 Speech-to-text models (whisper large-v3-turbo ~1.6 GB + Silero VAD)"
M="$DIR/.models/whisper"; mkdir -p "$M"
fetch() { [ -s "$M/$1" ] && ok "$1" || curl -fL --retry 3 -C - -o "$M/$1" "$2"; }
fetch ggml-large-v3-turbo.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin
fetch ggml-silero-v6.2.0.bin https://huggingface.co/ggml-org/whisper-vad/resolve/main/ggml-silero-v6.2.0.bin

say "5/7 Voice (Ollama phonon) and 3D characters"
if ! ollama list >/dev/null 2>&1; then
  brew services start ollama >/dev/null 2>&1 || (ollama serve >/dev/null 2>&1 &)
  for _ in $(seq 1 30); do ollama list >/dev/null 2>&1 && break; sleep 1; done
fi
if ollama list 2>/dev/null | grep '^phonon' >/dev/null; then ok phonon; else ollama pull phonon; fi
if ls "$DIR"/avatar/models/*.vrm >/dev/null 2>&1; then ok "characters"; else "$DIR/scripts/get-models.sh" >/dev/null && ok "7 sample characters"; fi
[ "$ALL" = 1 ] && "$DIR/scripts/get-kokoro.sh"

say "6/7 Your AI agent"
if command -v claude >/dev/null; then ok "Claude Code"
elif command -v codex >/dev/null; then ok "Codex"
else brew install --cask claude-code && ok "Claude Code installed (you sign in the first time Stanley starts)"
fi

say "7/7 Memory (Obsidian vault + qmd search) and shortcuts"
VAULT="${STANLEY_VAULT_DIR:-$HOME/Documents/Stanley Vault}"
STANLEY_VAULT_DIR="$VAULT" "$DIR/.venv/bin/python" -c "import stanley, panel; stanley.ensure_scaffold(); panel.ensure_defaults()" \
  && ok "vault: $VAULT (Daily, Reading, Personas, People, Welcome note)"
# register the vault with qmd unless a collection already points at this folder
VAULT_REAL="$(cd "$VAULT" 2>/dev/null && pwd -P || echo "$VAULT")"
QMD_HAS=""; QMD_NAMES=" "
for c in $(qmd collection list 2>/dev/null | sed -n 's|^\([^ ]*\) (qmd://.*|\1|p'); do
  QMD_NAMES="$QMD_NAMES$c "
  p="$(qmd collection show "$c" 2>/dev/null | sed -n 's/^ *Path: *//p')"
  [ -n "$p" ] || continue
  p_real="$(cd "$p" 2>/dev/null && pwd -P || echo "$p")"
  if [ "$p" = "$VAULT" ] || [ "$p_real" = "$VAULT_REAL" ]; then QMD_HAS="$c"; fi
done
if [ -z "$QMD_HAS" ]; then
  case "$QMD_NAMES" in *" vault "*) QMD_NAME=stanley-vault ;; *) QMD_NAME=vault ;; esac
  qmd collection add "$VAULT" --name "$QMD_NAME" >/dev/null 2>&1 || true
fi
qmd update >/dev/null 2>&1 || true
ok "qmd search over the vault"
if [ -d /Applications/Obsidian.app ] || [ -d "$HOME/Applications/Obsidian.app" ]; then ok "Obsidian"
elif [ "${STANLEY_NO_OBSIDIAN:-0}" = 1 ]; then ok "Obsidian skipped (STANLEY_NO_OBSIDIAN=1)"
else brew install --cask obsidian && ok "Obsidian installed"; fi
if [ -d /Applications/Stanley.app ] || [ -d "$HOME/Applications/Stanley.app" ]; then ok "Stanley.app"
else "$DIR/scripts/build-app.sh" --install >/dev/null && ok "Stanley.app in ~/Applications (also in Launchpad)"; fi
touch "$DIR/.installed"
mkdir -p "$HOME/.local/bin"
ln -sf "$DIR/up.sh" "$HOME/.local/bin/stanley-up"
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) grep -q '.local/bin' "$HOME/.zprofile" 2>/dev/null ||
  echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.zprofile";; esac
ok "terminal command: stanley-up [project folder]"

cat <<MSG

$(printf '\033[1;32mStanley is ready.\033[0m')
  • Open Stanley.app (Launchpad or ~/Applications), or run: stanley-up
  • First start: Claude Code asks you to sign in, and your browser asks for the microphone.
  • Your notes live in: $VAULT (open it in Obsidian with "Open folder as vault").
  • Hold Space on the page to talk.
Optional: ./install.sh --all   for natural Chinese voices (Kokoro)
MSG
