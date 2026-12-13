# Changelog

## Unreleased

- Recall classes from an independent 40-sentence corpus of external
  Ukrainian AI-style lists (11/40 to 35/40, zero new false flags on
  human corpora of about 129k Cyrillic words): contrast with «це»,
  negative triad, announcement staging, vague authority, calques
  («приймати участь», «на протязі»), «ключовий елемент», «розкрити
  потенціал», «на новий рівень», template opening with an adjective.
  43 rules.

## 0.1.0 — 2026-12-11

First free release.

- English and Ukrainian rule sets: contrast filler, meta filler,
  empty praise, template words and openings, inflated verbs,
  marketing amplifiers, connector filler, word-meaning metaphors.
- Ukrainian rules from a human reader's corrections: metaphor verbs with
  literal-use exceptions, intent adjectives on arguments, English
  inclusions in Ukrainian sentences.
- Mixed-language handling per sentence: a Ukrainian example quoted
  in English prose no longer flags the English text as inclusions.
- CLI: argument text, `--file`, stdin, `--lang en|uk`, `--json`,
  `--strict` exit code for pipelines, `--version`.
- Tests in `tests/`, examples in `examples/`.
