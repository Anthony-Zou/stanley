# The Stanley Vault Format

Stanley turns reading into a loop: **read a report aloud → think it through with a panel → write a
one-pager → practise presenting it**. Every step leaves plain Markdown in a folder you own (an
Obsidian vault). This spec defines that folder: the layout, the note types, the line grammar, the
persona format and the plugin hooks. Anything that follows it can read, extend or replace a part of
the loop: another voice app, an Obsidian plugin, a script that sends your one-pagers to a team wiki,
or a new panel of personas.

| Version | Status | |
|---|---|---|
| [v0.1](v0.1/README.md) | **Draft**, describes Stanley 0.1.x | current |

## Versioning

- `MAJOR.MINOR`. A vault says which version it follows in `.stanley/vault.json`
  (`{"format": "stanley-vault", "version": "0.1"}`).
- A **minor** version only adds things: new optional frontmatter keys, new note types, new hook
  events. A reader for 0.1 must keep working on a 0.2 vault by ignoring what it does not know.
- A **major** version may rename or remove things. Stanley migrates the vault itself and keeps the old
  notes readable.
- While the major version is 0, a minor version may still break things, but every break is listed in
  that version's change notes.

## Check a vault

```bash
python3 tools/check_vault.py "~/Documents/Stanley Vault"   # errors and warnings, exit 1 on errors
python3 tests/test_vault_format.py                         # Stanley's own output conforms
```
