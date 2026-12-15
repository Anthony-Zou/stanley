# Bring your own character, voice and AI

Stanley is built from parts you can swap: a **character** (the face), **voices** (the mouth) and an
**AI** (the brain). Each is a short setting. This page shows how to plug in your own; the design
behind it is in the [whitepaper](WHITEPAPER.md).

| Part | Where you set it | Built in | Bring your own |
|---|---|---|---|
| Character | Settings → Character, or `look:` in a persona card | the bundled VRoid samples | any `.vrm` file |
| Voice | Settings → Voice, `voice_en` / `voice_zh` in a persona card, or `STANLEY_TTS_VOICE` | phonon, Kokoro, macOS | any OpenAI-compatible speech API, or your own program |
| AI | `STANLEY_BRAIN` in `.env` | Claude (Haiku) | Ollama, any OpenAI-compatible API, or your own program |

Put settings in `.env` next to `up.sh` (one `VAR=value` per line) and restart with `./down.sh && ./up.sh`.

## Your own character

Drop a `.vrm` file on Stanley's page. It is saved to `~/.config/stanley/characters/` and stays in
the character list. You can also copy files into that folder yourself. Free characters: make one in
[VRoid Studio](https://vroid.com/en/studio) or download one from [VRoid Hub](https://hub.vroid.com)
(check that its licence allows your use).

To give a panel member your character, use the file name in its persona card:

```yaml
look: "vrm:My Character.vrm"
```

Set `STANLEY_CHARACTERS_DIR` to keep characters somewhere else.

## Your own voice

A voice setting is a **chain**: names separated by `|`, and the first one that works on this machine
is used. Each name may start with the engine that speaks it:

| Write | Engine |
|---|---|
| `Spencer` or `phonon:Spencer` | Ollama phonon (English and European languages) |
| `kokoro:zf_046`, `kokoro:af_heart` | Kokoro (run `scripts/get-kokoro.sh` first) |
| `Tingting` or `say:Tingting` | macOS voices (a bare name in a Chinese chain) |
| `openai:alloy` | any OpenAI-compatible `/audio/speech` API |
| `cmd:my-voice` or `cmd:my-voice/alice` | your own program (below); the part after `/` is passed as the voice |

Example persona card:

```yaml
voice_en: "openai:nova|Spencer"
voice_zh: "kokoro:zf_046|Tingting"
```

For `openai:` voices set, in `.env`:

```bash
STANLEY_OPENAI_TTS_BASE=https://api.openai.com/v1   # or a local server that speaks the same API
STANLEY_OPENAI_TTS_MODEL=gpt-4o-mini-tts
STANLEY_OPENAI_KEY=sk-...
```

## Your own AI

`STANLEY_BRAIN` picks who writes every reply, one-pager and panel round:

| Write | AI |
|---|---|
| `claude:claude-haiku-5-5` (default) | Claude through the Claude Code CLI |
| `ollama:qwen3:8b` | a local model through Ollama: replies never leave your Mac |
| `openai:gpt-5-mini` | any OpenAI-compatible chat API: OpenAI, OpenRouter, LM Studio, vLLM, a company gateway |
| `cmd:my-brain` | your own program (below) |

```bash
STANLEY_BRAIN=ollama:qwen3:8b
STANLEY_BRAIN_PANEL=claude:claude-sonnet-5-5   # a different AI for one kind of call
```

The kinds are `live` (talking to Stanley), `panel`, `classify` (labelling what you read aloud),
`reading` (the one-pager), `topics` (Sort my day and spoken notes), `practice`, `pitch`, `summary` and `persona-memory`. For `openai:` set
`STANLEY_OPENAI_BASE` (default `https://api.openai.com/v1`) and `STANLEY_OPENAI_KEY`.

Whatever AI you pick, it only ever receives text: no tools, no files, no shell. Cost is shown on
the page for Claude calls; other AIs are logged with their token counts.

Small local models are fine for talking, but they follow the reading loop's formats (sentence labels,
the four-section one-pager, the panel's `[Name]` lines) less reliably. A common setup is a local model
for `live` and Claude for the rest.

## Your own program (`cmd:` adapters)

Anything Stanley does not support yet can be a small program in `~/.config/stanley/adapters/`
(`STANLEY_ADAPTERS_DIR`), in any language. Make it executable and name it in a setting as
`cmd:<file name>`.

**A brain** gets one JSON object on stdin and prints the reply on stdout. Flush as you go: each
sentence is spoken as soon as it is complete.

```json
{"system": "You are Stanley...", "prompt": "Conversation so far: ...", "kind": "live"}
```

**A voice** gets one JSON object on stdin and writes audio (WAV, or anything ffmpeg reads) to stdout.
Exit non-zero to let the next voice in the chain try.

```json
{"text": "Hello there.", "voice": "alice", "lang": "en"}
```

Working examples: [examples/adapters/echo-brain](../examples/adapters/echo-brain) and
[examples/adapters/espeak-voice](../examples/adapters/espeak-voice).

## Safety rules

- **Settings name, `.env` binds.** A persona card or the page can choose an engine and a voice,
  but only your `.env` can set a URL, an API key or a program. A shared persona pack cannot send
  your words to a new server.
- **Programs only from the adapters folder.** `cmd:` takes a bare file name from
  `~/.config/stanley/adapters/`; paths are refused. Like hooks, adapters live outside the vault, so
  a synced or shared vault can never run code on your Mac.
- **The AI gets text only**, whichever one you choose.
