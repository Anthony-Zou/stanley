## Try decision memory locally

Download this branch with **Code → Download ZIP** and extract it. With Python 3.12 installed,
open **Preview.command** on macOS or run `python3 preview_decisions.py` from the extracted folder
(Windows: `py -3.12 preview_decisions.py`). No API key or microphone required.
Choose **New decision → Preview → Confirm & save**. Reopen **Review** to record a change.
Set an optional **Review date**. **Due** includes today and overdue dates in your browser's
local time. After reviewing, clear the date or schedule the next one. Closing a decision
clears its schedule. **Changed** tracks revisions to status or decision text.
**History** shows earlier reasons and what changed between versions. Use **Recall** to search by current or earlier topic.
In local Stanley chat, type `/recall Bank connector` to look up a confirmed decision without
sending the query to a model. If several titles match, pick one. The result shows the latest
confirmed version and the source file. A search does not change the decision. Stop the preview with Ctrl+C. Files persist in
`~/Stanley Decision Preview/Decisions`, separate from your regular vault.

In the full app, use the bookmark button on localhost or **Draft decision** under your own
chat message. This preview records explicit choices. It does not infer decisions from a conversation.
For existing installations, run `python3 retrieval.py "/path/to/your/Stanley-vault"` to initialize
the scoped local search index before using chat retrieval. This indexes the selected folder locally.
Release links below still point to the stable app.

<div align="center">

<img src="docs/ui/hero.jpg" alt="Stanley: your digital twin, with a face, a voice and a memory" width="100%">

<br>

