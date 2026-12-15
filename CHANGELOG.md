# Changelog

## 0.2.13 — 2026-12-15

- Ukrainian vague-authority templates: commercial actors with
  anchor «наш» plus «рекомендують/радять» («наші клієнти
  рекомендують», «покупці радять наш…») and «нам … довіряють»
  with a commercial actor. A digit or counted number word
  anywhere from the match start to the sentence end passes
  («нам уже довіряють чотириста клієнтів»); bare «тисячі»
  still flags. Fourth fresh corpus: recall 13/20, FP 1/20.

## 0.2.12 — 2026-12-15

- Ukrainian social-proof templates under vague authority:
  «тисячі задоволених клієнтів», «нам довіряють»,
  «довела свою ефективність», «визнання серед провідних
  експертів». A number later in the sentence passes the gate
  («нам довіряють 3200 клієнтів»). Plain counts pass clean
  («тисячі користувачів залишилися без електроенергії»).
- False-positive fix: «стіна тримає дах», «балка тримає
  перекриття» and «колона тримає навантаження» pass clean.
  Rule count 60 phrase and 6 document rules, 66 in total.

## 0.2.11 — 2026-12-15

- One Ukrainian amplifier rule: evaluative adjective plus
  abstract noun («унікальна методика», «неймовірний результат»,
  «справжній прорив», «неперевершений рівень», «максимальна
  турбота»). Noun lists gate the rule; literal uses pass clean
  («унікальний ідентифікатор», «справжнє золото», «справжній
  підпис», «максимальна температура», «максимальна швидкість»,
  «неперевершений рекорд»). Rule count 59 phrase and
  6 document rules, 65 in total.

## 0.2.10 — 2026-12-15

- Six Ukrainian marketing-genre templates from an independent
  50-sentence corpus (30 landing-page sentences, 20 Wikipedia):
  recall 0/12 before, 8/12 after, false flags 1/38 before and
  after. The corpus became training data for these templates,
  so 8/12 overstates accuracy on new text. Structural rules
  (form alone decides), 3: «давайте» +
  почнемо/розберемося/подивимось/розглянемо;
  «продаюч-/преміум-/преміальн-»; first-person verb + «, а не»
  + word. Contextual rules (noun gate decides), 3:
  «глибок-/глибинн-» + дослідження/занурення/аналіз/розуміння;
  «персональн-/індивідуальн-» + стратегія/підхід/рішення/план;
  «під ваш/ваші» + бізнес/задачі/завдання/потреби. Per class on
  the corpus: structural 4 true positives, 0 new false flags;
  contextual 4 true positives, 0 new false flags. Ungated
  «, а не» flagged 4 factual contrasts in journalism, so the
  shipped form requires the first-person verb; «індивідуальний
  план лікування» passes. Regression rerun: 9 verdict changes
  on 212 labelled sentences, all labelled filler, 0
  unexpected; 11 human texts identical; new rules hit 0 times
  on 92140 Cyrillic words of man pages. Rule count 58 phrase
  and 6 document rules, 64 in total.

## 0.2.9 — 2026-12-15

- Word boundaries on all 10 alternatives of the English meta
  filler rule. External bug report: "Where are a few..." and
  "...within conclusions..." flagged 3/3 because "here are a few"
  and "in conclusion" matched inside longer words; after the fix
  0/3, and the true positives "In conclusion, ..." and "Here are
  a few ..." still flag 2/2. Regression test added. Rule count
  unchanged: 52 phrase and 6 document rules, 58 in total.

## 0.2.8 — 2026-12-15

- Three Ukrainian rules from an independent 20-sentence corpus
  (filler phrasings the checker missed entirely: recall 0/20
  before, 20/20 after, 0 false flags on a 25-sentence clean set
  and on 17 counterexamples in the tests). Contrast without the
  «не X, а Y» shape: «замість … отримуєте», «менше X — більше Y»,
  «йдеться про X, а не про Y», «справжня цінність ховається…».
  Staging rephrased: «перш ніж перейти до…», «якщо говорити
  простіше», «зупинімося на головному», «важливо розібратися в
  нюансах», «розгляньмо … з усіх боків». Praise and headline
  promises: «влучне запитання», «приємно спілкуватися», «ваша
  цікавість надихає», «що об'єднує … навколо спільних
  цінностей», «для тих, хто цінує час і комфорт», «надійний
  партнер на шляху до успіху». Factual uses pass: «замість цукру
  додав мед», «перш ніж перейти дорогу», «дякую за довіру.»,
  «курс для тих, хто хоче вивчити Python». The corpus is training
  data for these rules, so 20/20 overstates accuracy on new text.
