<div align="center">

<img src="docs/ui/hero.jpg" alt="Stanley: your digital twin, with a face, a voice and a memory" width="100%">

<br>

[![Release](https://img.shields.io/github/v/release/Anthony-Zou/stanley?style=flat-square&color=8b7bff&label=release)](https://github.com/Anthony-Zou/stanley/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-5aa9ff?style=flat-square)](LICENSE)
[![macOS](https://img.shields.io/badge/macOS-Apple%20Silicon-111?style=flat-square&logo=apple)](#-get-started)
[![Notarized](https://img.shields.io/badge/Apple-notarized-3ddc84?style=flat-square&logo=apple&logoColor=white)](https://github.com/Anthony-Zou/stanley/releases/latest)

**[Download](https://github.com/Anthony-Zou/stanley/releases/latest)** ·
**[Get started](#-get-started)** ·
**[Whitepaper](docs/WHITEPAPER.md)** ·
**[Guide](docs/GUIDE.md)**

</div>

## Read it. Say what you think. Walk away with a brief.

**Stanley is a voice thinking partner for people who read to decide.** Read a report out loud,
say your takes as you go, and Stanley turns them into a one-page brief in your own Obsidian vault,
with *your* judgment kept apart from what the source said.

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
| **Swap any part** | Your own VRM character, any voice per language, and the AI underneath: Claude, a local model through Ollama, any OpenAI-compatible API, or your own program. [How](docs/PLUGINS.md) |
| **Notes you own** | Plain markdown in your vault. Voice and memory run on your Mac. No lock-in. |

Built for analysts, consultants, founders, strategy teams and students: anyone whose job is to read,
judge and present. English, Chinese, or both in one sentence.

<p align="center">
  <img src="docs/ui/panel.jpg" alt="A panel of 3D characters discussing a question" width="100%">
</p>

| One-pager from spoken notes | Any VRM character, your look |
|---|---|
| ![One-pager written from spoken notes](docs/ui/one-pager.jpg) | ![Settings: pick a character](docs/ui/characters.jpg) |

## ⚡ Get started

You need a Mac with Apple Silicon and a Claude (Pro or Max) account.

1. Download **Stanley-0.2.0.dmg** from [Releases](https://github.com/Anthony-Zou/stanley/releases/latest) and drag it into **Applications**.
2. Open it. A one-time setup (5 to 15 minutes, mostly downloads) installs speech models, voices, characters, Obsidian and your vault.
3. Sign in to Claude, allow the microphone, and hold **Space** to talk.

Prefer Terminal?

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Anthony-Zou/stanley/main/get.sh)"
```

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
