# The Spoken Mind

**Stanley whitepaper · v1.0 · December 2026**

*A whitepaper on Stanley, the local-first digital twin that turns what professionals think while reading into notes, briefs and rehearsed pitches.*

## Executive summary

Stanley turns spoken thinking into owned, reusable knowledge. A professional reads a report, talks through it out loud with a 3D character, and Stanley keeps their own judgments apart from the source, then writes a one-page brief into their Obsidian vault.

- **The problem.** Analysts, consultants, founders and investors read dense material every week, but their best reactions happen out loud or in their heads and are lost within days.
- **The product.** One loop: read aloud, capture your takes, test them against a panel of perspectives, get a one-pager, then practise presenting it. Speech recognition, voices and memory run on the user's Mac; only the text needed for a reply goes to Claude, with no tools attached.
- **Why now.** On-device speech models (whisper.cpp large-v3-turbo) and local voices are now good enough for bilingual English and Chinese speech on a laptop, while consumer AI companions have shown that people will talk to a character daily.
- **Positioning.** Not an AI girlfriend and not a coding agent. Stanley is a thinking partner for people whose job is to read, judge and present.
- **Model.** Open-source core (MIT) for distribution and trust, an open vault format for an ecosystem, and paid layers on top: premium panels, encrypted sync and team workspaces.

Status as of this paper: v0.1 released for macOS on Apple Silicon, signed and notarized, with the Stanley Vault Format v0.1 published as an open spec.

## The problem: reading is work, but the thinking is not kept

Knowledge workers are paid for judgment, yet the tools around reading only keep the source. Highlights and summaries record what the author said, not what the reader concluded.

Three gaps show up in practice:

1. **Lost judgment.** The most valuable output of reading a market report is the reader's own take: what matters, what is doubtful, what to do. It is usually spoken to a colleague or thought in passing, and it is gone by the next meeting.
2. **Source and opinion blur together.** AI summaries mix the document's claims with the model's paraphrase. A reader who later reuses the notes cannot tell which line was theirs, which was the author's, and which was never verified.
3. **Reading does not turn into presenting.** Professionals read in order to brief a boss, a client, an investment committee or an interviewer. Very few tools connect the reading to the rehearsal.

General chat assistants answer questions well, but they are built to talk, not to listen and keep the user's own words. Note-taking apps keep words, but they need typing, which interrupts reading.

## The insight: think out loud, keep what is yours

People think faster out loud than they type, and they think better with someone listening. Stanley is built on that habit instead of fighting it.

Three design principles follow:

- **Listen first, talk second.** In Notes mode Stanley only listens and writes. The user can read a report aloud and add takes in the same breath, hands-free.
- **Label the user's judgment.** Every captured line is classified as Source, Take, Question or Other. Takes are marked as the user's own, and claims that were not checked are flagged as unverified.
- **A face makes it a habit.** A character with a voice and lip-sync turns a solitary chore into a conversation. The same mechanic that keeps people coming back to AI companions is pointed at a professional outcome: a better brief.

## The product: Stanley and the Spoken Reading Loop

Stanley packages one workflow, the Spoken Reading Loop, behind a 3D character the user talks to. Each step writes plain markdown into the user's own vault, so the output outlives the app.

```mermaid
flowchart LR
    A["Read aloud<br/><sub>Notes mode, hands-free</sub>"] --> B["Capture takes<br/><sub>yours vs source, unverified flagged</sub>"]
    B --> C["Ask the panel<br/><sub>five perspectives</sub>"] --> D["One-pager<br/><sub>Done reading writes the brief</sub>"] --> E["Practise<br/><sub>pitch, follow-ups, coaching card</sub>"]
    A & B & C & D & E --> V[("Obsidian vault<br/><sub>plain markdown, open format</sub>")]
```

The capture step is the core: it separates what the user thinks from what the document says.

