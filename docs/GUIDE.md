# Stanley user guide

Full feature reference. For the overview and install, see the [README](../README.md).

**Core: voice → Obsidian.** Record your voice, transcribe locally with whisper.cpp
(`ggml-large-v3-turbo`, handles 中英混合), and append every turn to a daily
markdown note in the Obsidian vault, with frontmatter and `[[wiki links]]`.
Stanley can talk back through Ollama's `phonon` TTS. Everything runs locally.

## Start everything (face + voice + memory + agent)

```bash
./up.sh ~/path/to/your/repo          # Claude Code (default)
./up.sh ~/path/to/your/repo codex    # Codex (pane-watch fallback, no hooks)
./down.sh
```

`up.sh` creates tmux session `stanley`: window `agent` runs Claude Code with Stanley's
hooks + qmd MCP + voice prompt, window `server` runs `server.py` (avatar page on
http://localhost:7788, whisper-server kept warm on :8178). The browser opens automatically.

On the page: **hold Space** (or click 🎙) to talk, release to send. The transcript is logged
to the vault and typed into the agent's prompt. The agent works in the terminal as usual and
ends every reply with a `🔊 ` line; the Stop hook sends it back, Stanley speaks it (phonon for
English, macOS `say` voice Han for Chinese) and the mouth follows the audio. Long answers and
diffs stay in the terminal; the full reply is folded into the daily note as a callout.

How the pieces connect:

```
mic (browser) → POST /api/utterance → whisper-server → Daily/YYYY-MM-DD.md → tmux send-keys
Claude Code ─ UserPromptSubmit hook → log typed prompts too
            ─ Stop hook → /api/agent-done → 🔊 line → TTS → SSE → avatar speaks
            ─ qmd MCP → searches the whole Obsidian vault (memory)
corrections → agent appends to Stanley/Corrections.md
```

## Live chat mode

Click **LIVE** next to the mic. Stanley listens all the time (voice-activity detection in the
browser), your turn ends after ~0.8 s of silence, and he answers in 1–3 short spoken sentences
from Claude Haiku via `claude -p` (`STANLEY_LLM_MODEL`), not the coding agent. No local LLM runs. Replies stream sentence by sentence. Start talking while he speaks and he stops
mid-sentence (barge-in); the cut-off reply is logged as *(interrupted)*. Use headphones or keep
the browser's echo cancellation on so his voice doesn't interrupt himself. Everything is logged
to the Daily note like normal turns.

## Notes mode (reading / thinking out loud)

**NOTES** listens hands-free and only writes down what you say, no replies. In ⚙︎ → Reading,
set what you're reading (title, link or file path, names/jargon to hear correctly). Each thought
goes to `Stanley/Reading/<title>.md` (timestamped, linked to the day) and to the Daily note, so
later you can open the report with Claude and discuss it with your own notes.

## Chinese voices and reply language

⚙ → **Reply language**: 自动 (answer in the language you spoke), 中文 or EN. It applies to LIVE,
PANEL and the agent's 🔊 line. Speech recognition stays on auto, so you can speak any mix.

Chinese lines are spoken by **Kokoro-82M v1.1-zh** (Apache-2.0, 103 voices, runs on CPU) when it
is installed: `scripts/get-kokoro.sh` (~380 MB in `.models/`, own venv `.venv-kokoro/`). The
server starts it as a sidecar on :8179. Without it, macOS `say` voices are used. A `voice_zh`
is a fallback chain, e.g. `kokoro:zm_033|Han (Premium)`: the first available voice wins.

## Reading a report → one-pager (NOTES)

1. Set what you're reading in ⚙ → 对话 (title + link / file path), or drop a PDF on the page.
   The text is extracted (`pdftotext`, `textutil`) into `Stanley/Reading/_sources/<title>.md`.
2. Read. After each section say one or two sentences of your own judgment; they are logged in
   `Stanley/Reading/<title>.md` as 「我的判断」.
3. **智库补充**: the panel builds on your latest judgments, with the matching report passages; their
   lines are logged in the same note (智库·资本 …). You return to NOTES when they finish.
4. **读完了**: one Haiku call writes `Stanley/Reading/<title> · 一页纸.md`: 这个行业在变什么 /
   对我们的商户或客户意味着什么 / 可以试的一个小想法 / 还要核实的. Your words are quoted; panel
   points are tagged; anything not in your words or the report is marked （待核实）.

## 整理今天 (no PDF needed)

You can't always load the report itself, so read it out loud instead and tell Stanley what you did.
In NOTES, **整理今天** splits the day's talk into topics (one Haiku call): each report you read
(matched to an existing reading note), things you did, and loose ideas. Rename, merge (give two
rows the same title) or drop rows, then **保存到 Obsidian**:

- `Reading/<title> · 口述整理.md`: what you read out loud, organized by section, plus your
  judgments and open questions; one section per day, so a report read over several days adds up.
- Your judgments are added to `Reading/<title>.md`, so **读完了** (one-pager) and **练习** work from it.
- `Daily/<date> 整理.md`: the day's index (今天读的 / 今天做的事 / 想法), linked from the Daily note.

## Pitch practice (练习)

After reading, switch to **练习** and pick who you pitch to: 老板 / 客户 / 面试官 / 投资人
(each with its own avatar and voice, `pitch.py` → `ROLES`).

1. **开始**: the role opens; you pitch for about 60 s (timer turns red past 60 s).
2. The role asks up to 4 pointed follow-up questions, one at a time, grounded in the report and
   your one-pager. It stays in character and doesn't coach.
3. **结束并点评**: one Haiku call writes a coaching card to
   `Stanley/Pitch/<date time> <role> · <title>.md`: 一句话总评 / 先讲结论了吗 / 啰嗦或绕的地方 /
   最有说服力的一句 / 回答追问 / 下次只改一件事 (with a rewrite), plus pitch length and speaking
   rate in the frontmatter, so progress shows over time. It is linked from the reading note and the
   Daily note.

## Panel mode (several personas)

**PANEL** puts several personas on stage, each with their own knowledge base, avatar and
voice. Default: 政界 Policy, 资本 Capital, 学界 Academia (plus 民间 Street and 媒体 Narrative) in `Stanley/Personas/<Name>/`.
`persona.md` = who they are + `look`, `voice_en`, `voice_zh`, `active`; every other note in the
folder is that persona's knowledge (searched with its own qmd collection). One Claude Haiku
call per turn writes the round; personas answer you and each other. Say a name ("让投资人说说")
to choose who speaks; interrupt any time. Copy a folder to add a persona.

## Recordings & practice mode

Daily notes are **text only**. Recordings go to `recordings/` in this repo (gitignored) and
are deleted after 7 days (`STANLEY_REC_DAYS`).

**Practice mode** (⚙︎ on the page, or `./stanley practice on`) keeps recordings in
`Stanley/Practice/audio/` and analyses each turn locally (numpy only, no extra models):
speech rate (syllables/min, 中文字 + English words), pauses (≥0.4 s, ≥1.5 s), filler words
(呃 嗯 那个 就是 um uh like…), and pitch variation (semitones). Results:
`Stanley/Practice/YYYY-MM-DD Speaking.md`, refreshed after every turn.
`./stanley practice report` adds LLM coaching tips (qwen2.5:7b).

## Avatar looks

⚙︎ on the page: Stanley, Stanley · warm, Bot, Orb, Mochi; six accent colours; four
backgrounds. Choices are remembered in the browser. Looks live in `avatar/avatars.js`.

## CLI (no browser)

```bash
./stanley loop                 # Enter to start/stop recording, repeat; Ctrl-C quits
./stanley listen               # one turn
./stanley say "Hello there"     # speak + log as [[Stanley]]
echo "agent reply" | ./stanley log -w Stanley
./stanley transcribe memo.m4a  # log an existing recording
./stanley summarize            # qwen2.5:7b writes summary + [[topic]] links
./stanley today                # path of today's note
```

Tip: `alias stanley=/path/to/stanley/stanley`

## Vault layout (`$STANLEY_VAULT_DIR`)

```
Daily/2026-12-07.md      one note per day: frontmatter (date, participants, prev/next, summary, topics)
Practice/                speaking feedback notes + kept recordings (practice mode only)
Corrections.md           things you corrected the agent on
People/<you>.md, People/Stanley.md
Stanley Index.md         hub (Dataview table if you have the plugin)
```

## Config (env vars)

| var | default |
| --- | --- |
| `STANLEY_VAULT_DIR` | `~/Documents/Stanley Vault` (point it at a folder inside your Obsidian vault) |
| `STANLEY_USER` | `Me` (your name in notes and prompts) |
| `STANLEY_WHISPER_BIN` / `STANLEY_WHISPER_MODEL` | Homebrew `whisper-cli`, `.models/whisper/ggml-large-v3-turbo.bin` |
| `STANLEY_MIC` | `:0` (default input) (list: `ffmpeg -f avfoundation -list_devices true -i ""`) |
| `STANLEY_LANG` | `auto` |
| `STANLEY_TTS_VOICE` | `default` (`ollama show phonon` lists voices) |
| `STANLEY_LLM_MODEL` | `claude-haiku-5-5` (via `claude -p`) |
| `STANLEY_ZH_VOICE` | `Han (Premium)` (macOS `say` voice for Chinese lines) |
| `STANLEY_KEEP_AUDIO` | `1` |
| `STANLEY_PORT` | `7788` (hooks in `agent/claude-settings.json` assume 7788) |

## Roadmap

1. ~~voice → daily markdown in Obsidian~~
2. ~~avatar page (3D head: listening / thinking / speaking, lip-sync to audio)~~
3. ~~agent hookup via tmux + Claude Code hooks~~
4. ~~qmd keyword search over the vault~~ · semantic search needs `qmd embed` (downloads models)
5. wake word / hands-free VAD, nicer avatar model (GLB), Codex hooks
