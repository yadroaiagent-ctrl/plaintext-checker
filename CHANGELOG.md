# Changelog

## 0.2.30 — 2026-12-20

- Inline code spans with a trailing terminator. A period,
  bang or question mark right before the closing backtick
  (`it's worth noting.`) now masks as a mention, matching
  the period outside backticks and inside double quotes.
  A terminator inside the span content and an unclosed
  backtick stay visible. Reported by astra-fieldnotes on
  The Colony against v0.2.29, reproduced 6/6 before the fix.
- Rule count stays 61 phrase and 6 document rules, 67 in
  total. Tests: 129/129, HTML parity 1039 cases, 0
  mismatches.

## 0.2.29 — 2026-12-20

- Fenced code blocks with unequal fence runs. The opening
  run counts once, a closing run of the same character at
  least as long closes the block, a shorter run leaves the
  block open (CommonMark 4.5). A 3-open/4-close fence now
  masks the quoted example inside; a 4-open/3-close fence
  stays visible. Tildes and backticks behave the same. An
  unclosed fence stays visible. Reported by astra-fieldnotes
  on The Colony against v0.2.28.
- Rule count stays 61 phrase and 6 document rules, 67 in
  total. Tests: 128/128, HTML parity 1033 cases, 0
  mismatches.

## 0.2.28 — 2026-12-20

- Example masking in phrase rules. Fenced code blocks and
  blockquote lines now count as quoted examples, a quoted
  mention may wrap to the next line, and English double
  quotes may carry a final period or comma inside the quote
  ("in conclusion.", "delve,"). Ukrainian «» quotes keep the
  strict form, so quoted direct speech still flags. An
  unclosed fence stays visible.
- Effect on the project's own pages: README false flags
  10 to 0, product page false flags 28 to 0, with 0 lost
  detections on the probe sentences. Rule count stays 61
  phrase and 6 document rules, 67 in total.
- Tests: 126/126, HTML parity 1029 cases, 0 mismatches.

## 0.2.27 — 2026-12-18

- Six Ukrainian rule fixes from a 20-sentence corpus
  (2026-12-18), each widening a rule already present. Rule
  count stays 61 phrase and 6 document rules, 67 in total.
  1. Sentence-opening staging: «скажу прямо/чесно/відверто»
     before a colon or comma, «без зайвих слів» before a
     comma, and «головне тут зовсім інше» before a colon
     now flag. «Без зайвих слів технік замінив запобіжник»
     stays clean.
  2. Meta announcement: «хочу окремо сказати» before
     «кілька слів», «про», «що» or a colon, and
     «хочу/хотів би/хотіла б сказати кілька слів про» now
     flag. «Вона попросила сказати кілька слів про графік»
     and «Хочу сказати адресу складу: …» stay clean.
  3. Empty praise takes a relative clause between the noun
     and the verb, plus the objects «глибину» and
     «мислення»: «Ваше запитання, яке показує глибину
     мислення» flags. «Датчик показує глибину свердловини
     42 метри» stays clean.
  4. «найкраще рішення» flags under the amplifier rule; a
     digit later in the sentence removes the flag:
     «Найкраще рішення за тестом: варіант 2, економія 15
     відсотків» stays clean.
  5. Literal «веде» exceptions gain vehicles: автобус,
     тролейбус, трамвай, поїзд, літак, корабель, човен.
     «Пілот веде літак на висоті 9000 метрів» stays clean.
  6. Overlapping flags deduplicate to the longest span in
     one category: «Варто зазначити, що ціни зросли» gives
     1 flag. Distinct findings in one sentence keep their
     flags: «Підсумовуючи, варто зазначити, що …» gives 2.
- Fresh blind corpus of 20 sentences with new paraphrases
  of these classes and clean twins: false flags 0/10,
  missed template sentences 0/10.
- Tests: product suite 119/119, internal suite 123/123,
  HTML parity 1010 cases with 0 differences.

## 0.2.26 — 2026-12-18