| Mode | What the user does | What they get |
| --- | --- | --- |
| Notes | Reads and talks, hands-free | Tagged notes, a day summary, a one-pager on Done reading |
| Stanley | Talks with the character, interrupts any time | A thinking partner that remembers past notes |
| Panel | Asks one question | Policy, Capital, Academia, Worker and Student views, plus any persona the user adds |
| Practice | Pitches to a boss, client, interviewer or investor | Follow-up questions and a coaching card on pace, pauses and filler words |

The character is any VRM model, from the bundled samples, VRoid Studio or VRoid Hub, with lip-sync in the browser. English, Chinese and mixed speech are all supported.

## Architecture, privacy and trust

Listening, speaking and memory run on the user's Mac; only the text Stanley needs to answer leaves it. Stanley is described as local-first, not fully local, because replies come from Claude.

| Layer | Technology | Where it runs |
| --- | --- | --- |
| Speech to text | [whisper.cpp](https://github.com/ggml-org/whisper.cpp) large-v3-turbo, English, Chinese and mixed | On the Mac |
| Voice | Ollama phonon, [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh), macOS voices | On the Mac |
| Face | [three-vrm](https://github.com/pixiv/three-vrm) character with lip-sync | In the local browser |
| Memory and search | Obsidian vault in plain markdown, searched with [qmd](https://github.com/tobi/qmd) | On the Mac |
| Replies and one-pagers | Claude through `claude -p` with no tools | Anthropic API, text only |

Trust commitments that buyers and IT teams can check:

- **No tools for the model.** Claude gets no shell, no file access and no MCP servers. Nothing the user says is typed into a terminal.
- **Audio retention.** Recordings are deleted after 7 days, except in Practice mode where the user keeps them for coaching.
- **No lock-in.** Notes are markdown in a folder the user picks. Uninstalling Stanley leaves every note readable.
- **Cost visibility.** Every Claude call and its cost is logged locally and shown on the page.
- **Remote access on the user's terms.** Phone access goes through a server the user owns, behind a password, with an access log.
- **Open source.** MIT licence, signed and notarized by Apple, so anyone can audit what runs.

## Market, competition and positioning

The parts Stanley uses (a 3D character, local voice, markdown memory) already exist in other projects; the reading-to-presenting loop does not. Stanley competes on the workflow, not on the stack.

| Category | Examples (GitHub stars, approximate, Dec 2026) | What they optimise for | Gap Stanley fills |
| --- | --- | --- | --- |
| AI companions with avatars | [moeru-ai/airi](https://github.com/moeru-ai/airi) (\~52k), [Open-LLM-VTuber](https://github.com/Open-LLM-VTuber/Open-LLM-VTuber) (\~15k), Meta Muse | Company, entertainment, emotional connection | A professional outcome: notes, briefs, pitches |
| Voice for coding agents | [heardlabs/heard](https://github.com/heardlabs/heard) (\~2.3k), [mbailey/voicemode](https://github.com/mbailey/voicemode) (\~1.5k), [jaredrhod/fullstack-agent](https://github.com/jaredrhod/fullstack-agent) (\~1.3k) | Talking to Claude Code or Codex while coding | Built for reading and judgment; never drives a terminal |
| Second-brain memory | [obsidian-second-brain](https://github.com/eugeniughelbur/obsidian-second-brain) (\~5.7k) | Storing and retrieving notes | Captures spoken takes and keeps them apart from the source |
| Cloud memory devices | Limitless / Rewind (bought by Meta, shut down Dec 2025) | Recording everything | Local-first audio, user-owned files, no shutdown risk |

**Who it is for.** People whose job is to read, judge and present: analysts, consultants, product and strategy leads, founders preparing investor meetings, students preparing interviews, and bilingual professionals who think in English and Chinese.

**Positioning statement.** For professionals who read to decide, Stanley is the thinking partner that listens while you read, keeps your judgment apart from the source, and gets you ready to present it. Unlike AI companions, it produces work. Unlike note apps, it needs no typing.

**Category to avoid.** Generic AI companion or AI girlfriend. That market is crowded and fragile: Character.AI filed for Chapter 11 in October 2026.

## Business model and go-to-market

The core stays free and open source to win trust and distribution; revenue comes from layers that cost money to run or save teams time. The tiers below are a proposal, not current pricing.

| Tier | Who | What is included | How it earns |
| --- | --- | --- | --- |
| Open core | Individuals, developers | The full Spoken Reading Loop, any VRM character, local voice and memory; user brings their own Claude plan | Free (MIT); drives adoption and contributions |
| Pro | Heavy individual users | Premium persona packs (industry panels such as banking, retail, policy), advanced practice scenarios, encrypted sync across devices | Monthly subscription |
| Team | Research, strategy and sales teams | Shared persona packs and one-pager templates, admin controls, private deployment | Per-seat licence |
| Ecosystem | Plugin and persona authors | Building on the open Stanley Vault Format | Marketplace share, later |

Go-to-market runs in three steps:

1. **Developer launch.** Show HN, r/ClaudeAI, r/ObsidianMD and Chinese communities (V2EX, Xiaohongshu) with the demo GIF. Goal: stars, contributors and first persona packs.
2. **Professional wedge.** Content that shows the loop on real public reports (a market outlook read aloud into a one-pager in ten minutes), aimed at analysts, consultants and MBA or master's students.
3. **Teams.** Pilots with small research and strategy teams that already use Obsidian or markdown, where shared panels and templates are worth paying for.

The moat is the habit and the format: a user's vault of tagged takes grows more valuable every week, and an open format lets others build on it without needing Stanley's permission.

## Roadmap and open standard

Stanley grows outward from the user's own computer: the Mac is the brain and the memory, other devices are a face and a pair of ears.

| Layer | What it adds | Status |
|---|---|---|
| **Private** | Notes, audio and vault never leave the Mac | Today |
| **Phone** | The same character via a server the user owns | Today |
| **Sync** | Persona and takes across devices, end-to-end encrypted | Planned |
| **Connect** | An opt-in public persona others can talk to | Planned |

**The Stanley Vault Format v0.1** is published as an open spec in the repository (`docs/spec`). It defines:

- note types and the line grammar for Source, Take, Question and Other;
- persona packs, so anyone can ship a panel for their industry;
- plugin hooks on 8 events of the loop, so other tools can react to a new take or a finished one-pager;
- a conformance checker (`tools/check_vault.py`) that validates any vault.

An open format matters commercially: it lowers the switching fear for users, invites persona and plugin authors, and makes Stanley the reference implementation of a method rather than one more app.

## Risks and mitigations

| Risk | Why it matters | Mitigation |
| --- | --- | --- |
| Platform reach | macOS on Apple Silicon only today | Browser front end already runs on phones; Windows and Linux after the vault format settles |
| Model dependency | Replies rely on Claude and the user's own plan | Replies are text only and swappable; an Ollama backend for fully local replies is an open issue |
| "Just assembled tech" | Each component is open source | The moat is the loop, the open format and the user's growing vault, not any single model |
| Companion stigma | A 3D character can read as a toy | Lead with the one-pager and the brief; the character is the interface, not the product |
| Data sensitivity | Users read confidential reports | Audio and notes stay local; no tools for the model; a clear list of what leaves the machine |

## Conclusion

Professionals already think out loud while they read; nothing keeps that thinking. Stanley keeps it, labels it, tests it against other perspectives and gets the user ready to present it, while the files stay theirs.

The next milestones are a public launch to developers, persona packs for specific industries, and encrypted sync. Code, download and spec: [github.com/Anthony-Zou/stanley](https://github.com/Anthony-Zou/stanley).

## Sources

- Stanley repository, README and docs/spec: [github.com/Anthony-Zou/stanley](https://github.com/Anthony-Zou/stanley)
- [whisper.cpp](https://github.com/ggml-org/whisper.cpp), [three-vrm](https://github.com/pixiv/three-vrm), [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh), [qmd](https://github.com/tobi/qmd)
- Competitor star counts: GitHub, checked 14 Dec 2026, rounded
