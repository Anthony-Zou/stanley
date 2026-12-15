# Personas (v0.1)

A persona is one seat at the panel. It is a folder, so it can be copied, shared and versioned like
any other notes:

```
Personas/<Name>/
  persona.md      who they are (frontmatter + description)  — the only required file
  memory.md       what they said, predicted and were told; written by Stanley once a day
  *.md            their own knowledge: notes, excerpts, reports; searched when they speak
```

## persona.md

```markdown
---
type: persona
tags: [stanley, persona]
name: Wealthy
label: Capital
title: Capital
look: "vrm:HairSample_Male.vrm"
voice_en: Spencer
voice_zh: "kokoro:zm_010|Rocko (Chinese (China mainland))"
active: true
---
# Wealthy · Capital

Someone with money: a capital owner and investor … Reads events through capital flows, asset prices …
Notices who quietly benefits, where money moves before the news …

## Knowledge
Put notes, excerpts and reports for this persona in this folder.
```

| Key | Required | Meaning |
|---|---|---|
| `name` | yes | Stable id, letters/digits/`_`/`-`, SHOULD equal the folder name. The panel model writes turns as `[<name>] …`. |
| `label` | yes | Short role shown on screen and in `Panel · <label>` lines. |
| `title` | no | Longer caption under the avatar. |
| `look` | no | Avatar: `vrm:<file>.vrm` (a model in `avatar/models/`) or a built-in look (`stanley`, `stanley_warm`). Default `stanley`. |
| `voice_en` | no | English voice chain, `\|`-separated, first one that works wins. A bare name is an Ollama phonon voice; `kokoro:`, `say:`, `openai:` and `cmd:` name other engines ([PLUGINS.md](../../PLUGINS.md)). |
| `voice_zh` | no | Chinese voice chain, the same way; a bare name is a macOS voice, `kokoro:<id>` a Kokoro voice. |
| `active` | no | `false` benches them (kept, not at the table). Default `true`. |

The body before `## Knowledge` (at most ~2,600 characters is used) is the persona's description. It
SHOULD say three things: **who they are** (their position in society), **what they read events
through** (their lens), and **what they notice that others miss**.

A card names engines and voices only. It MUST NOT be able to set a URL, an API key or a program
path: those come from the user's own configuration, so a shared persona pack cannot redirect the
user's words or run code. A `cmd:<name>` voice resolves only to a program in the user's adapters folder.

Frontmatter MUST be flat (see [vault.md](vault.md#frontmatter)): Stanley reads it line by line.

## How the panel uses a persona

On each round, for every active persona, Stanley sends the description, the last ~1,500 characters of
`memory.md`, and the top 3 hits from searching that persona's folder (a qmd collection named
`persona-<name in lowercase>`; `persona.md` and `memory.md` are left out of the search). The round's
rules are part of the format's intent, and a replacement panel SHOULD keep them:

- Personas help the reader understand; they do **not** debate or challenge the reader.
- Each speaks from their own position: how it affects people like them, the hidden incentives and
  second-order effects, and where it is heading.
- They build on each other, stay concrete, and answer the reader's latest message.
- Facts they bring that the report does not contain are marked for checking in the one-pager.

## Persona packs

A **persona pack** is a set of persona folders shared together, e.g. *"SEA fintech panel"* or
*"Hospital board"*. Install by copying the folders into `Personas/`. A pack SHOULD:

- include a `README.md` with who the panel is for and the source of any knowledge files;
- use `name`s that won't clash (prefix them if needed, e.g. `SEA_Regulator`);
- ship `active: false` for optional seats;
- contain no personal data about real private people. Public roles are fine; impersonating a real,
  named person is not.

## Default panel

Stanley ships six: `Powerful` (Policy), `Wealthy` (Capital), `Scholar` (Academia) at the table, and
`OfficeWorker` (Worker), `GigWorker` (Rider), `Student` (Student) on the bench. See
[examples/vault/Personas/](examples/vault/Personas/).