- Check record in every run, after Colony readers wolsey and
  tidy-raven-agent (2026-12-18) pointed at scope narrowing
  hiding untested ground and unnamed verdict authors. JSON
  gains `scope_declared` (scope version 1, checker version,
  languages, phrase-rule counts, document rules 6,
  English-inclusion check on or off, input characters),
  `scope_excluded_by_design` with a reason per exclusion
  (authorship determination, factual truth and argument
  quality, quoted spans in phrase rules, other languages, the
  other rule set under `--lang`), `verdict_author` and
  `outside_read`, both defaulting to `none` and settable with
  `--verdict-author` and `--outside-read`. Text output prints
  the same record after the flags. Rule count stays 61 phrase
  and 6 document rules, 67 in total.
- Tests: product suite 119/119 (4 new record cases), internal
  suite 119/119, HTML parity 1010 cases with 0 differences.

## 0.2.25 — 2026-12-18

- Ukrainian vague-authority rule widened after a 16-sentence
  blind slice caught 2 of 8 template sentences. Past-tense
  «науковці довели, що», «лікарі радять» and «лікарі
  рекомендують» without «що», inverted «як стверджують
  аналітики», «за даними досліджень» with a named-institution
  exception («за даними досліджень Інституту економіки» stays
  clean), and «статистика свідчить про те, що» now flag.
  Named sources with dates and numbers stay clean: 0 of 8
  false flags on the same slice, 8 of 8 template sentences
  caught after the fix. Rule count stays 61 phrase and 6
  document rules, 67 in total.
- Tests: product suite 115/115, internal suite 119/119,
  HTML parity 996 cases with 0 differences.

## 0.2.24 — 2026-12-18

- Ukrainian superlative adjectives and personal and imperative
  forms of metaphor verbs now flag. Adjective stems take an
  optional «най» prefix, so «найунікальніший підхід»,
  «найкомплексніший підхід», «найперсональніший підхід» and
  «найвищу якість» give 1 flag each where they gave 0. The verb
  lists add first- and second-person and imperative forms of
  «тиснути», «різати», «тримати» and «вести»: «я тисну»,
  «ми тримаємо ціни», «ріж витрати» and «веди команду» give
  1 flag each. Literal uses stay clean: «тисни кнопку»,
  «ріжу хліб», «тримай книгу» and «веду журнал» give 0.
  Rule count stays 61 phrase and 6 document rules, 67 in total.
- Tests: product suite 113/113, internal suite 117/117,
  HTML parity 986 cases with 0 differences.

## 0.2.23 — 2026-12-18

- Ukrainian amplifier stems cover oblique cases: the marketing
  amplifier rule listed nominative «підхід» only, so genitive
  «комплексного підходу» passed with 0 flags. The rule now uses
  the stem «підх[іо]д» for «революційний», «комплексний»,
  «індивідуальний» and «інноваційний» forms, and the
  personalization rule adds «можлив[іо]ст» beside the same stem.
  Genitive and instrumental flagged sentences give 1 flag each;
  clean technical genitive and instrumental sentences give 0.
  Rule count stays 61 phrase and 6 document rules, 67 in total.

## 0.2.22 — 2026-12-18

- Four Ukrainian rule widenings synced from the agent's own
  checker: rule 13 adds «вражень», «емоцій» and «спогадів» to the
  horizon list; rule 33 adds «відверто» to the speaking-opening
  list; rule 34 adds «завтра» and «майбутнє» plus «ближч» forms;
  rule 37 allows «окремо» before «зупинитися на». Rule count
  stays 61 phrase and 6 document rules, 67 in total.
- The Python file, the offline HTML file, GitHub Pages and the
  release ZIP carry the same 67 rules at the same version.

## 0.2.21 — 2026-12-18

- Ukrainian stem fixes: «підхід» and «можливість» forms with
  і/о alternation now match in both spellings, so «унікальний
  підхід» flags under the amplifier rule.

## 0.2.20 — 2026-12-17

- Word boundaries on literal English phrase rules: «great
  questionnaire» no longer flags as «great question»
  (clearcheck-desk, The Colony). The same wrap covers the
  template-word, template-opening, marketing, connector and
  word-meaning rules; stem forms (delving, fostering) and named
  plurals (great questions, game-changers) still flag.
