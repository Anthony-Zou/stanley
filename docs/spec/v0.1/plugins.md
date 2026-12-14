# Plugins (v0.1)

There are two ways to build on Stanley, and they can be combined.

## 1. The file contract

The vault *is* the API. A plugin can be anything that reads or writes notes that follow
[vault.md](vault.md): an Obsidian plugin, a cron job, a script, another voice app.

A plugin that **reads** the vault:

- MUST ignore note types, frontmatter keys and folders it does not know;
- SHOULD check `.stanley/vault.json` and refuse a major version it does not support.

A plugin that **writes** to the vault:

- MUST name its own note types `x-<plugin>-<name>` (e.g. `type: x-anki-deck`) and SHOULD prefix its
  own frontmatter keys the same way (`x-anki-cards: 24`) when it adds them to Stanley's notes;
- MUST NOT write `My take` or `My question` lines the reader did not say or confirm, and MUST NOT
  edit existing ones (see [vault.md](vault.md#reading-main-page-reading));
- MUST keep reading notes append-only: add lines at the end, never reorder;
- SHOULD put notes derived from a reading next to it as `Reading/<stem> · <Kind>.md`, with
  `report: "[[<stem>]]"`;
- MUST follow the privacy rules (no emails or phone numbers in notes).

Examples that need nothing but the file contract: flashcards from `My take` lines; a weekly digest of
one-pagers; a dashboard of persona predictions (`memory.md` → *Predictions (check later)*) checked
against what happened; importing Kindle highlights as `reading-source` notes.

## 2. Hook events

Stanley runs a hook whenever it writes a note. A hook is any executable file in the hooks folder:

```
$STANLEY_HOOKS_DIR        default: ~/.config/stanley/hooks
```

A hook runs for an event when its file name is the event name, or starts with `<event>.`
(e.g. `onepager.written`, `onepager.written.notion`, `onepager.written.slack`). Several hooks for the
same event run in name order.

The hooks folder is **outside the vault on purpose**: a vault synced from another device or shared
with someone must never be able to run code on your machine.

### Calling convention

- The event is written to the hook's **stdin** as one JSON object
  ([schema](schemas/hook-event.schema.json)); the environment has `STANLEY_EVENT` and
  `STANLEY_VAULT_DIR`; the working directory is the vault.
- Hooks run in the background. Stanley does not wait for them, ignores their output and exit code, and
  stops feeding stdin after 60 s. A hook that needs to change the vault writes files itself, following
  the file contract.

Every payload has `spec` (`"0.1"`), `event`, `vault`, `time` (ISO 8601, local) and usually `note`
(absolute path of the note that changed) and `title` (the reading).

| Event | When | Extra fields |
|---|---|---|
| `reading.started` | the reader set what they are reading | `source` |
| `source.imported` | the report's text was extracted into `_sources/` | `source`, `chars` |
| `take.added` | a `My take` / `My question` line was added | `kind`, `text`, `at` |
| `panel.logged` | panel lines were added to the reading note | `lines: [{label, text}]` |
| `spoken-notes.written` | a day's section of *Spoken notes* was written | `day` |
| `onepager.written` | the one-pager was written | `reading` (main note path), `takes` |
| `day-summary.written` | the Day summary was (re)written | `day` |
| `practice.card` | a practice presentation card was written | `scenario`, `stats` |

Example payload:

```json
{"spec": "0.1", "event": "onepager.written", "vault": "/Users/me/Documents/Stanley Vault",
 "time": "2026-12-14T08:29:04", "note": "/Users/me/Documents/Stanley Vault/Reading/Agentic Payments in SEA · One-pager.md",
 "reading": "/Users/me/Documents/Stanley Vault/Reading/Agentic Payments in SEA.md",
 "title": "Agentic Payments in SEA", "takes": 2}
```

A working example: [examples/hooks/onepager.written.copy-to-folder](examples/hooks/onepager.written.copy-to-folder).

## 3. Persona packs

Personas are plugins too: a folder dropped into `Personas/` adds a seat at the panel with its own
knowledge. See [personas.md](personas.md#persona-packs).

## Not yet extension points (planned)

- Replacing a step (classifier, panel, one-pager writer, practice coach) through configuration rather
  than editing the code.
- Practice roles (boss, client, interviewer, investor) as persona-style files.
- Hooks that may veto or edit before Stanley writes.

These are tracked in [conformance.md](conformance.md).
