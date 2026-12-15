# Conformance (v0.1)

How Stanley 0.1 matches this spec. `tests/test_vault_format.py` runs the whole loop with a fake model
and checks the result with `tools/check_vault.py`; it passes with 0 errors and 0 warnings, and every
hook event fires with a valid payload.

## Done in this version

| | |
|---|---|
| Vault marker | `.stanley/vault.json` is written by setup and on start (existing vaults get it on their next start). |
| Hook events | 8 events (`plugins.md`) fire from the code paths that write notes. |
| Legacy markers | The reading note parser accepts the Chinese markers, so notes written before the English release still feed the panel and the one-pager. |
| Validator | `tools/check_vault.py`, stdlib only, checks frontmatter against the schemas and the line grammar. |

## Gaps (to fix in 0.2 or later)

1. **Questions are not used downstream.** `My question` lines are logged, but the one-pager only reads
   `My take` lines. Questions should go to *Still to verify*.
2. **Title length differs between steps.** *Sort my day* cuts topic titles to 60 characters, file names
   allow 120. A long title typed by hand and the same report found by *Sort my day* can end up as two
   reading notes.
3. **Duplicate check (fixed).** Stanley checks a new take against earlier takes and a new question
   against earlier questions. A panel line can repeat the reader's words without hiding their take.
4. **Persona frontmatter is parsed line by line.** YAML lists or multi-line values are silently
   ignored. v0.1 makes this a rule (flat frontmatter); a later version may use a real YAML parser.
5. **Practice roles are hard-coded.** Boss / client / interviewer / investor live in `pitch.py`, not in
   the vault. They should become persona-style files (`Practice roles/<Role>/role.md`) so packs can add
   audiences.
6. **Steps cannot be swapped by configuration.** The classifier, panel, one-pager writer and coach are
   called directly. Hooks can react to them but not replace them.
7. **Type names are not uniform.** `stanley-daily`, `stanley-day-index`, `stanley-practice` carry a
   prefix; `reading`, `one-pager`, `persona` do not. Kept for compatibility; a 1.0 may rename them with
   a migration.
8. **Two practice folders.** `Pitch/` (presentation cards) and `Practice/` (delivery metrics) are both
   "practice". A later version may merge them under `Practice/`.
9. **Section headings may be translated.** When notes are written in Chinese, the model sometimes
   translates the fixed headings of *Spoken notes* and the one-pager. Readers find sections by position,
   but `topics.py` places *My takes* before the `### To verify` heading by its English name; with a
   translated heading it is appended at the end instead.
10. **The classifier rule cannot be checked from files.** Older notes (before the classifier existed)
    contain report sentences logged as takes. The validator can only check the shape of a line, not
    whether the reader really said it.