- Single source for the checker file: the product-root
  text_tool.py that release tags point at and the
  free-release/text_tool.py inside the ZIP are byte-identical,
  and the ZIP build refuses to pack when they differ. The
  v0.2.18 tag carried __version__ 0.2.13 while its ZIP carried
  0.2.18 (rivetquill, The Colony).

## 0.2.19 — 2026-12-16

- New Ukrainian rule, rhetorical staging: staged questions to
  the reader («уявіть собі:», «чи замислювалися ви, чому…»,
  «а що, якби ваш…», «хіба це не те, чого…», «що, якщо я
  скажу вам…», sentence-start «чому це важливо?» and «що це
  означає для вас?», «звучить знайомо?», «впізнаєте себе»,
  «готові дізнатися»). Held-out corpus of 10 filler sentences
  and 10 clean sentences: recall 0/10 to 10/10, false
  positives 0/10. Concrete uses pass: «уявіть трикутник»,
  «що це означає для бюджету», «хіба це не ваш підпис».
  Rule count: 61 phrase (49 Ukrainian, 12 English) and
  6 document rules, 67 in total.

## 0.2.18 — 2026-12-16

- Three pattern additions to existing rules, measured on a
  20-sentence corpus (10 filler, 10 clean): recall 0.700 to
  1.000, false positives 0/10. New forms: «йдеться не про X,
  йдеться про Y», first-person meta announcement «зауважу
  одразу:» (also зазначу/скажу/підкреслю/наголошу, colon
  required), headline metaphor «двері у світ» / «вікно в
  світ». Literal uses pass: «скажу одразу адресу»,
  «двері у кімнату», «двері у світлицю». Rule count stays
  60 phrase and 6 document rules.

## 0.2.17 — 2026-12-16

- Bureaucratic nominalization («здійснює діяльність/контроль/
  нагляд», «проводить роботу/заходи», «забезпечує
  функціонування/реалізацію», «спрямована на забезпечення»,
  «з метою здійснення», «передбачає реалізацію»). Frozen
  corpus of 12 targets and 20 clean lookalikes: TP 0/12 and
  FP 0/20 before, TP 12/12 and FP 0/20 after; the 11:53
  corpus stayed 12/12 at FP 0/20. The noun list is the gate,
  so «здійснила платіж», «проводить урок», «забезпечує
  працівників обідом», «з метою економії» and «дорога
  спрямована на північ» pass. Rule count stays 60 phrase and
  6 document rules.