[![Release](https://img.shields.io/github/v/release/Anthony-Zou/stanley?style=flat-square&color=8b7bff&label=release)](https://github.com/Anthony-Zou/stanley/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-5aa9ff?style=flat-square)](LICENSE)
[![macOS](https://img.shields.io/badge/macOS-Apple%20Silicon-111?style=flat-square&logo=apple)](#-get-started)
[![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011%20(beta)-0078d4?style=flat-square)](docs/WINDOWS.md)
[![Notarized](https://img.shields.io/badge/Apple-notarized-3ddc84?style=flat-square&logo=apple&logoColor=white)](https://github.com/Anthony-Zou/stanley/releases/latest)

**[Download](https://github.com/Anthony-Zou/stanley/releases/latest)** ·
**[Get started](#-get-started)** ·
**[Bring your own character, voice & AI](#-bring-your-own-character-voice-and-ai)** ·
**[Whitepaper](docs/WHITEPAPER.md)** ·
**[Guide](docs/GUIDE.md)**

</div>

## Read it. Say what you think. Walk away with a brief.

**Stanley is a voice thinking partner for people who read to decide.** Read a report out loud,
say your takes as you go, and Stanley turns them into a one-page brief in your own Obsidian vault,
with *your* judgment kept apart from what the source said.

**Every part is yours to swap:** your own 3D character, your own voice, and your own AI.

<div align="center">
<img src="docs/ui/demo.gif" width="100%" alt="Demo: say a take while reading a report, ask your twin a question, get a one-pager saved to Obsidian">
<sub>Read a report → say your take → ask out loud → <b>Done reading</b> writes the one-pager.</sub>
</div>

## ✦ What you get

| | |
|---|---|
| **A one-pager from every read** | Your takes are tagged, unverified claims are flagged, and the brief writes itself when you're done. |
| **A panel when you're stuck** | Policy, Capital, Academia, Worker and Student build on each other's view of your question. Add your own. |
| **Ready to present** | Pitch it to a simulated boss, client, interviewer or investor, then get a coaching card. |
| **Notes you own** | Plain markdown in your vault. Voice and memory run on your Mac. No lock-in. |

Built for analysts, consultants, founders, strategy teams and students: anyone whose job is to read,
judge and present. English, Chinese, or both in one sentence.

## 📸 Take the tour

<p align="center"><img src="docs/ui/tour/tour-1-talk.jpg" width="100%" alt="Talk it through. It remembers: the twin answers in its own voice and recalls what you said before"></p>
<p align="center"><img src="docs/ui/tour/tour-2-read.jpg" width="100%" alt="Say your take, get a one-pager: spoken notes become a brief with your judgment kept apart"></p>
<p align="center"><img src="docs/ui/tour/tour-3-panel.jpg" width="100%" alt="Five views on one question: Policy, Capital, Academia, Worker and Student"></p>
<p align="center"><img src="docs/ui/tour/tour-4-practice.jpg" width="100%" alt="Pitch it before the meeting: practice feedback saved as a note"></p>
<p align="center"><img src="docs/ui/tour/tour-5-yours.jpg" width="100%" alt="Your character, voice and AI: pick or drop in a VRM character"></p>
<p align="center"><img src="docs/ui/tour/tour-6-phone.jpg" width="100%" alt="The same twin on your phone, through a server you own"></p>

## 🗂 What lands in your Obsidian vault

Everything Stanley writes is plain markdown in your own vault. These are real files from the
[example vault](docs/spec/v0.1/examples/vault), written by Stanley's own code.

<p align="center"><img src="docs/ui/vault/vault-1-reading.jpg" width="100%" alt="A reading note: your takes, the panel's views, links to the one-pager and practice"></p>
<p align="center"><img src="docs/ui/vault/vault-2-spoken.jpg" width="100%" alt="Spoken notes organized by the report's sections, with your takes kept apart"></p>
<p align="center"><img src="docs/ui/vault/vault-3-daily.jpg" width="100%" alt="A daily log: everything you said, timestamped and linked"></p>
<p align="center"><img src="docs/ui/vault/vault-4-graph.jpg" width="100%" alt="Graph view: days, reports, one-pagers and practice linked together"></p>

<details>
<summary>Vault layout</summary>

```text
Stanley/
├── Daily/      one log per day + a short day summary
├── Reading/    one note per report, its spoken notes and its one-pager
├── Pitch/      practice feedback with the transcript
├── Personas/   panel members: who they are, their voice, their own notes
└── People/     Me and Stanley, so every line links to who said it
```

The format is open: [Stanley Vault Format v0.1](docs/spec/README.md).
</details>

## 🧩 Bring your own character, voice and AI

Stanley is not one fixed character. Plug in your own, each in one step:

| 🧍 Character | 🎙 Voice | 🧠 AI |
|---|---|---|
| **Drop any `.vrm` file on the page.** Make one in [VRoid Studio](https://vroid.com/en/studio) or download one from [VRoid Hub](https://hub.vroid.com); it stays in your character list. | **Pick a voice per language,** or chain several: `openai:nova\|Spencer`. Built in: phonon, Kokoro, macOS voices. | **Claude by default.** Or a local model through Ollama, any OpenAI-compatible API (OpenAI, OpenRouter, LM Studio, vLLM), or your own program. |

```bash
# .env next to up.sh
STANLEY_BRAIN=ollama:qwen3:8b                 # replies never leave your Mac
STANLEY_BRAIN_PANEL=claude:claude-sonnet-5-5  # a different AI for the panel
STANLEY_TTS_VOICE="openai:nova|default"       # your voice, with a fallback
```

Anything not built in can be a small program in any language (`cmd:my-voice`, `cmd:my-brain`).
Shared persona packs can choose a character and voice but can never add a server, a key or a program:
those come only from your own `.env`. Full guide: **[docs/PLUGINS.md](docs/PLUGINS.md)**.

## ⚡ Get started

You need a Mac with Apple Silicon and a Claude (Pro or Max) account.

1. Download **Stanley-0.3.0.dmg** from [Releases](https://github.com/Anthony-Zou/stanley/releases/latest) and drag it into **Applications**.
2. Open it. A one-time setup (5 to 15 minutes, mostly downloads) installs speech models, voices, characters, Obsidian and your vault.
3. Sign in to Claude, allow the microphone, and hold **Space** to talk.

Prefer Terminal?

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Anthony-Zou/stanley/main/get.sh)"
```

**On Windows 10/11 (beta):** download **Stanley-0.3.0-windows.zip** from [Releases](https://github.com/Anthony-Zou/stanley/releases/latest), unzip it to a folder you keep, and double-click **Stanley.cmd**. Or in PowerShell:

```powershell
irm https://raw.githubusercontent.com/Anthony-Zou/stanley/main/get.ps1 | iex
```

What differs on Windows: **[docs/WINDOWS.md](docs/WINDOWS.md)**.

Building from source, configuration and every mode: **[docs/GUIDE.md](docs/GUIDE.md)**.

## ✦ Private by design

- **On your Mac:** speech recognition ([whisper.cpp](https://github.com/ggml-org/whisper.cpp)), voices, the 3D character and your notes.
- **Leaves your Mac:** only the text Stanley needs to reply, sent to Claude with **no tools**: no shell, no files, no MCP.
- Recordings are deleted after 7 days. Every Claude call and its cost is logged locally.
- Optional phone access runs through a server you own: [docs/phone-tunnel.md](docs/phone-tunnel.md).

## ✦ Where it's going

| Layer | What it adds | Status |
|---|---|---|
| **Private** | Notes, recordings and vault on your machine | ✅ today |
| **Phone** | The same character on your phone, via your own server | ✅ today |
| **Sync** | Persona, memory and takes across your devices, end-to-end encrypted | 🧭 planned |
| **Connect** | An opt-in public persona others can talk to | 🧭 planned |

The reading loop is an **open format** ([docs/spec](docs/spec/README.md)): note types, persona packs
and plugin hooks, so anyone can build on it. How the face, voice, brain and memory fit together, and how to swap each one, is in the
**[whitepaper](docs/WHITEPAPER.md)**.

## Contributing

Bug reports, fixes, characters, persona packs and plugins are welcome. Start with
[CONTRIBUTING.md](CONTRIBUTING.md) or a [good first issue](https://github.com/Anthony-Zou/stanley/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22).

## License

MIT. Built on [whisper.cpp](https://github.com/ggml-org/whisper.cpp), [three-vrm](https://github.com/pixiv/three-vrm),
[Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh), [Ollama phonon](https://ollama.com/library/phonon)
and [qmd](https://github.com/tobi/qmd). Sample characters: see [avatar/models/LICENSES.md](avatar/models/LICENSES.md).
Bring only VRM models whose license allows your use.

<div align="center">
<br>
<sub>If Stanley helps you think, a ⭐ helps other people find it.</sub>
</div>
