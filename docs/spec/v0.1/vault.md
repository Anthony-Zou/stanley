# Vault layout and note types (v0.1)

A Stanley vault is a folder of Markdown notes. Notes that belong to the format start with YAML
frontmatter whose `type` names the note type. Notes without frontmatter are the user's own; tools
MUST leave them alone.

## Folders

```
<vault>/
  .stanley/vault.json            format marker: {"format": "stanley-vault", "version": "0.1"}
  Welcome to Stanley.md          type: index
  Stanley Index.md               type: index
  Corrections.md                 free text: dated bullets of things the user corrected (agent memory)
  Daily/
    YYYY-MM-DD.md                type: stanley-daily       the raw log of the day
    YYYY-MM-DD Day summary.md    type: stanley-day-index   the day sorted into Read / Did / Ideas
  Reading/
    <Title>.md                   type: reading             main page: the reader's takes + attributed lines
    <Title> · Spoken notes.md    type: reading-spoken      what was read aloud, organized per day
    <Title> · One-pager.md       type: one-pager
    _sources/<Title>.md          type: reading-source      the report's own text
    _sources/<Title>.<pdf|…>     the original file, if one was dropped in
  Personas/
    README.md
    <Name>/persona.md            type: persona             see personas.md
    <Name>/memory.md             type: persona-memory
    <Name>/*.md                  that persona's knowledge (any notes, no type needed)
  Pitch/
    <YYYY-MM-DD HHMM> <Role>[ · <Title>].md   type: pitch-practice   practice presentation card
  Practice/
    YYYY-MM-DD Speaking.md       type: stanley-practice    delivery metrics (practice mode)
    metrics/YYYY-MM-DD.jsonl     one JSON object per utterance
  People/
    <Name>.md                    type: person
  audio/                         recordings, deleted after 7 days unless kept for practice
```

Folders other than these MAY exist. Tools MUST ignore folders starting with `.` other than
`.stanley/`.

## Titles and file names

- The **title** of a reading is the report's name as the user gave it. The file stem is
  `safe_name(title)`: the characters `\ / : * ? " < > | # ^ [ ]` replaced by a space, trimmed, at most
  120 characters, `Untitled` if empty.
- Notes derived from a reading are named `<stem> · <Kind>.md` with ` · ` (space, U+00B7, space) as
  the separator. A file in `Reading/` whose stem has no ` · ` is a main page. Plugins that add a
  derived note SHOULD follow the same pattern, e.g. `<stem> · Flashcards.md`.
- Every derived note links back with `report: "[[<stem>]]"` in its frontmatter.

## Frontmatter

Frontmatter is a **flat** subset of YAML: one `key: value` per line; values are a bare word or
number, a `"quoted string"`, `true`/`false`, empty, or an inline list `[a, b]`. No nesting, no
multi-line values. (Stanley's persona reader and many small tools parse it line by line.) Every
note type has a JSON Schema in [schemas/](schemas/); unknown keys are allowed and MUST be preserved.

| `type` | Schema | Required keys (besides `type`, `tags`) |
|---|---|---|
| `stanley-daily` | [daily](schemas/daily.schema.json) | `date` |
| `stanley-day-index` | [day-summary](schemas/day-summary.schema.json) | `date` |
| `reading` | [reading](schemas/reading.schema.json) | `title` |
| `reading-source` | [reading-source](schemas/reading-source.schema.json) | `source`, `imported`, `chars` |
| `reading-spoken` | [spoken-notes](schemas/spoken-notes.schema.json) | `report` |
| `one-pager` | [one-pager](schemas/one-pager.schema.json) | `report`, `date` |
| `persona` | [persona](schemas/persona.schema.json) | `name`, `label` |
| `persona-memory` | [persona-memory](schemas/persona-memory.schema.json) | `persona` |
| `pitch-practice` | [practice-card](schemas/practice-card.schema.json) | `date`, `scenario` |
| `stanley-practice` | [speaking](schemas/speaking.schema.json) | `date` |
| `person`, `index` | — | — |

`tags` always includes `stanley`, plus the type's family (`daily`, `reading`, `persona`, `pitch`,
`practice`), so the notes are easy to find in Obsidian. Plugin note types MUST be named
`x-<plugin>-<name>` (see [plugins.md](plugins.md)).

## Line grammar

The body of some notes is append-only and machine-read. In the patterns below, `<ts>` is
`YYYY-MM-DD HH:MM`, and `·` is U+00B7.

### Daily note (`stanley-daily`)

