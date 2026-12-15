# Stanley on Windows (beta)

Stanley runs on Windows 10 and 11 (64-bit). Your words are heard, written down and kept the same way
as on a Mac: speech recognition with whisper.cpp on your PC, notes as markdown in your vault,
replies from Claude with no tools.

## Install

Download **Stanley-<version>-windows.zip** from [Releases](https://github.com/Anthony-Zou/stanley/releases/latest),
unzip it to a folder you keep (for example `Documents\Stanley`), and double-click **Stanley.cmd**.
If Windows says it protected your PC, click *More info* > *Run anyway* (the scripts are not signed yet).

Or in PowerShell:

```powershell
irm https://raw.githubusercontent.com/Anthony-Zou/stanley/main/get.ps1 | iex
```

or, from a copy of this repository, double-click **Stanley.cmd** (the first time, it runs the
installer). The installer uses `winget` (built into Windows 10/11) and is safe to run again:

| Step | What it installs |
|---|---|
| Tools | Python 3.12, ffmpeg, Node.js, Git, Poppler (`pdftotext`), Ollama |
| qmd | search over your older notes (`npm install -g @tobilu/qmd`) |
| Speech to text | the latest whisper.cpp Windows build in `.tools\whisper` (the CUDA build if you have an NVIDIA card) and the model: `large-v3-turbo` with an NVIDIA card, the 3x smaller `large-v3-turbo-q5_0` on a CPU |
| Voice | Ollama `phonon`, 7 sample characters; `install.ps1 -All` adds Kokoro Chinese voices |
| Claude | the native Claude Code installer (`claude.exe`); sign in once with `claude` |
| Memory | your vault in `Documents\Stanley Vault`, Obsidian, a Stanley shortcut on the Desktop and in Start |

Leave steps out with `-Skip`, for example `install.ps1 -Skip obsidian,claude`.

## Start and stop

- Double-click **Stanley** (Desktop or Start menu), or run `.\up.ps1`. The server runs in its own
  minimized window called *Stanley server*; the page opens in your browser.
- Stop it by closing that window, or with `.\down.ps1`.
- Settings go in `.env` next to `up.ps1`, one `NAME=value` per line, as on a Mac.

## What is different from the Mac

| | Mac | Windows |
|---|---|---|
| Voices | phonon, Kokoro, macOS voices | phonon, Kokoro, **Windows voices** (Settings > Time & language > Speech; add Chinese (Simplified) for a Chinese voice). If Ollama isn't running, Stanley speaks with the Windows default voice. |
| Speech to text | Metal GPU | NVIDIA GPU (CUDA build) or CPU |
| App | Stanley.app / .dmg | Stanley.cmd + shortcuts (no installer .exe yet) |
| Phone access (⚙ → Phone) | `scripts/tunnel.sh` | not yet; the switch shows "not set up" |
| Reading .doc / .rtf / .pages | yes | .docx, PDF, HTML, markdown and text only |
| `stanley listen` in a terminal | avfoundation mic | DirectShow mic (first microphone, or `STANLEY_MIC=Microphone (Realtek Audio)`) |

Plugins: hooks and `cmd:` adapters go in `%USERPROFILE%\.config\stanley\`. Windows has no `#!` line,
so Stanley picks the program by extension (`.py`, `.ps1`, `.cmd`, `.exe`) or by the `#!` line
(`python`, `node`, or `sh`/`bash` through Git Bash).

## Status

Tested on GitHub's Windows Server runners on every pull request (`.github/workflows/windows.yml`):
unit tests, the installer, Windows voices, whisper.cpp speech to text end to end, and starting and
stopping the server. Not yet tried on a physical Windows PC with a microphone; please
[open an issue](https://github.com/Anthony-Zou/stanley/issues/new/choose) if something doesn't work.
