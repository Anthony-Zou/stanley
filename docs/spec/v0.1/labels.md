# Sentence labels (v0.1)

A read-aloud transcript mixes two voices: the report's author and the reader. The format separates
them sentence by sentence, so that only the reader's own words become `My take` / `My question`
lines.

## Labels

| Label | Meaning | Becomes |
|---|---|---|
| `SOURCE` | the report's own text read aloud, or the reader restating, paraphrasing or explaining it (charts, lists, steps) | report content (Spoken notes → Summary / Report contents) |
| `TAKE` | the reader's own opinion, something the report would not say: judging it, linking it to their own company or customers, their own conclusion | `- **<ts>** · My take: …` and Spoken notes → My takes |
| `QUESTION` | a question the reader raises, to the assistant or to themselves | `- **<ts>** · My question: …` and Spoken notes → To verify |
| `OTHER` | transitions, slips, noise ("next point", "sorry") | dropped |

## Rules

1. **When unsure, `SOURCE`.** A classifier MUST default to `SOURCE` for any sentence it cannot label,
   including when the model call fails. Missing a take is cheap; turning the author's sentence into the
   reader's view corrupts every later step (panel, one-pager, practice).
2. First person in the report ("We recommend…", "In our experience…") is the **author**: `SOURCE`.
3. A sentence starting with *So* / *Okay* is not a take by itself; restating the report is `SOURCE`.
4. Typed notes (not spoken) are the reader's own by definition and MAY be logged as `My take` without
   classification.
5. Sentences may be in any language or a mix.

## Splitting

Sentences are split after `. ! ?` followed by space, and after `。！？`. A fragment with fewer than 6
word characters ("Okay." "Next.") is joined to the sentence before it.

## Wire format

The classifier is asked for one line per numbered sentence, `<number>|<LABEL>`; Stanley accepts
`| ｜ : ：` as the separator and any letter case. As data, a labelled sentence is
[`{"sentence": "...", "label": "TAKE"}`](schemas/labelled-sentence.schema.json).

A plugin MAY replace the classifier (e.g. a local model) as long as it keeps rule 1.