The body has `## Conversation`, then one entry per turn:

```
#### HH:MM:SS · [[<Who>]]           (then " 🎙" if spoken, " 🔊" if spoken by TTS)
<text>
![[audio/…]]                         (optional)
```

`<Who>` is the user, the agent (`Stanley`) or a persona name. The text MAY start with a marker:

| Marker | Meaning |
|---|---|
| `📖 [[<stem>]] · ` | said while reading that report |
| `💭 ` | a thought, nothing being read |
| `📖 Started reading “<title>”` | (agent) everything after this is about that report |
| `📄 ` | (user) a one-pager was written: `📄 Finished “<title>” → [[<one-pager>]]` |
| `🎤 ` | (user) a practice card was written |
| `🗂 ` | (agent) the day summary was written |

Lines starting with `📄 🗂` are Stanley's own bookkeeping and are not the user's words.

### Reading main page (`reading`)

```
# <Title>

Source: <link>                                   (optional)

## My takes and discussion

- **<ts>** · My take: <text> ([[YYYY-MM-DD]])
- **<ts>** · My question: <text> ([[YYYY-MM-DD]])
- **<ts>** · Panel · <label>: <text>
<!-- discussed <ts> -->
**Done reading** <ts> → [[<stem> · One-pager]]
**Practice** <ts> · <Role> → [[<card>]]
```

- `My take` and `My question` are the **only** lines in the format that hold the reader's own words.
  A tool MUST NOT write a line with these prefixes unless the reader said or typed it (or explicitly
  confirmed it), and MUST NOT rewrite one that exists. The reader MAY edit or delete them by hand.
- `Panel · <label>` lines are written by personas; `<label>` is the persona's `label`.
- `<!-- discussed <ts> -->` marks how far the panel has seen; the next round only gets newer takes.
- Lines are append-only. Their order is the order they were written, not always the time stamp.

### Spoken notes (`reading-spoken`)

One section per day, replaced as a whole when that day is sorted again:

```
## YYYY-MM-DD

### Summary
### Report contents
#### <section of the report>
### My takes
- "<the reader's own sentence>" (HH:MM)
### To verify
```

Each day MUST have exactly these four `###` sections in this order. The headings SHOULD be the
English text above and MAY be translated into the note's language; readers find sections by position. `Summary` and `Report contents` contain only what
the report says; `My takes` contains only sentences labelled `TAKE`; `To verify` holds questions,
garbled names or numbers, and cut-off passages.

### One-pager (`one-pager`)

Exactly four `##` sections, in this order (headings SHOULD be this English text and MAY be translated
into the note's language; readers find sections by position):

```
## What is changing in this industry
## What it means for our customers or business
## One small idea to try
## Still to verify
```

- Reader's words are in "quotes"; a point taken from the panel ends with `(Panel · <label>)`.
- A fact or number that is in neither the reader's takes nor the report ends with `(to verify)` and
  is repeated under *Still to verify*.
- *One small idea to try* holds exactly one idea, with its first step.

### Persona memory (`persona-memory`)

```
## YYYY-MM-DD ([[YYYY-MM-DD]])
**Views**
- …
**Predictions (check later)**
- …
**Feedback from <user>**
- …
```

### Practice card (`pitch-practice`)

A `#` title, a `>` line with timing, the coach's sections (`##`), then `## Transcript` with
`> **<speaker>**: <text>` lines.

## Legacy markers

Stanley wrote Chinese markers before its English release. Readers MUST accept them as aliases;
writers MUST use the English form.

| English (write this) | Legacy (also read) |
|---|---|
| `My take: ` | `我的判断：` |
| `My question: ` | `我的问题：` |
| `Panel · <label>: ` | `智库·<label>：` |
| `**Done reading**`, `**Practice**` | `**读完了**`, `**练习**` |
| `## My takes and discussion` | `## 我的判断与讨论` |
| `<stem> · One-pager.md`, `<stem> · Spoken notes.md` | `<stem> · 一页纸.md`, `<stem> · 口述整理.md` |
| `YYYY-MM-DD Day summary.md` | `YYYY-MM-DD 整理.md` |

Lines in a reading note that start with `- **` but carry none of these prefixes are the reader's own
hand edits. They are allowed and not machine-read.

## Privacy rules

- Email addresses and phone numbers MUST be replaced by `[email]` / `[phone]` before anything is
  written to the vault.
- Audio is deleted after 7 days unless practice mode keeps it.
- Tools SHOULD NOT send vault content to a network service unless the user turned that on.
