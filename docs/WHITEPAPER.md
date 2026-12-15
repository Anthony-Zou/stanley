# Stanley: An Open Protocol for Composable AI Personas

**Whitepaper v1.0 · December 2026** · Reference implementation: [Anthony-Zou/stanley](https://github.com/Anthony-Zou/stanley) · How to plug in your own parts: [PLUGINS.md](PLUGINS.md)

**Abstract.** An AI you can talk to needs more than a language model: it needs ears, a voice, a face, a memory and a set of things it is allowed to do. Today each project welds these parts together, so changing the character, the voice or the underlying model means changing the product. We propose an open protocol that splits an AI persona into six replaceable layers (Ears, Brain, Mouth, Face, Memory and Skills) joined by small, documented interfaces and an event stream. A persona is declared in a single plain-text *persona card* that binds a look, a voice, a brain, a memory scope and a set of skills; swapping any one of them is a one-line change, and several cards can share a room as a panel. Memory is a folder of Markdown files on the user's own disk, in which the user's own statements are recorded apart from everything generated around them. The Brain receives no tools by default: capabilities are granted per card, and extension code is never loaded from shared data. Stanley is the reference implementation.

## 1. Introduction

Conversational AI has converged on a common shape: speech in, a model in the middle, speech out, sometimes a character on screen, sometimes a memory. Yet every implementation hard-wires its own choices. A companion app ships one avatar format and one voice vendor; a coding-agent voice plug-in ships one speech engine and one model; a memory tool ships its own database. Users cannot bring the character they like, the voice that suits their language, or the model their employer approves.

The cost of this is lock-in at every layer. A better open speech model, a cheaper local LLM or a new character format cannot be adopted without rebuilding the product around it. And because memory lives inside each product, what a user told one assistant is lost to the next.

We want the opposite properties:

1. **Composability.** Any layer can be replaced without touching the others: a VRoid character with a Kokoro voice on Claude today, the same character with a macOS voice on a local Ollama model tomorrow.
2. **Ownership.** The persona's memory lives in files the user controls, readable without the software that wrote them.
3. **Least privilege.** A persona can talk and remember without being able to act. Every capability beyond that is granted explicitly.
4. **Attribution.** In anything the system writes, the user's own words stay distinguishable from what a model generated.

Sections 2 to 5 define the layers, the persona card and the runtime. Sections 6 to 11 define memory, skills and panels. Sections 12 to 14 cover integrity, networking and trust; parts marked *proposed* are not yet implemented.

## 2. Architecture

A persona is six layers. Four form the live path of a conversation; two sit beneath it and outlast any single conversation.

```mermaid
flowchart TB
    card["Persona card: look, voice, ears, brain, skills, memory"]
    card --> ears & brain & mouth & face
    ears["Ears<br/><sub>whisper.cpp</sub>"] --> brain["Brain<br/><sub>Claude, Ollama, any API</sub>"] --> mouth["Mouth<br/><sub>phonon, Kokoro, macOS</sub>"] --> face["Face<br/><sub>any .vrm character</sub>"]
    ears -- log --> mem[("Memory: Markdown vault on your disk")]
    brain <-- "recall, record" --> mem
    skills["Skills: notes, panel, one-pager, practice, hooks; granted per card"] <--> mem
```

- **Ears** turn the user's speech into text.
- **Brain** turns text and context into a reply. It is the only layer that needs a large model, and it is given nothing but text.
- **Mouth** turns the reply into speech, in a voice chosen per language.
- **Face** renders a character and moves its mouth with the speech.
- **Memory** stores every turn as attributed lines in files the user owns, and returns relevant past lines on request.
- **Skills** are what a persona may do beyond talking: write a brief, convene a panel, coach a rehearsal, call a hook.

The layers communicate only through the interfaces in section 4 and the events in section 5. None of them knows which implementation sits next to it.

## 3. The persona card

A persona is declared in one file, `Personas/<Name>/persona.md`: flat YAML frontmatter that binds each layer, followed by a plain-language description of who the persona is. The folder that holds the card is also the persona's private knowledge and memory.

```yaml
---
type: persona
name: Wealthy                      # stable id
label: Capital                     # shown on screen and in attributed lines
look: "vrm:HairSample_Male.vrm"    # Face
voice_en: Spencer                  # Mouth, English
voice_zh: "kokoro:zm_010|Rocko"    # Mouth, Chinese: first available wins
brain: "claude:haiku"              # Brain            (proposed)
ears: "whisper:large-v3-turbo"     # Ears             (proposed)
skills: [panel, one-pager]         # Skills granted   (proposed)
memory: own                        # own | shared | none (proposed)
active: true
---
# Wealthy · Capital
A capital owner and investor. Reads events through capital flows and asset prices;
notices who quietly benefits and where money moves before the news.
```

The card has four rules:

- **C1, one line per layer.** Changing a character, a voice or a model is editing one value. No layer's setting may live inside another layer's configuration.
- **C2, fallback chains.** A value may list alternatives separated by `|`; the runtime uses the first one available on this machine. A card therefore travels between machines with different voices installed.
- **C3, defaults are safe.** A missing key falls back to the runtime default; a missing `skills` grants conversation only.
- **C4, cards are data.** A card can be shared, versioned and published as part of a *persona pack*. It names resources; it never contains executable code.

The keys `look`, `voice_en`, `voice_zh`, `name`, `label` and `active` are implemented in v0.1, and a voice chain may already name any voice engine (`kokoro:`, `say:`, `openai:`, `cmd:`). The keys `brain`, `ears`, `skills` and `memory` are proposed for v0.2; today the Brain is chosen per installation and per kind of call. Following C4, a card names engines only: endpoints, keys and adapter programs are bound in the user's own configuration, so a shared card cannot redirect the user's words or run code.

## 4. Layer interfaces

Each layer is defined by what it takes in and what it returns, never by who implements it. An implementation conforms if it honours the contract; it may run locally or remotely.

| Layer | Contract | Implementations in Stanley v0.1 | Next |
| --- | --- | --- | --- |
| **Ears** | 16 kHz mono audio in, text out; any language or a mix | [whisper.cpp](https://github.com/ggml-org/whisper.cpp) large-v3-turbo on the device, through its HTTP `/inference` server (URL and model configurable) | Streaming partial transcripts |
| **Brain** | System text and prompt in, reply streamed sentence by sentence out; no tools unless granted | Claude (default), local models through Ollama, any OpenAI-compatible API, or the user's own program (`cmd:`); set per installation and per kind of call | A brain per persona card |
| **Mouth** | Text, voice id and language in, WAV audio out | Ollama phonon, [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh), macOS voices, any OpenAI-compatible speech API, or the user's own program; chosen per language by fallback chain | Phoneme timings for precise lip-sync |
| **Face** | Speak events in (text, audio, state); renders, plays the audio, moves the mouth | Any `.vrm` model through [three-vrm](https://github.com/pixiv/three-vrm) in the browser, bundled or dropped in by the user; the mouth opens with the audio's loudness | Viseme-level lip-sync; Live2D adapter |
| **Memory** | Append-only writes of attributed lines; read and search | Markdown vault (Stanley Vault Format v0.1), searched locally with [qmd](https://github.com/tobi/qmd) | Encrypted sync (section 13) |
| **Skills** | Named capabilities that read memory and emit events | Notes, Panel, One-pager, Practice; external hooks | Skills as installable packages |

The boundaries are deliberately thin. Ears and Mouth exchange plain audio files; the Brain exchanges text; the Face only needs an audio URL and a state. A new engine is therefore an adapter of a few dozen lines, and the rest of the system does not change.

Two layers are not interchangeable with the others by design. **Memory** is the user's, so it is a file format rather than a service. **Skills** decide what a persona may do, so they are granted by the card and the user, never by the Brain itself.

## 5. The turn

A conversation is a sequence of turns, and every turn passes through the layers in the same order. The runtime is a small server on the user's machine that owns this order and broadcasts each step as an event to every connected face (a laptop browser, a phone).

1. **Hear.** The face captures audio (push-to-talk, hands-free voice detection, or continuous listening) and posts it to the runtime.
2. **Transcribe.** Ears return text. The text is written to the day's log in Memory as its own entry, with email addresses and phone numbers redacted, so the user's words are kept even if a later step fails.
3. **Recall.** The runtime assembles context from the persona card, recent memory and local search hits.
4. **Think.** The Brain streams its reply. The runtime cuts the stream into sentences.
5. **Speak.** Each sentence goes to the Mouth as soon as it is complete, and a `speak` event (text, audio URL, state) is broadcast. Faces play it and animate the mouth. Speech starts after the first sentence, not after the whole reply.
6. **Record.** The reply is appended to Memory, attributed to the persona that said it.

**Interruption.** If the user starts speaking while the persona is talking, the runtime cancels the Brain stream and the queued audio, and a new turn begins. A conversation partner that cannot be interrupted does not feel like one.

**Cost accounting.** Every Brain call is logged locally with its token count and cost, so the user can see what each persona costs to run.

## 6. Memory: takes

We define a **take** as a statement the reader said or typed, or explicitly confirmed, about a source they are reading. A take is the only object in the protocol that carries the reader's own words.

A take is serialised as one line in the reading's main note:

```
- **<ts>** · My take: <text> ([[YYYY-MM-DD]])
- **<ts>** · My question: <text> ([[YYYY-MM-DD]])
```

where `<ts>` is `YYYY-MM-DD HH:MM` local time and the link points to the daily log that holds the raw utterance. A *question* is a take whose content is a question the reader raised.

Takes obey three invariants:

- **T1, origin.** No process may write a `My take` or `My question` line unless the reader said, typed or confirmed it.
- **T2, immutability.** No process may rewrite an existing take. Only the reader may edit or delete one, by hand.
- **T3, order.** Lines are appended in the order they were written. Their order is part of the record, even when timestamps disagree.

Every other line in the record is attributed to something that is not the reader: `Panel · <label>` for a persona, quoted source text for the report, `(to verify)` for a claim in neither. The result is a document in which the reader's judgment can be extracted mechanically, by matching a prefix.

## 7. Provenance labelling

The reader's input is speech, and a read-aloud transcript mixes two voices: the author's sentences read out, and the reader's reactions. The protocol separates them sentence by sentence with a classifier that assigns one of four labels.

| Label | Meaning | Becomes |
| --- | --- | --- |
| `SOURCE` | The report's text read aloud, or the reader restating or explaining it | Report content |
| `TAKE` | The reader's own view: a judgment, a link to their own work, a conclusion | A `My take` line |
| `QUESTION` | A question the reader raises | A `My question` line |
| `OTHER` | Transitions, slips, noise | Dropped |

The central rule is asymmetric:

> **Rule L1. When uncertain, label `SOURCE`.** This includes the case where the classifier fails.

The two possible errors have very different costs. A missed take loses one sentence of the reader's thinking; the reader can say it again. A source sentence recorded as a take corrupts every derived object: the panel argues with it, the one-pager quotes it as the reader's conclusion, and the practice session rehearses it. L1 trades recall for precision, because precision is what makes the record trustworthy.

Two further rules close common failure modes. First-person text in the report ("We recommend…") is the author's, so `SOURCE` (L2). A sentence beginning with *So* or *Okay* is not a take by that fact alone (L3). Typed input is the reader's by definition and needs no classification (L4). Sentences may be in any language or a mix (L5).

Speech is transcribed on the reader's machine (whisper.cpp). The classifier is replaceable by any implementation, including a local model, provided it keeps L1.

## 8. The vault

The protocol's state is a **vault**: a folder of Markdown files on the reader's disk. The vault is the API. There is no database, no server and no proprietary format; any editor can read it, and Obsidian renders it as a linked graph.

A vault declares itself with a marker file, `.stanley/vault.json` = `{"format": "stanley-vault", "version": "0.1"}`. Notes that belong to the protocol begin with flat YAML frontmatter whose `type` names the note type; notes without frontmatter belong to the reader and MUST be left alone.

| Note type | Path | Role |
| --- | --- | --- |
| `stanley-daily` | `Daily/YYYY-MM-DD.md` | Raw, append-only log of every utterance of the day |
| `reading` | `Reading/<Title>.md` | The reader's takes and attributed panel lines for one source |
| `reading-source` | `Reading/_sources/<Title>.md` | The source's own text, kept for checking |
| `reading-spoken` | `Reading/<Title> · Spoken notes.md` | What was read aloud, organised per day |
| `one-pager` | `Reading/<Title> · One-pager.md` | The derived brief |
| `persona` / `persona-memory` | `Personas/<Name>/` | A panel seat and what it has said |
| `pitch-practice` | `Pitch/<time> <Role>.md` | A rehearsal with transcript and coaching |

Three design choices matter:

- **Flat frontmatter.** One `key: value` per line, no nesting, so that a ten-line parser in any language can read it. Every type has a JSON Schema; unknown keys MUST be preserved.
- **Derived notes sit beside their source.** A derived note is named `<stem> · <Kind>.md` and links back with `report: "[[<stem>]]"`. A plugin adding a new derivative (flashcards, a digest) follows the same pattern.
- **The raw log is never rewritten.** Every derived object can be regenerated from the daily logs and the source, so a bad derivation is recoverable.

## 9. Skills: the reading loop

A reading moves through four states. Each transition writes files and emits a named event; no state may alter the takes written in an earlier one.

```mermaid
stateDiagram-v2
    direction LR
    Reading: Reading (reading.started, take.added)
    Panel: Panel round (panel.logged)
    OnePager: One-pager (onepager.written)
    Practice: Practice (practice.card)
    Reading --> Panel: ask
    Panel --> Reading: attributed lines
    Reading --> OnePager: Done reading
    OnePager --> Practice: present
    Practice --> Practice: again
```

1. **Reading.** The reader reads aloud. Each labelled sentence is appended to the daily log; takes and questions are appended to the reading note (event `take.added`).
2. **Panel round.** On request, personas respond to the takes added since the last round. Their lines are appended as `Panel · <label>`, and a marker `<!-- discussed <ts> -->` records how far the panel has seen (`panel.logged`).
3. **One-pager.** On *Done reading*, a brief is derived with exactly four sections: *What is changing*, *What it means for us*, *One small idea to try*, *Still to verify*. Reader's words appear in quotes; panel points carry their label; any claim found in neither the takes nor the source is marked `(to verify)` (`onepager.written`).
4. **Practice.** The reader presents the brief to a role (boss, client, interviewer, investor), answers follow-ups and receives a card with one change to make and delivery metrics (`practice.card`).

The loop's guarantee follows from section 2: because derived objects only ever *read* takes, the reader's judgment survives every step unchanged and remains distinguishable from everything generated around it.

## 10. Panels: several personas in one room

Because a persona is just a card and a folder, several can share a conversation. A **panel** is a set of active cards that answer the same question in turn, each with its own face, voice and knowledge, and each attributed by its `label`.

On each round the runtime gives every active persona three inputs: its card description, the last part of its own `memory.md`, and the top hits from searching its own folder. Its knowledge is private to it; one persona cannot read another's folder.

The protocol fixes the panel's social contract, because it determines whether the output is useful:

- Personas help the user understand; they do not debate or challenge the user.
- Each speaks from its own position in society: how the event affects people like it, the hidden incentives, where it is heading.
- They build on each other and stay concrete.
- A fact a persona brings that the source does not contain is marked for checking downstream.

The reference panel has six seats defined by social position, not by debate role: Policy, Capital, Academia at the table, and Worker, Rider, Student on the bench. A **persona pack** is a set of cards shared together (for example a regional fintech panel or a hospital board), installed by copying folders. Packs must not impersonate real, named private people.

## 11. Extending skills

There are two ways to add a capability, and both work without changing the runtime.

**The file contract.** The vault is the API. Any program that reads or writes notes following section 8 is a skill: an Obsidian plug-in, a scheduled script, another voice app. A writer must name its note types `x-<plugin>-<name>`, keep reading notes append-only, and never write or edit a `My take` or `My question` line. Flashcards from takes, a weekly digest of one-pagers, or a dashboard that checks persona predictions against what happened all need nothing more.

**Hook events.** The runtime emits an event each time it writes. A hook is any executable whose file name is the event name, optionally with a suffix (`onepager.written.notion`). It receives one JSON object on standard input and runs in the background; the runtime ignores its output and stops feeding it after 60 seconds.

| Event | Emitted when |
| --- | --- |
| `reading.started` | the user names what they are reading |
| `source.imported` | the source text is extracted into the vault |
| `take.added` | a take or question is appended |
| `panel.logged` | panel lines are appended |
| `spoken-notes.written` | a day's spoken notes are written |
| `onepager.written` | a one-pager is written |
| `day-summary.written` | the day summary is written |
| `practice.card` | a practice card is written |

**Rule H1.** Hooks live in `~/.config/stanley/hooks`, outside the vault. A vault can be synced from another device or shared with another person; it must never be able to run code on the reader's machine. Data travels, code does not.

Planned for v0.2: replacing a built-in step (the classifier, the panel, the one-pager writer, the practice coach) by configuration, and practice roles as persona cards.

## 12. Integrity (proposed)

Invariants T1 to T3 are enforced today by convention: every conforming writer promises not to rewrite takes. When memory is synced between devices or a persona is shared with others, a promise is not enough; a reader of the record needs to verify that the user's lines were not altered.

We propose a hash-chained take log kept beside the vault in `.stanley/takes.log`. Each entry commits to the previous one:

```math
h_i = \mathrm{SHA256}(h_{i-1} \,\|\, ts_i \,\|\, \mathrm{note}_i \,\|\, \mathrm{kind}_i \,\|\, \mathrm{text}_i), \quad h_0 = \mathrm{SHA256}(\text{vault id})
```

- Changing or deleting any past take changes every later hash, so tampering is detectable by recomputing the chain.
- The user may still edit a take by hand, as T2 allows; the edit is then appended as a new entry that references the old one, so history is kept rather than overwritten.
- A daily head hash can be signed with a key held on the user's device, making a day's record attributable to that device.

No blockchain, token or global ledger is needed. The adversary is a careless plug-in or a tampered copy, not a double-spender, and a local chain with an optional signature is sufficient. A user who wants a public timestamp can publish a day's head hash anywhere; the hash reveals nothing about the content.

## 13. Network layers

The user's computer is the persona's body and memory; every other device is a face and a pair of ears that talks to it. Each layer outward receives strictly less than the one inside it.

```mermaid
flowchart LR
    mac["Your Mac<br/><sub>runtime, cards, Ears, Mouth, Memory, hooks</sub>"]
    mac <--> prov["Model provider<br/><sub>reply text only, no tools</sub>"]
    mac <--> srv["Your own server<br/><sub>tunnel, password, access log</sub>"] <--> phone["Phone<br/><sub>a face and a microphone</sub>"]
    mac <-.-> relay["Relay (proposed)<br/><sub>ciphertext only</sub>"] <-.-> dev["Your other devices"]
    mac -.-> pub["Public persona card (proposed)"] -.-> others["Other people"]
```

| Layer | What crosses it | Status |
| --- | --- | --- |
| **Private** | Nothing. Raw audio, the vault and hooks stay on the machine. | Implemented |
| **Brain** | The text needed for one reply, with no tools attached. A local Brain removes this crossing entirely. | Implemented |
| **Phone** | Audio and speak events, through an SSH tunnel to a server the user owns, behind a password, with an access log. | Implemented |
| **Sync** | Cards, memory summaries and takes, end-to-end encrypted; the relay stores ciphertext and cannot read it. | Proposed |
| **Connect** | A public persona card: a face, a voice and the fields the user marks public, so others can talk to the persona. | Proposed |

Sync uses the integrity chain of section 12, so a device can verify that the takes it receives were not changed in transit or by the relay.

## 14. Trust and threat model

The protocol assumes the user's machine is trusted and everything else is not: models, plug-ins, shared vaults, persona packs and networks.

| Threat | Defence |
| --- | --- |
| A model is manipulated by text it reads (prompt injection from a report) | The Brain has no tools: no shell, no file access, no MCP servers. The worst outcome is a bad sentence, which is attributed to the persona and never to the user. |
| A model's words are later mistaken for the user's | Invariants T1 to T3 and labelling rule L1: only the user's own sentences become takes. |
| A shared vault or persona pack carries malicious code | Cards and vaults are data only (C4). Hooks are loaded only from a folder outside the vault (H1). |
| A plug-in rewrites the user's takes | The file contract forbids it; the integrity chain detects it (section 12, proposed). |
| Personal data leaks into notes or prompts | Email addresses and phone numbers are redacted before writing; audio is deleted after 7 days unless the user keeps it for practice. |
| A remote face is reached by a stranger | Phone access goes through the user's own server, behind a password, with an access log. |
| Cost runs away | Every Brain call is logged locally with its cost. |

Capabilities beyond conversation are opt-in, per card. A persona granted a skill can only do what that skill does, and every skill's output is written to Memory under the persona's label, so the user can always see who did what.

## 15. Versioning and governance

The specification is versioned independently of the reference implementation. A vault declares its format version in `.stanley/vault.json`; readers must ignore unknown note types, keys and folders, and should refuse a major version they do not support. Minor versions only add.

The specification, its JSON Schemas and a conformance checker (`tools/check_vault.py`) are published under the MIT licence in the reference repository. Where the reference implementation still differs from the specification, the difference is listed in a public conformance document rather than hidden. Changes are proposed as pull requests against the specification, with an example vault and a test.

## 16. Conclusion

We have proposed a protocol for AI personas in which the face, the voice, the ears, the brain, the memory and the skills are separate, replaceable parts joined by small contracts. A persona is a card of a dozen lines; changing its character, voice or model is a one-line edit, and several cards make a panel. The persona's memory is a folder of plain files that belongs to the user, in which the user's own words are kept apart from everything generated around them, and that no model can act on unless a skill is granted. The parts already exist as open-source components; what was missing was the agreement on how they fit together.

## References

1. Stanley reference implementation and Stanley Vault Format v0.1: [github.com/Anthony-Zou/stanley](https://github.com/Anthony-Zou/stanley)
2. whisper.cpp, on-device speech recognition: [github.com/ggml-org/whisper.cpp](https://github.com/ggml-org/whisper.cpp)
3. three-vrm, VRM avatars in the browser: [github.com/pixiv/three-vrm](https://github.com/pixiv/three-vrm)
4. Kokoro-82M text-to-speech: [huggingface.co/hexgrad/Kokoro-82M-v1.1-zh](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh)
5. qmd, local Markdown search: [github.com/tobi/qmd](https://github.com/tobi/qmd)
6. Ollama: [ollama.com](https://ollama.com)
7. S. Bradner, Key words for use in RFCs to indicate requirement levels, RFC 2119, 1997: [rfc-editor.org/rfc/rfc2119](https://www.rfc-editor.org/rfc/rfc2119)
