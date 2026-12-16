# Stanley user guide

Full feature reference. For the overview and install, see the [README](../README.md).

**Core: voice → Obsidian.** Record your voice, transcribe locally with whisper.cpp
(`ggml-large-v3-turbo`, handles English, Chinese and mixed speech), and append every turn to a daily
markdown note in the Obsidian vault, with frontmatter and `[[wiki links]]`.
Stanley talks back through Ollama's `phonon` TTS. Speech and memory stay on your Mac.

## Install from source

```bash
git clone https://github.com/Anthony-Zou/stanley.git ~/Stanley && cd ~/Stanley && ./install.sh
```

To use Ollama or another provider without installing Claude Code, clone the repository first, copy [`.env.example`](../.env.example) to `.env`, and set `STANLEY_BRAIN` before running `./install.sh`. A Claude override such as `STANLEY_BRAIN_PANEL=claude:claude-sonnet-5-5` still enables the Claude Code installation step.

The installer reuses Node.js 22 or newer with working npm, and Python 3.12 when creating a virtual environment. Homebrew provides these dependencies when a compatible setup is unavailable.

The one-line installer (`get.sh`) does the same and adds Stanley.app to `~/Applications`; add
`--all` for natural Chinese voices (Kokoro). Set `STANLEY_VAULT_DIR` to a folder inside your
Obsidian vault if you don't want the default `~/Documents/Stanley Vault`.

Building the app yourself (`scripts/build-app.sh --dmg`) signs and notarizes it only if you have a
Developer ID certificate and a `notarytool` profile; otherwise macOS asks you to allow it once under
**System Settings → Privacy & Security → Open Anyway**.

## Start

```bash
./up.sh
./down.sh
```

`up.sh` runs `server.py` in tmux session `stanley` (avatar page on http://localhost:7788,
whisper-server kept warm on :8178). The browser opens automatically.

Stanley is a digital twin only: it listens, takes notes and talks. Nothing you say is typed into a
terminal, and Stanley's own replies come from `claude -p` with no tools, no MCP servers and no
settings or hooks from disk.

How the pieces connect:

```
mic (browser) → POST /api/live or /api/note → whisper-server → Daily/YYYY-MM-DD.md
live / panel  → claude -p (no tools) → reply → TTS → SSE → avatar speaks
```

## Live chat mode

Pick the **Stanley** tab and turn on **Hands-free**. Stanley listens all the time (voice-activity detection in the
browser), your turn ends after ~0.8 s of silence, and he answers in 1–3 short spoken sentences
from Claude Haiku via `claude -p` (`STANLEY_LLM_MODEL`) by default, with no tools. Set `STANLEY_BRAIN` to use a local model through Ollama, any OpenAI-compatible API or your own program instead ([PLUGINS.md](PLUGINS.md)). Replies stream sentence by sentence. Start talking while he speaks and he stops
mid-sentence (barge-in); the cut-off reply is logged as *(interrupted)*. Use headphones or keep
the browser's echo cancellation on so his voice doesn't interrupt himself. Everything is logged
to the Daily note like normal turns.

## Notes mode (reading / thinking out loud)

**Notes** listens hands-free and only writes down what you say, no replies. In ⚙ → Chat,
set what you're reading (title, link or file path, names/jargon to hear correctly). Each thought
goes to `Stanley/Reading/<title>.md` (timestamped, linked to the day) and to the Daily note, so
later you can open the report with Claude and discuss it with your own notes.

The **Live** switch next to the text box keeps Notes listening hands-free: just talk, and each
3-second pause ends a note. Tap **Live** again to stop. On a phone the screen is kept awake while
Live is on (a locked screen stops the microphone).

## Reply language and Chinese voices

⚙ → **Reply language**: Auto (answer in the language you spoke), Chinese or EN. It applies to chat,
the panel, notes and practice. Speech recognition stays on auto, so you can speak any mix.

Chinese lines are spoken by **Kokoro-82M v1.1-zh** (Apache-2.0, 103 voices, runs on CPU) when it
is installed: `scripts/get-kokoro.sh` (~380 MB in `.models/`, own venv `.venv-kokoro/`). The
server starts it as a sidecar on :8179. Without it, macOS `say` voices are used. A `voice_zh`
is a fallback chain, e.g. `kokoro:zm_033|Han (Premium)`: the first available voice wins.

## Reading a report → one-pager (Notes)

1. Set what you're reading in ⚙ → Chat (title + link / file path), or drop a PDF on the page.
   The text is extracted (`pdftotext`, `textutil`) into `Stanley/Reading/_sources/<title>.md`.
