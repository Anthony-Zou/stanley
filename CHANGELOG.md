# Changelog

## v0.1.0 (unreleased)

First public preview.

- 3D VRM characters with lip-sync, swappable in the page; 7 CC0 / VRM Public License samples
- Voice input with whisper.cpp (English, Chinese or mixed), spoken replies via Ollama phonon, Kokoro or macOS voices
- Obsidian memory: daily notes, corrections, qmd search
- Modes: live chat, panel, notes (sort my day, one-pager), pitch practice
- Mac app: download Stanley.dmg, drag to Applications, open; the first launch installs everything
- One-line installer (`get.sh`) and `install.sh` that also install Homebrew, Python, Claude Code and a Stanley.app shortcut
- Setup creates the notes vault (Welcome note, Daily, Reading, Personas), indexes it with qmd, and installs Obsidian
- English UI, prompts and notes
- Phone access through your own server: login-only port, ssh reverse tunnel (`scripts/tunnel.sh`) and a tiny sshd gate container (`deploy/tunnel`), see `docs/phone-tunnel.md`
- Access log of the phone address (`.state/access.jsonl`): ⚙ → Access on the Mac and `scripts/access-log.sh`; your signed-in devices are marked, everything else is a stranger
- Phone access switch in ⚙ → Access on the Mac: turns the tunnel on or off and shows whether it is connected (Mac only, logged)
- The picked character is kept server-side, so every device shows the same one
- Notes: a Live switch for hands-free note taking; the screen stays awake while the mic is live
- `.state/ui.json`: hide tabs or characters, set the default character, rename characters
- Stanley is a digital twin only: the Claude Code / Codex terminal mode, its hooks (`/api/prompt`, `/api/agent-done`, `/api/utterance`) and `agent/` are removed; nothing you say is typed into a terminal
- Stanley's replies (`claude -p`) run with no tools, no MCP servers and no settings or hooks from disk
- Stanley Vault Format v0.1 (docs/spec): note types, line grammar, persona spec, JSON Schemas, an example vault, `tools/check_vault.py`, and plugin hooks (`~/.config/stanley/hooks`, 8 events)
