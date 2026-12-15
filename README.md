<div align="center">

<img src="docs/ui/hero.jpg" alt="Stanley: your digital twin, with a face, a voice and a memory" width="100%">

<br>

[![Release](https://img.shields.io/github/v/release/Anthony-Zou/stanley?style=flat-square&color=8b7bff&label=release)](https://github.com/Anthony-Zou/stanley/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-5aa9ff?style=flat-square)](LICENSE)
[![macOS](https://img.shields.io/badge/macOS-Apple%20Silicon-111?style=flat-square&logo=apple)](#-quick-start)
[![Notarized](https://img.shields.io/badge/Apple-notarized-3ddc84?style=flat-square&logo=apple&logoColor=white)](https://github.com/Anthony-Zou/stanley/releases/latest)

**[Download](https://github.com/Anthony-Zou/stanley/releases/latest)** ·
**[Quick start](#-quick-start)** ·
**[How it works](#-how-it-works)** ·
**[Guide](docs/GUIDE.md)**

<br><br>

<img src="docs/ui/demo.gif" width="100%" alt="Demo: say a take while reading a report, ask your twin a question, get a one-pager saved to Obsidian">

<sub>Read a report → say your take in Notes → ask your twin out loud → <b>Done reading</b> writes the one-pager into Obsidian.</sub>

</div>

<br>

> **Your digital twin: a voice and a memory for how you think.**
> A 3D character you talk to out loud, that hears you on-device, talks it through with you, and
> quietly writes everything you think into your own Obsidian vault. It does not drive a terminal
> or an agent: Stanley listens, takes notes and talks, nothing more.

Stanley is built for the moment you are reading something that matters (a market report, a paper,
a strategy deck) and want to think out loud with someone who keeps notes, keeps *your* opinions
apart from the source, and can call in a room of experts when you get stuck.

## ✦ Why Stanley

<table>
<tr>
<td width="33%" valign="top">

### 🧍 A face
Any `.vrm` character, from VRoid Studio, VRoid Hub or the bundled samples, with real-time lip-sync
in the browser. Swap characters, colours and backgrounds in a click, or drop your own model on the page.

</td>
<td width="33%" valign="top">

### 🎙 A voice
Hold <kbd>Space</kbd>, go hands-free, or switch Notes to **Live** and just think out loud.
**whisper.cpp large-v3-turbo** transcribes English, Chinese or both mixed, **on your Mac**. Replies are spoken by local voices (Ollama phonon, Kokoro, macOS).

</td>
<td width="33%" valign="top">

### 🧠 A memory
Every turn lands as plain markdown in your **Obsidian** vault: daily notes, reading notes, one-pagers.
Searched locally with [qmd](https://github.com/tobi/qmd). Your notes, your folder, no lock-in.

</td>
</tr>
<tr>
<td valign="top">

### 📄 Read → one-pager
Read a report aloud and drop in your takes. Stanley tags *your* judgments, marks unverified
claims, and writes a one-page brief when you say you're done.

</td>
<td valign="top">

### 👥 A panel, not a chatbot
Policy, Capital, Academia, Worker, Student, or anyone you add. Each has its own knowledge folder,
and they build on each other's points instead of arguing for sport.

</td>
<td valign="top">

### 🎯 Practice mode
Pitch what you read to a boss, client, interviewer or investor. Take their follow-ups, then get a
coaching card with pace, pauses and filler-word stats.

</td>
</tr>
</table>

## ✦ See it

<p align="center">
  <img src="docs/ui/panel.jpg" alt="A panel of 3D characters discussing a question" width="100%">
  <br><sub><b>The panel.</b> Ask one question, hear it from five walks of life.</sub>
</p>

| Read out loud, get a one-pager | Swap characters, colours and backgrounds |
|---|---|
| ![One-pager written from spoken notes](docs/ui/one-pager.jpg) | ![Settings: pick a character](docs/ui/characters.jpg) |
| **Every turn is logged** | **Mobile-friendly layout** |
| ![Conversation log](docs/ui/conversation.jpg) | <img src="docs/ui/mobile.jpg" alt="Mobile layout" width="260"> |

## ✦ How it works

```mermaid
flowchart LR
    you([🎙 You speak]) --> stt["whisper.cpp<br/><sub>on-device speech-to-text</sub>"]
    stt --> reply["Stanley's replies<br/><sub>Claude via claude -p, no tools</sub>"]
    reply --> tts["Local voice<br/><sub>phonon · Kokoro · macOS</sub>"]
    tts --> face["3D VRM character<br/><sub>lip-sync in the browser</sub>"]
    stt --> vault[("Obsidian vault<br/><sub>daily notes · one-pagers</sub>")]
    reply <--> qmd["qmd<br/><sub>local search</sub>"] <--> vault
```

Listening, speaking and memory all run on your Mac. Only the text Stanley answers leaves it, sent
to Claude with no tools: no shell, no files, no MCP. Nothing you say is typed into a terminal.

## ⚡ Quick start

You need a Mac with Apple Silicon and a Claude (Pro or Max) account.

**1. Download the app** (easiest)

1. Grab **Stanley-0.1.0.dmg** from [Releases](https://github.com/Anthony-Zou/stanley/releases/latest)
   and drag **Stanley** into **Applications**.
2. Open it. The app is signed and notarized by Apple, so it opens like any other app.
3. A Terminal window runs the one-time setup (5-15 minutes, mostly downloads): speech models,
   voices, 3D characters, the Claude CLI, Obsidian, and your vault in `~/Documents/Stanley Vault`.
   Homebrew may ask for your Mac password.
4. Sign in to Claude once, allow the microphone, and hold **Space** to talk.

After that, Stanley is one click away in Launchpad.

**2. Or one line in Terminal**

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Anthony-Zou/stanley/main/get.sh)"
```

Installs Homebrew if needed, puts Stanley in `~/Stanley`, installs everything, and adds Stanley.app
to `~/Applications`. Add `--all` for natural Chinese voices (Kokoro).

<details>
<summary><b>3. Or from source</b></summary>

```bash
git clone https://github.com/Anthony-Zou/stanley.git ~/Stanley && cd ~/Stanley && ./install.sh
```

Run it from Terminal:

```bash
export STANLEY_VAULT_DIR=~/Documents/MyVault/Stanley   # optional, a folder in your Obsidian vault
./up.sh                                 # start
./down.sh                               # stop
```

The page opens at http://localhost:7788.

Building the app yourself (`scripts/build-app.sh --dmg`) signs and notarizes it only if you have a
Developer ID certificate and a `notarytool` profile; otherwise it stays unsigned and macOS asks you
to allow it once under **System Settings → Privacy & Security → Open Anyway**.

</details>

## ✦ Four modes

| Mode | What it does |
|---|---|
| **Stanley** | Live, hands-free conversation with your character; interrupt any time |
| **Panel** | Several characters think through your question from different angles |
| **Notes** | Only listens and writes; *Live* keeps it listening hands-free. *Sort my day* splits the day into topics; *Done reading* writes the one-pager |
| **Practice** | Pitch, take follow-up questions, get a coaching card |

Full feature guide and configuration: **[docs/GUIDE.md](docs/GUIDE.md)**

## An open format for learning by reading aloud

Read a report aloud → think it through with a panel → write a one-pager → practise presenting it.
Every step is plain Markdown in your vault, defined by an open spec so other tools can build on it:
note types and line grammar, persona packs, and plugin hooks. See
[docs/spec](docs/spec/README.md), and check any vault with `python3 tools/check_vault.py <vault>`.

## ✦ Private by design

- 🎙 Audio is transcribed on your machine. Recordings are deleted after 7 days (kept only in practice mode).
- 📁 Notes are plain markdown in a folder you choose. The only text that leaves your Mac is what Stanley needs to reply or write a one-pager, sent to Claude with no tools.
- 📱 Optional phone access through a server you own, behind a password: [docs/phone-tunnel.md](docs/phone-tunnel.md).
- 📊 Usage and cost of every Claude call is logged locally (`.state/usage.jsonl`) and shown on the page.

## ✦ Where it's going

Stanley is **local-first**. Your computer is the brain and the memory; other devices are a face and
a pair of ears that talk to it.

| Layer | What lives there | Status |
|---|---|---|
| **Private** | Raw notes, recordings, your vault. Never leaves your machine. | ✅ today |
| **Phone** | The same character on your phone, through a server you own, behind a password. | ✅ today ([guide](docs/phone-tunnel.md)) |
| **Sync** | Your persona, memory summaries and takes across your own devices, end-to-end encrypted; a server only relays. | 🧭 planned |
| **Connect** | An opt-in public persona card others can talk to, sharing only what you choose. | 🧭 planned |

## ✦ Built on

[whisper.cpp](https://github.com/ggml-org/whisper.cpp) (MIT) ·
[three-vrm](https://github.com/pixiv/three-vrm) (MIT) ·
[Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh) (Apache-2.0) ·
[Ollama phonon](https://ollama.com/library/phonon) ·
[qmd](https://github.com/tobi/qmd) ·
sample characters by VRoid Project / pixiv / VirtualCast (see [avatar/models/LICENSES.md](avatar/models/LICENSES.md)).

## Contributing

Bug reports, fixes, characters and plugins are all welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md) or a [good first issue](https://github.com/Anthony-Zou/stanley/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22).

## License

MIT. Bring only VRM models whose license allows your use.

<div align="center">
<br>
<sub>If Stanley helps you think, a ⭐ helps other people find it.</sub>
</div>
