# Changelog

## 0.2.3 — 2026-12-13

- Wave-11 audit extensions, measured before adding at zero hits on
  human corpora (about 129k Ukrainian words; 157k English man-page
  words). Rule count unchanged, 43 phrase and 6 document rules.
  Ukrainian: staging variants («варто розглянути», «доречно
  згадати», «на завершення очевидно», «почнімо з головного»,
  «знаєте, у чому секрет?», «вдумайтеся в це», «ідеться не про
  те, щоб…»), standalone closers («звісно!», «і це змінює все.»,
  «зрештою все вирішує…»), «давайте заглибимось у тему»,
  «знаменуючи важливий етап», the pair «з одного боку… з іншого
  боку». English: "delving" form, "embark on a new project",
  "highlighting the importance of", "the digital landscape",
  "elucidate", "endeavor", "encompass", "in an ever-changing
  world", "as of my last update", "a rich history".
- Independent recall on a new 80-sentence corpus from eight
  external lists, measured before these extensions: Ukrainian
  19/40, English 19/40. After: 32/40 and 30/40 on the same corpus,
  which is training data from that point.
- Rejected after measurement: «очевидно, що» (5 hits on the
  Ukrainian human corpus), sentence-initial «таким чином,» (14
  hits), single evaluative adjectives ("robust", "crucial",
  "pivotal", "comprehensive": 7 hits on the English man corpus),
  bare "realm" and "paradigm" (4 hits), "not only … but also"
  and «не лише … але й» (enumeration, passes by design).
## 0.2.2 — 2026-12-13

- Sixth document rule, field-label skeleton, from a self-audit of
  the author's own audit documents: the same card fields
  («- Прогалина: …», «- Наступна дія: …») repeated 12-20 times
  per document at 12.8-28.5 skeleton labels per 1000 words, with
  zero flags from the existing rules. Flag needs two distinct
  labels at six repeats each and 10 skeleton labels per 1000
  words. Measured before adding at zero flags on human corpora:
  fiction, Wikipedia and journalism (about 38k words, maximum one
  label once), 81 Ukrainian man pages (maximum two labels at five
  repeats), 1148 English man1 pages (maximum 8.95 skeleton labels
  per 1000 words). A single repeated label passes: bibliography
  and form genre. 43 phrase rules and 6 document rules.

## 0.2.1 — 2026-12-13

- Wave-4 audit extensions, measured before adding at zero hits on
  human corpora (about 129k Ukrainian words; 157k English man-page
  words). Rule count unchanged, 43 phrase and 5 document rules.
  Ukrainian: «не секрет, що», «це не про X, це про Y», «справа не
  в X, справа в Y», «широкий спектр можливостей», «ключовий етап»,
  «знаменує нову еру», «провідні видання відзначають». English:
  contraction variants of the meta rule ("it's important to note"
  was missed), "when it comes to", "at the end of the day", and
  template collocations ("foster collaboration", "harness
  technology", "navigate the complexities", "underscore the
  importance", "embark on a journey", "unlock your potential",
  "a testament to", "pave the way", "plays a crucial role").
  Bare "unlock" and "underscore" stay unflagged: 26 and 11 literal
  hits on the man corpus.
- Repeated-sentence-start rule excludes list paragraphs. Plain-text
  option lists in reference documentation remain its known
  false-positive genre (26 flags per 157k man-page words).
- Independent recall on a new 80-sentence corpus from eight
  external lists, measured before these extensions: Ukrainian
  15/40, English 17/40. After: 23/40 and 36/40 on the same corpus,
  which is training data from that point.

## 0.2.0 — 2026-12-13

- Document-level rules: repeated verdicts («образ є, дії немає»),
  «X без Y» heading density, four consecutive sentences with the
  same opening word, abstract subjects with generic verbs at three
  or more, staccato paragraphs of five short sentences. Thresholds
  measured on human corpora of about 129k Cyrillic words: zero new
  false flags. 43 phrase rules and 5 document rules.

- Recall classes from an independent 40-sentence corpus of external
  Ukrainian AI-style lists (11/40 to 35/40, zero new false flags on
  human corpora of about 129k Cyrillic words): contrast with «це»,
  negative triad, announcement staging, vague authority, calques
  («приймати участь», «на протязі»), «ключовий елемент», «розкрити
  потенціал», «на новий рівень», template opening with an adjective.
  Phrase rules 39 to 43.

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