2. Read. After each section say one or two sentences of your own take. A classifier keeps your
   own remarks apart from the report read out loud; they are logged in `Stanley/Reading/<title>.md`
   as "My take" / "My question".
3. **Ask the panel**: the panel builds on your latest takes, with the matching report passages;
   their lines are logged in the same note (`Panel · Capital` …). You return to Notes when they finish.
4. **Done reading**: one Haiku call writes `Stanley/Reading/<title> · One-pager.md`: What is changing
   in this industry / What it means for our customers or business / One small idea to try / Still to
   verify. Your words are quoted, panel points are tagged, and anything that is neither in your words
   nor the report is marked "(to verify)".

## Sort my day (no PDF needed)

You can't always load the report itself, so read it out loud instead and tell Stanley what you did.
In Notes, **Sort my day** splits the day's talk into topics (one Haiku call): each report you read
(matched to an existing reading note), things you did, and loose ideas. Rename, merge (give two
rows the same title) or skip rows, then **Write reports**:

- `Reading/<title> · Spoken notes.md`: what you read out loud, organized by section, plus your
  takes and open questions; one section per day, so a report read over several days adds up.
- Your takes are added to `Reading/<title>.md`, so **Done reading** and **Practice** work from it.
- `Daily/<date> Day summary.md`: the day's index (Read today / Did today / Ideas), linked from the Daily note.

**New report** marks where a new report starts, so everything said after it belongs to that report.

## Pitch practice

After reading, switch to **Practice** and pick who you pitch to: Boss / Client / Interviewer /
Investor (each with its own character and voice, `pitch.py` → `ROLES`).

1. **Start**: the role opens; you pitch for about 60 s (the timer turns red past 60 s).
2. The role asks up to 4 pointed follow-up questions, one at a time, grounded in the report and
   your one-pager. It stays in character and doesn't coach.
3. **End and review**: one Haiku call writes a coaching card to
   `Stanley/Pitch/<date time> <role> · <title>.md`: In one line / Did you lead with the conclusion? /
   Where you rambled / Your most convincing line / Handling the questions / Change one thing next time
   (with a rewrite), plus pitch length and speaking rate in the frontmatter, so progress shows over
   time. It is linked from the reading note and the Daily note.

## Panel mode (several personas)