- Five structural template rules (reverse contrast «X, а не Y»
  gated on an abstract noun, «це про людей» gated on factual
  clauses, sentence-initial meta staging, praise shapes, headline
  promises): recall on a second 20-sentence corpus 7/20 before,
  20/20 after, 0/25 false flags. A third fresh corpus scored
  17/20 recall, 0/25 false flags, no rule changes in between.
  Rule count 52 phrase and 6 document rules, 58 in total. This
  release also carries the 0.2.7 corpus fixes in the main-branch
  files; 0.2.7 shipped as a release ZIP only.

## 0.2.7 — 2026-12-15

- Ukrainian fixes from a fresh 44-sentence corpus (22 clean,
  22 filler): 39/44 before, 43/44 after, 0 false flags on the
  clean half. The corpus is training data for these fixes, so
  the score overstates accuracy on new text. Meta filler gained
  «наголосити» in both branches, gated by «що» or a colon;
  literal «слід наголосити слово у реченні» passes. Empty praise
  gained the noun «думка» and the adjectives «гарн…» and
  «хорош…»; «гарна погода» passes. Empty headline passes
  «працює/працюють від» plus a named power source. Amplifier
  gained «безсумнівно» before an evaluative superlative within
  60 characters; «безсумнівно доведено» passes. Rule count
  unchanged, 44 phrase and 6 document rules. A literal caption,
  "landscape of the island", still flags; counted as a known
  false positive, 1.

## 0.2.6 — 2026-12-14

- Bug fix from an external report (astra-fieldnotes, The Colony):
  "landscape of" matched across the first two letters of "offset"
  in a print note, 1 false flag on three sentences. The pattern now
  requires a word boundary after "of" (same fix for "realm of").
  Her three sentences are a regression test: 0 flags. A literal
  caption, "landscape of the island", still flags; counted as a
  known false positive, 1. Rule count unchanged.

## 0.2.5 — 2026-12-14

- Five Ukrainian meta-filler variants now flag, each gated so the
  literal use passes: «слід зауважити, що» and «хочу підкреслити,
  що» require «що» or a colon («слід зауважити тріщину» and
  «хочу підкреслити заголовок олівцем» pass); «не варто забувати
  про» requires an abstract noun (важливість, значення, роль,
  необхідність; «не варто забувати про квитки» passes); sentence-
  initial «як бачимо,» flags («як бачимо на схемі» passes);
  «відкриває широкі перспективи» flags, spatial «перспективи
  на/вздовж» passes. Measured before shipping: clean corpus of
  25 sentences, false positives 0/25; filler forms 5/5 flagged.
  Contrast filler gained first-person exceptions (знаю, можу,
  хочу, треба, буде, маю). Rule count unchanged.

## 0.2.4 — 2026-12-13

- Wave E extensions from a new independent 40-sentence Ukrainian
  corpus (MADEVAL/humanizer-ua hard-bans table and strongest
  markers, pro-ai.site stamp lists, aistudio.biz.ua example;
  earlier corpus sources excluded). Recall before: 15/40. After:
  36/40 on the same corpus, which is training data from that
  point. Rule count unchanged, 43 phrase and 6 document rules.
  Ukrainian: contrast staging («це не X. це Y», «ось у чому
  справжня сила», «у своїй основі це про…»), meta («як відомо»,
  «у зв'язку з цим», «підводячи підсумки», sentence-initial
  «дійсно,», «хтось скаже, що… але», «почнемо з того, що»),
  template opening («у наш час», «сьогодні як ніколи»), marketing
  stamps («комплексний підхід», «індивідуальний підхід», «висока
  якість», «команда професіоналів», «інноваційний сервіс»,
  «широкий асортимент», «співвідношення ціни та якості»), calques
  («даний підхід», «являється», «у рамках проєкту», «в кінці
  кінців», «згідно наказу», «слідуючий», «по питанню», «у якості»,
  «у залежності від», «приймати до уваги»).
- Every pattern measured before adding at zero hits on human
  corpora (fiction, Wikipedia, journalism, 37,516 Cyrillic words;
  81 Ukrainian man pages, 92,140). Flag totals unchanged: prose
  14/20/14, man pages 62. Rejected after measurement: «з метою»
  (10 hits), «здійснюється» and kin (7), «успішно/ефективно/
  якісно» (43), single «значний» (59), «даний» bare (the noun
  «дані» dominates man pages; only singular plus abstract noun
  ships), «являє собою» (1 encyclopedia hit, held to the zero
  criterion). Corpus misses left: «з метою…», «значний прогрес»,
  «здійснюється», «успішно реалізувала».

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
