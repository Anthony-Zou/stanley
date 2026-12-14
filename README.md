# Stanley

**A 3D voice companion for thinking out loud while you read, and a face, voice and memory for Claude Code and Codex.**

Pick an anime-style 3D character (any VRM), talk to it in English, Chinese or both, and
everything you say lands as plain markdown in your Obsidian vault. Read a report out loud and
Stanley turns your spoken thoughts into a one-page summary that keeps *your* judgments apart
from the source text. Ask a panel of characters (policy, capital, academia, and any you add) what
they see in it, then rehearse pitching it to a boss, client, interviewer or investor.

Speech recognition, voices and memory run on your Mac. Answers come from the Claude Code or
Codex you already use.

![A panel of 3D characters discussing a question](docs/ui/panel.jpg)

## What makes it different

| | Stanley |
|---|---|
| **3D characters you can swap** | Any `.vrm` (VRoid Studio, VRoid Hub, the bundled CC0 samples), with lip-sync |
| **Talk, don't type** | Hold Space or go hands-free; whisper.cpp large-v3-turbo handles English, Chinese, and both mixed |
| **Local voice and memory** | whisper.cpp for listening, Ollama phonon / Kokoro / macOS voices for speaking, markdown notes searched with [qmd](https://github.com/tobi/qmd) |
| **Plugs into your agent** | Claude Code (hooks) or Codex: your voice goes into the agent's prompt, its last line is spoken back |
| **Built for reading** | Spoken notes → per-report notes → a one-pager; your own takes are tagged, unverified claims are marked |
| **A panel, not a chatbot** | Several characters with their own knowledge folders build on each other's points |
| **Practice mode** | Pitch what you read, get grilled, get a coaching card with pace and filler-word stats |

## Install (Mac with Apple Silicon)

You need a Mac with an M-series chip and a Claude account (Pro or Max) or a ChatGPT account for Codex.

**Download the app (easiest)**

1. Download **Stanley.dmg** from [Releases](https://github.com/Anthony-Zou/stanley/releases/latest).
2. Open it and drag **Stanley** into **Applications**.
3. Open Stanley. The app is signed and notarized by Apple, so it opens like any other app
   (macOS asks once to confirm it was downloaded from the internet).
4. A Terminal window runs the one-time setup (5-15 minutes, mostly downloads): speech models,
   voices, 3D characters, Claude Code, Obsidian, and your notes vault in `~/Documents/Stanley Vault`. Homebrew may ask
   for your Mac password. Then Stanley starts: sign in to Claude Code once, allow the microphone in
   your browser, and hold **Space** to talk.

After that, just open Stanley from Launchpad.

**Or one line in Terminal**

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Anthony-Zou/stanley/main/get.sh)"
```

This installs Homebrew if needed, puts Stanley in `~/Stanley`, installs everything, and adds
Stanley.app to `~/Applications`. Add `--all` at the end for natural Chinese voices (Kokoro).

**Or from source**

```bash
git clone https://github.com/Anthony-Zou/stanley.git ~/Stanley && cd ~/Stanley && ./install.sh
```

Building the app yourself (`scripts/build-app.sh --dmg`) signs and notarizes it only if you have a
Developer ID certificate and a `notarytool` profile; otherwise it stays unsigned and macOS asks you
to allow it once under **System Settings → Privacy & Security → Open Anyway**.

## Run from Terminal

```bash
export STANLEY_VAULT_DIR=~/Documents/MyVault/Stanley   # optional, a folder in your Obsidian vault
./up.sh ~/path/to/your/project          # Claude Code
./up.sh ~/path/to/your/project codex    # Codex
./down.sh                               # stop
```

The page opens at http://localhost:7788. Hold **Space** to talk.

| Mode | What it does |
|---|---|
| **Claude Code** | Your speech is typed into the agent; it answers in the terminal and speaks a one-line summary |
| **Stanley** | Live, hands-free chat with the character; interrupt any time |
| **Panel** | Several characters discuss your question from different angles |
| **Notes** | Only listens and writes down. *Sort my day* splits the day into topics; *Done reading* writes the one-pager |
| **Practice** | Pitch, take follow-up questions, get a coaching note |

| Swap characters, colours and backgrounds | Read out loud, get a one-pager |
|---|---|
| ![Settings: pick a character](docs/ui/characters.jpg) | ![One-pager written from spoken notes](docs/ui/one-pager.jpg) |
| **Every turn is logged** | **Mobile-friendly layout** |
| ![Conversation log](docs/ui/conversation.jpg) | <img src="docs/ui/mobile.jpg" alt="Mobile layout" width="260"> |

Full feature guide and configuration: [docs/GUIDE.md](docs/GUIDE.md)

## Privacy

- Audio is transcribed on your machine. Recordings are deleted after 7 days (except in practice mode).
- Notes are plain markdown in a folder you choose. Nothing is uploaded except the text you send to your agent.
- Usage and cost of every Claude call is logged locally (`.state/usage.jsonl`) and shown on the page.

## Credits

[whisper.cpp](https://github.com/ggml-org/whisper.cpp) (MIT) ·
[three-vrm](https://github.com/pixiv/three-vrm) (MIT) ·
[Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh) (Apache-2.0) ·
[Ollama phonon](https://ollama.com/library/phonon) ·
[qmd](https://github.com/tobi/qmd) ·
sample characters by VRoid Project / pixiv / VirtualCast (see [avatar/models/LICENSES.md](avatar/models/LICENSES.md)).

## License

MIT. Bring only VRM models whose license allows your use.
