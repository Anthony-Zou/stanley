# Changelog

## v0.3.0

Stanley runs on Windows 10/11 (beta).

- Windows download: unzip `Stanley-0.3.0-windows.zip` and double-click `Stanley.cmd`; the first start runs `install.ps1` (winget: Python, ffmpeg, Node.js, Git, Poppler, Ollama; whisper.cpp Windows build, the CUDA build with an NVIDIA card; Claude Code; vault, Obsidian, Desktop and Start menu shortcuts). Or one line in PowerShell: `irm https://raw.githubusercontent.com/Anthony-Zou/stanley/main/get.ps1 | iex`
- `up.ps1` / `down.ps1` start and stop Stanley; the server runs in its own window
- Windows voices (SAPI) stand in for macOS voices, and speak when Ollama isn't running
- `compat.py`: one place for what differs between macOS, Windows and Linux (file locks, npm `.cmd` tools run without `cmd.exe`, plugin scripts by extension or `#!` line, UTF-8 everywhere, whisper.cpp paths)
- Reading: `.docx` reports work without macOS `textutil`
- Windows CI on every pull request: tests, installer, Windows voice to whisper.cpp to a daily note, server start and stop
- Not yet on Windows: phone access, `.doc` / `.pages` reports, a signed installer. See `docs/WINDOWS.md`

## v0.2.0

Stanley becomes a digital twin you can rebuild from parts, and you can reach it from your phone.

- Bring your own parts: brains `claude:` / `ollama:` / `openai:` (any OpenAI-compatible API) / `cmd:` (your own program), chosen by `STANLEY_BRAIN`, per task by `STANLEY_BRAIN_<KIND>`; voices are chains of engines (phonon, kokoro, say, openai:, cmd:); your own `.vrm` characters live in `~/.config/stanley/characters` and dropping one on the Mac's page saves it there. See `docs/PLUGINS.md`
- Stanley is a digital twin only: the Claude Code / Codex terminal mode, its hooks (`/api/prompt`, `/api/agent-done`, `/api/utterance`) and `agent/` are removed; nothing you say is typed into a terminal
- Stanley's replies (`claude -p`) run with no tools, no MCP servers and no settings or hooks from disk; every brain gets text only
- Phone access through your own server: login-only port, ssh reverse tunnel (`scripts/tunnel.sh`) and a tiny sshd gate container (`deploy/tunnel`), see `docs/phone-tunnel.md`
- Phone port hardening: route allowlist, login lockout, same-origin POSTs only, SameSite=Strict cookie, reading sources from the phone limited to public web links
- Access log of the phone address (`.state/access.jsonl`): ⚙ → Access on the Mac and `scripts/access-log.sh`; your signed-in devices are marked, everything else is a stranger
- Phone access switch in ⚙ → Access on the Mac: turns the tunnel on or off and shows whether it is connected
- The picked character is kept server-side, so every device shows the same one
- Notes: a Live switch for hands-free note taking; the screen stays awake while the mic is live
- `.state/ui.json`: hide tabs or characters, set the default character, rename characters
- `up.sh` reads a local `.env` (vault folder, your name, mic, whisper paths)
- Stanley Vault Format v0.1 (docs/spec): note types, line grammar, persona spec, JSON Schemas, an example vault, `tools/check_vault.py`, and plugin hooks (`~/.config/stanley/hooks`, 8 events)
- README for a business reader, Stanley protocol whitepaper (`docs/WHITEPAPER.md`), CONTRIBUTING, issue and PR templates

## v0.1.0

First public preview.

- 3D VRM characters with lip-sync, swappable in the page; 7 CC0 / VRM Public License samples
- Voice input with whisper.cpp (English, Chinese or mixed), spoken replies via Ollama phonon, Kokoro or macOS voices
- Obsidian memory: daily notes, corrections, qmd search
- Modes: live chat, panel, notes (sort my day, one-pager), pitch practice
- Mac app: download Stanley.dmg, drag to Applications, open; the first launch installs everything (signed and notarized)
- One-line installer (`get.sh`) and `install.sh` that also install Homebrew, Python, Claude Code and a Stanley.app shortcut
- Setup creates the notes vault (Welcome note, Daily, Reading, Personas), indexes it with qmd, and installs Obsidian
- English UI, prompts and notes
