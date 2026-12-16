#!/usr/bin/env bash
# Stanley installer for macOS (Apple Silicon). Safe to run again: it skips what is already there.
#   ./install.sh            everything Stanley needs for the configured provider
#   ./install.sh --all      also Kokoro Chinese voices (~380 MB; otherwise macOS voices speak Chinese)
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"
# Read the same provider configuration as up.sh.
if [ -f .env ]; then
  set -a
  . ./.env
  set +a
fi
ALL=0; [ "${1:-}" = "--all" ] && ALL=1
say() { printf '\n\033[1;34m==>\033[0m \033[1m%s\033[0m\n' "$*"; }
ok()  { printf '    \033[32m✓\033[0m %s\n' "$*"; }

[ "$(uname)" = Darwin ] || { echo "Stanley currently supports macOS only."; exit 1; }
if ! command -v brew >/dev/null; then
  [ -x /opt/homebrew/bin/brew ] && eval "$(/opt/homebrew/bin/brew shellenv)" ||
    { echo "Homebrew is missing. Run get.sh instead (see README), or install it from https://brew.sh"; exit 1; }
fi

say "1/7 Tools"
for pkg in whisper-cpp ffmpeg sox tmux poppler ollama; do
  if brew list --formula "$pkg" >/dev/null 2>&1; then ok "$pkg"; else brew install "$pkg"; fi
done

# qmd requires Node.js 22 or newer. Reuse any compatible Node and npm on PATH.
if node -e 'process.exit(Number(process.versions.node.split(".")[0]) >= 22 ? 0 : 1)' >/dev/null 2>&1 &&
   npm --version >/dev/null 2>&1; then
  ok "using existing Node.js $(node --version) and npm"
else
  if ! brew list --formula node >/dev/null 2>&1; then brew install node; fi
  export PATH="$(brew --prefix node)/bin:$PATH"
  ok "using Homebrew Node.js $(node --version) and npm"
fi
say "2/7 Python environment"
if [ ! -x "$DIR/.venv/bin/python" ]; then
  if python3.12 -c 'import sys, venv; sys.exit(sys.version_info[:2] != (3, 12))' >/dev/null 2>&1; then
    PY=$(command -v python3.12)
    ok "using existing Python 3.12 ($PY)"
  else
    if ! brew list --formula python@3.12 >/dev/null 2>&1; then brew install python@3.12; fi
    PY="$(brew --prefix python@3.12)/bin/python3.12"
  fi
  "$PY" -m venv "$DIR/.venv"
fi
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

say "6/7 Claude CLI (only for features configured to use Claude)"
NEEDS_CLAUDE=$("$DIR/.venv/bin/python" -B - <<'PY'
from stanley import brain_for

kinds = ("live", "panel", "classify", "reading", "topics", "practice",
         "pitch", "summary", "persona-memory", "other", "chat")
print(int(any(brain_for(kind)[0] == "claude" for kind in kinds)))
PY
)
if [ "$NEEDS_CLAUDE" = 0 ]; then
  ok "Claude CLI skipped"
elif command -v claude >/dev/null; then
  ok "Claude CLI"
else
  brew install --cask claude-code && ok "Claude CLI installed (sign in once with: claude)"
fi

say "7/7 Memory (Obsidian vault + qmd search) and shortcuts"
VAULT="${STANLEY_VAULT_DIR:-$HOME/Documents/Stanley Vault}"
STANLEY_VAULT_DIR="$VAULT" "$DIR/.venv/bin/python" -c "import stanley, panel; stanley.ensure_scaffold(); panel.ensure_defaults()" \
  && ok "vault: $VAULT (Daily, Reading, Personas, People, Welcome note)"
if "$DIR/.venv/bin/python" "$DIR/retrieval.py" "$VAULT"; then
  ok "dedicated qmd search over the vault"
else
  echo "qmd setup failed; using title fallback. Retry with python3 retrieval.py <vault>."
fi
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
  • First start: allow microphone access in your browser.
$(if [ "$NEEDS_CLAUDE" = 1 ]; then echo "  • For Claude-backed features, sign in once (run: claude)."; fi)
  • Your notes live in: $VAULT (open it in Obsidian with "Open folder as vault").
  • Hold Space on the page to talk.
Optional: ./install.sh --all   for natural Chinese voices (Kokoro)
MSG
