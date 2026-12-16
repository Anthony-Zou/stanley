# Stanley — Your Personal Thinking Companion

**Don't just read it. Teach it back.**

You finish a report on Monday. On Tuesday, someone asks why you believe its conclusion.
Can you explain it without reopening the PDF?

Stanley lets you explain what you read out loud, hear other perspectives and keep a record of
what you thought in your own Obsidian vault. Speak English, Chinese or both.

<div align="center">

[![Release](https://img.shields.io/github/v/release/Anthony-Zou/stanley?style=flat-square&color=8b7bff&label=release)](https://github.com/Anthony-Zou/stanley/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-5aa9ff?style=flat-square)](LICENSE)
[![macOS](https://img.shields.io/badge/macOS-Apple%20Silicon-111?style=flat-square&logo=apple)](#-get-started)
[![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011%20(beta)-0078d4?style=flat-square)](docs/WINDOWS.md)
[![Notarized](https://img.shields.io/badge/Apple-notarized-3ddc84?style=flat-square&logo=apple&logoColor=white)](https://github.com/Anthony-Zou/stanley/releases/latest)

**[Download stable release](https://github.com/Anthony-Zou/stanley/releases/latest)** ·
**[Try decision memory](#decision-memory)** ·
**[Get started](#-get-started)** ·
**[Bring your own character, voice & AI](#-bring-your-own-character-voice-and-ai)** ·
**[Product vision](docs/PRODUCT.md)** ·
**[Whitepaper](docs/WHITEPAPER.md)** ·
**[Guide](docs/GUIDE.md)**

</div>

## Try it with one paragraph

1. **Read.** Drop a report into Stanley in **Notes** mode. Pick a claim you might repeat to someone else.
2. **Teach it back.** Look away from the page. Say what the claim means, what supports it and where you still have doubts.
3. **Challenge your explanation.** Choose **Ask the panel**. Try asking, “What else could explain this result?”
4. **Keep your reasoning.** Choose **Done reading** for a one-page brief that separates your take from the report and the panel’s comments. Tomorrow, try explaining it again before opening the brief.

For example, a report says sales rose 20% after a price cut. You might say, “The discount worked.”
What would you need to know about seasonality or advertising before you could give the discount credit?

<div align="center">
<img src="docs/ui/demo.gif" width="100%" alt="Demo: say a take while reading a report, ask the panel a question, get a one-pager saved to Obsidian">
<sub>Read a report → say your take → ask out loud → <b>Done reading</b> writes the one-pager.</sub>
</div>

## ✦ What you get

| | |
|---|---|
| **A one-pager from every read** | Your takes are tagged, unverified claims are flagged, and the brief writes itself when you're done. |
| **[Decision memory](#decision-memory) on `main`** | Confirm a choice, find it later by topic and compare revisions when your thinking changes. |
| **A panel when you're stuck** | Policy, Capital, Academia, Worker and Student build on each other's view of your question. Add your own. |
| **Ready to present** | Pitch it to a simulated boss, client, interviewer or investor, then get a coaching card. |
| **Notes you own** | Plain markdown in your vault. Open your notes directly in Obsidian or any text editor. |

## Decision memory

Available on [`main`](https://github.com/Anthony-Zou/stanley/tree/main). The **v0.3.0** downloads predate this feature.

Suppose you decide to **defer a bank connector** until three customers request it.
A month later, you can look up the original reason, record what changed and keep both versions.

1. In the full app, open [localhost:7788](http://localhost:7788/) and select the **Decisions** bookmark → **New decision**. To start with something you said, choose **Draft decision** under your own chat message.
2. Enter a topic such as `Bank connector`, select a status, and write your decision and reason. Add a **Review date** if you want it to appear under **Due**.
3. Choose **Preview** → **Confirm & save**. Stanley writes the confirmed version to a Markdown file in your vault’s `Decisions/` folder.
4. In **Stanley** mode, type `/recall Bank connector` or use **Recall** in the decision center. Both search current and previous topics locally, without calling a model. If several topics match, choose one to see its latest confirmed version and source file.

Use **Review** to save a revision and **History** to compare versions. **Changed** shows decisions whose status or choice changed. **Due** includes today and overdue dates in your browser’s local time. Clear or reschedule the date after reviewing. Closing a decision clears its date.

<details>
<summary><strong>Try it without installing Stanley, connecting a model or using a microphone</strong></summary>

[Download the main branch ZIP](https://github.com/Anthony-Zou/stanley/archive/refs/heads/main.zip), extract it and open a terminal in the extracted folder. With Python 3.12 installed, run the command for your platform.

| Platform | Command |
|---|---|
| macOS | `python3.12 preview_decisions.py` |
| Windows | `py -3.12 preview_decisions.py` |

Choose **Open decisions** → **New decision** and follow steps 2 and 3 above. Use **Recall** in the preview to find your decision. Press **Ctrl+C** in the terminal to stop. Preview files stay in `Stanley Decision Preview/Decisions/` under your home folder, separate from your regular vault.

</details>

## 📸 Take the tour

<p align="center"><img src="docs/ui/tour/tour-1-talk.jpg" width="100%" alt="Talk it through. It remembers: Stanley answers in its own voice and recalls what you said before"></p>
<p align="center"><img src="docs/ui/tour/tour-2-read.jpg" width="100%" alt="Say your take, get a one-pager: spoken notes become a brief with your judgment kept apart"></p>
<p align="center"><img src="docs/ui/tour/tour-3-panel.jpg" width="100%" alt="Five views on one question: Policy, Capital, Academia, Worker and Student"></p>
<p align="center"><img src="docs/ui/tour/tour-4-practice.jpg" width="100%" alt="Pitch it before the meeting: practice feedback saved as a note"></p>
<p align="center"><img src="docs/ui/tour/tour-5-yours.jpg" width="100%" alt="Your character, voice and AI: pick or drop in a VRM character"></p>
<p align="center"><img src="docs/ui/tour/tour-6-phone.jpg" width="100%" alt="Stanley on your phone, through a server you own"></p>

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
├── Decisions/  one Markdown file per decision with its confirmed revisions (main)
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
STANLEY_BRAIN=ollama:qwen3:8b                 # local model for general chat
STANLEY_BRAIN_PANEL=claude:claude-sonnet-5-5  # a different AI for the panel
STANLEY_TTS_VOICE="openai:nova|default"       # your voice, with a fallback
```

Anything not built in can be a small program in any language (`cmd:my-voice`, `cmd:my-brain`).
Shared persona packs can choose a character and voice but can never add a server, a key or a program:
those come only from your own `.env`. Full guide: **[docs/PLUGINS.md](docs/PLUGINS.md)**.

## ⚡ Get started

The Mac setup uses Apple Silicon and defaults to Claude. For decision memory, use the source installers below or the [standalone preview](#decision-memory).

1. Download **Stanley-0.3.0.dmg** from [Releases](https://github.com/Anthony-Zou/stanley/releases/latest) and drag it into **Applications**.
2. Open it. A one-time setup (5 to 15 minutes, mostly downloads) installs speech models, voices, characters, Obsidian and your vault.
3. If you're using Claude, sign in. Allow microphone access and hold **Space** to talk.

For a Claude-free source setup, copy [`.env.example`](.env.example) to `.env` in your checkout and set `STANLEY_BRAIN` to your provider before running `./install.sh`. The installer skips Claude Code when no features use Claude. See the [source setup guide](docs/GUIDE.md#install-from-source).

To install from source on macOS, run this in Terminal.

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Anthony-Zou/stanley/main/get.sh)"
```

**On Windows 10/11 (beta):** download **Stanley-0.3.0-windows.zip** from [Releases](https://github.com/Anthony-Zou/stanley/releases/latest), unzip it to a folder you keep, and double-click **Stanley.cmd**. To install from source, run this in PowerShell.

```powershell
irm https://raw.githubusercontent.com/Anthony-Zou/stanley/main/get.ps1 | iex
```

**Upgrading an existing source installation?** To initialize the local qmd index for general chat, run `python3 retrieval.py "/path/to/your/Stanley-vault"` from the repository with qmd installed. On Windows, use `py -3.12` in place of `python3`. Decision lookup with `/recall` works without this index.

What differs on Windows: **[docs/WINDOWS.md](docs/WINDOWS.md)**.

Building from source, configuration and every mode: **[docs/GUIDE.md](docs/GUIDE.md)**.

## ✦ Private by design

- **Decision memory** is available on localhost only. The phone interface cannot open the decision center. Stanley saves, reviews and retrieves decisions locally.
- **Regular chat** can include relevant notes in the context sent to your configured model. The default setup uses Claude. If you choose a hosted voice service, it also receives the text to speak.
- **Recordings** of everyday conversations are pruned after seven days by default. Practice recordings are kept in your vault.
- Optional phone access runs through a server you own: [docs/phone-tunnel.md](docs/phone-tunnel.md).

## Where Stanley is going

**Stanley — Your Personal AI Council.** Our long-term goal is a private panel that remembers
your reasons, challenges your assumptions and helps you revisit decisions as evidence changes.

We’re starting with reading and learning. Next we want to test whether a focused follow-up
question helps you catch a gap in your explanation and remember the idea the next day.
See the [five stages and the first learning experiment](docs/PRODUCT.md).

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