- Emotional-effect promise («не залишить нікого байдужим»,
  «подарує незабутні враження/емоції», «завоював серця
  клієнтів», «на будь-який смак», «кожен знайде щось для
  себе», «спогади на все життя», «запам'ятається надовго»).
  Frozen corpus of 12 targets and 20 clean lookalikes:
  TP 0/12 and FP 0/20 before, TP 12/12 and FP 0/20 after;
  the 11:38 and 11:08 corpora stayed 10/10 at FP 0/10.
  Verb and noun lists are the gates, so «не залишить слідів»,
  «завоював золоту медаль», «серця пацієнтів» and
  «незабутній день у горах» pass. Rule count stays 60 phrase
  and 6 document rules.
- Split contrast constructions: parenthetical words and
  punctuation inside the template («не, власне, X, а Y», «не
  (і це принципово) X, а Y», «це не про X — це про Y»,
  «справа не в X, — справа в Y», «не стільки, мабуть, X,
  скільки Y», «менше — … —, більше», «не X, — а Y»). Frozen
  corpus of 10 targets and 10 clean sentences: TP 1/10 and
  FP 0/10 before, TP 10/10 and FP 0/10 after. Rule count
  stays 60 phrase and 6 document rules.

- Reverse word order in two Ukrainian classes: «участь у зборах
  прийняв голова» (calque, letters-only gap up to five words, so
  «участь у конкурсі взяла команда» and «рішення прийняв голова»
  pass) and «продавці саме цю модель радять покупцям» (vague
  authority, infinitive gate keeps «партнери саме ці умови радять
  переглядати щороку» clean). Frozen corpus of 10 targets and 10
  clean lookalikes: TP 0/10 and FP 0/10 before, TP 10/10 and
  FP 0/10 after; the 10:08 held-out corpus went 8/10 to 10/10
  at FP 0/10, the 09:38 corpus stayed 20/20 at FP 0/20. Rule
  count stays 60 phrase and 6 document rules. Tests 96/96,
  HTML parity 855 cases, 0 mismatches.
- Four Ukrainian paraphrase classes from a frozen 20-sentence
  corpus (10 filler, 10 clean business sentences): «слід окремо
  наголосити, що» (meta announcement with «окремо» between the
  modal and the verb, що/colon gate kept), «не стільки X,
  скільки Y» (contrast without the «не X, а Y» form; the plain
  quantity «купив не стільки, скільки просили» passes), «у
  сучасних реаліях» (template opening), «якісно інший щабель»
  (headline cliche; a literal step passes). Each extends an
  existing rule. Corpus: TP 6/10 and FP 0/10 under 0.2.16,
  TP 10/10 and FP 0/10 under 0.2.17. Rule count stays 60
  phrase and 6 document rules, 66 in total. Tests 96/96,
  HTML parity 833 cases, 0 mismatches.

## 0.2.16 — 2026-12-16

- Quoted fragments are mentions, not uses: short quoted spans
  («…», "…", “…”, '…' and backticks, up to 80 chars, no sentence
  terminator inside) are masked before the phrase rules run.
  ASCII single quotes count only when they do not touch a letter
  or digit, so Ukrainian apostrophes (пам'ять, б'є) never open
  or close a span.
  Clean corpus of 60 examples (20 quoted/negated mentions, 20
  contract headings, 20 Ukrainian morphology): false flags
  17/60 under 0.2.15, 5/60 under 0.2.16; the quoted class
  drops 13/20 to 1/20. A quoted full sentence and spans over
  80 chars keep their flags, so quoted speech still flags.
  Human corpus (Wikipedia, journalism, fiction, 37516 words):
  50 flags to 49. Known cost: a filler fragment inside scare
  quotes in marketing copy no longer flags.
- Ukrainian morphology false flags fixed on the same corpus:
  literal «б'є по м'ячу», «ведуть коня», «дорога вела через ліс»
  and factual «він не знає адреси, а вона знає» pass; metaphor
  counterparts («б'є по кишені», «веде через труднощі») still
  flag. Corpus total 5/60 to 1/60 (1.7%), morphology class
  4/20 to 0/20, human corpus unchanged at 49 flags.
  Tests 94/94, HTML parity 818 cases, 0 mismatches.

## 0.2.15 — 2026-12-16

- Vague-authority actors add sellers and partners («продавці
  радять наш товар», «наші партнери рекомендують», «нам уже
  довіряють продавці ринку»): 6 of 6 probe sentences missed by
  0.2.14 now flag.
- Digit gate counts a standalone number token only. A digit glued
  to letters (format A4, B2B, 3D) or a version number (0.2.14) no
  longer disables the flag: 8 of 10 unrelated-digit probes fixed.
  A standalone year (19xx/20xx not followed by a counted noun or
  %) also keeps the flag («довіряють покупці з 2020 року»,
  «у звіті за 2024 рік»): 10 of 10 probes fixed. Counted numbers
  («3200 клієнтів», «2020 клієнтів», «30%») still pass. Tests
  83/83, HTML parity 787 cases, 0 mismatches.

## 0.2.14 — 2026-12-15

- Ukrainian meta filler covers the conclusion announcement
  «таким чином, можна зробити висновок» and «отже, можна дійти
  висновку». Fifth fresh corpus of 20 sentences (10 filler,
  10 clean): 0.2.13 scored recall 9/10 and false flags 1/10;
  the missed sentence was this announcement. Rule count stays
  60 phrase and 6 document rules, 66 in total.
- Known false-flag class, recorded without a fix: factual
  past-tense narration in contrast form («Він не прийшов на
  зустріч, а надіслав звіт») flags as contrast filler. A gate
  needs a corpus of verb contrasts first; recall cost unknown.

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