**Panel** puts several personas on stage, each with their own knowledge folder, character and
voice. Defaults in `Stanley/Personas/<Name>/`: Policy, Capital and Academia (active), plus Worker,
Rider and Student (off until you switch them on in ⚙ → Panel).
`persona.md` = who they are + `look`, `voice_en`, `voice_zh`, `active`; every other note in the
folder is that persona's knowledge (searched with its own qmd collection). One Claude Haiku
call per turn writes the round; personas answer you and each other. Say a name ("let Capital
answer") to choose who speaks; interrupt any time. Copy a folder to add a persona.

## Recordings & practice mode

Daily notes are **text only**. Recordings go to `recordings/` in this repo (gitignored) and
are deleted after 7 days (`STANLEY_REC_DAYS`).

**Practice mode** (⚙︎ on the page, or `./stanley practice on`) keeps recordings in
`Stanley/Practice/audio/` and analyses each turn locally (numpy only, no extra models):
speech rate (syllables/min, Chinese characters + English words), pauses (≥0.4 s, ≥1.5 s), filler words
(um, uh, like… and the Chinese ones), and pitch variation (semitones). Results:
`Stanley/Practice/YYYY-MM-DD Speaking.md`, refreshed after every turn.
`./stanley practice report` adds LLM coaching tips.

## Avatar looks

⚙ → Look: Stanley, Stanley · warm, Bot, Orb, Mochi and every `.vrm` in `avatar/models/`; six
accent colours; four backgrounds. Accent and background are remembered in the browser; the
character you pick is also kept by the server (`.state/look`), so your phone shows the same one.
Looks live in `avatar/avatars.js`.

## Interface (`.state/ui.json`)

Optional personal choices, read when the page opens. Every key can be left out:

```json
{
  "hide_modes": ["pitch"],
  "hide_looks": ["stanley", "stanley_warm", "bot", "orb"],
  "default_look": "vrm:Seed-san.vrm",
  "look_names": { "vrm:Seed-san.vrm": "Lily" }
}
```

`hide_modes` takes tab ids (`stanley`, `panel`, `notes`, `pitch` = Practice);
the page then opens in the first tab left. `default_look` is used until you pick a character;
`look_names` only changes the label in ⚙ → Look.

## Phone access

[docs/phone-tunnel.md](phone-tunnel.md): reach Stanley on your Mac from your phone through a server
of your own (ssh reverse tunnel, no third-party service), behind a password.
Who came in through it, you or bots, is in ⚙ → Access on the Mac and `scripts/access-log.sh`.

## CLI (no browser)

```bash
./stanley loop                 # Enter to start/stop recording, repeat; Ctrl-C quits
./stanley listen               # one turn
./stanley say "Hello there"     # speak + log as [[Stanley]]
echo "Stanley's reply" | ./stanley log -w Stanley
./stanley transcribe memo.m4a  # log an existing recording
./stanley summarize            # writes a summary + [[topic]] links
./stanley today                # path of today's note
```

Tip: `alias stanley=/path/to/stanley/stanley`

## Vault layout (`$STANLEY_VAULT_DIR`)

```
Daily/2026-12-07.md      one note per day: frontmatter (date, participants, prev/next, summary, topics)
Practice/                speaking feedback notes + kept recordings (practice mode only)
Corrections.md           things you corrected Stanley on
People/<you>.md, People/Stanley.md
Stanley Index.md         hub (Dataview table if you have the plugin)
Reading/, Personas/, Pitch/   readings, panel personas, practice cards
```

The full layout, note types and line grammar are an open spec: [docs/spec](spec/README.md).

## Plugins (hooks)

Put an executable in `~/.config/stanley/hooks/` named after an event (`onepager.written`,
`take.added`, `panel.logged`, …, or `<event>.<anything>`) and Stanley runs it with the event as JSON on
stdin whenever it writes that note. See [docs/spec/v0.1/plugins.md](spec/v0.1/plugins.md) and the
example `docs/spec/v0.1/examples/hooks/onepager.written.copy-to-folder`.

## Config (env vars)

Copy [`.env.example`](../.env.example) to `.env` next to `up.sh`, then uncomment and edit the settings you want to change. Stanley uses its defaults for omitted settings. Git ignores `.env`.

| var | default |
| --- | --- |
| `STANLEY_VAULT_DIR` | `~/Documents/Stanley Vault` (point it at a folder inside your Obsidian vault) |
| `STANLEY_USER` | `Me` (your name in notes and prompts) |
| `STANLEY_WHISPER_BIN` / `STANLEY_WHISPER_MODEL` | Homebrew `whisper-cli`, `.models/whisper/ggml-large-v3-turbo.bin` |
| `STANLEY_MIC` | `:0` (default input) (list: `ffmpeg -f avfoundation -list_devices true -i ""`) |
| `STANLEY_LANG` | `auto` |
| `STANLEY_TTS_VOICE` | `default` (`ollama show phonon` lists voices); may be a voice chain such as `openai:nova\|default` |
| `STANLEY_LLM_MODEL` | `claude-haiku-5-5` (via `claude -p`) |
| `STANLEY_BRAIN` | the AI for every reply: `claude:<model>` (default), `ollama:<model>`, `openai:<model>`, `cmd:<name>`; `STANLEY_BRAIN_<KIND>` for one kind ([PLUGINS.md](PLUGINS.md)) |
| `STANLEY_OPENAI_BASE`, `STANLEY_OPENAI_KEY` | endpoint and key for `openai:` brains and voices (`STANLEY_OPENAI_TTS_BASE`, `STANLEY_OPENAI_TTS_MODEL` for voices) |
| `STANLEY_ADAPTERS_DIR` | `~/.config/stanley/adapters` (your own `cmd:` brain and voice programs) |
| `STANLEY_CHARACTERS_DIR` | `~/.config/stanley/characters` (your own `.vrm` characters) |
| `STANLEY_ZH_VOICE` | `Han (Premium)` (macOS `say` voice for Chinese lines when Kokoro is not installed) |
| `STANLEY_KEEP_AUDIO` | `1` |
| `STANLEY_HOOKS_DIR` | `~/.config/stanley/hooks` (plugin hooks; kept outside the vault on purpose) |
| `STANLEY_PORT` | `7788` |
| `STANLEY_PASSWORD` | unset; else `.state/password`. With a password, the phone port is opened (login required there) |
| `STANLEY_REMOTE_PORT` | `7789` (the login-only port the phone tunnel lands on) |

## Roadmap

1. ~~voice → daily markdown in Obsidian~~
2. ~~avatar page (3D head: listening / thinking / speaking, lip-sync to audio)~~
3. ~~agent hookup via tmux + Claude Code hooks~~ (removed: Stanley is a digital twin, not an agent front end)
4. ~~qmd keyword search over the vault~~ · semantic search needs `qmd embed` (downloads models)
5. wake word / hands-free VAD, nicer avatar model (GLB)
