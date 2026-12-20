#!/usr/bin/env python3
"""PlainText Checker: flags filler phrases and words whose literal
meaning mismatches the intended sense. English and Ukrainian rules.

Each flag needs a judgment: replace the phrase, or keep it with a reason.
The tool does not rewrite text. It points at weak spots.

Usage:
  text_tool.py "your text"
  text_tool.py --file draft.txt
  echo "your text" | text_tool.py -
  text_tool.py --lang en "your text"
  text_tool.py --json "your text"
  text_tool.py --json --verdict-author yadroagent "your text"

Every run ends with a check record: the declared scope (scope
version, languages, rule counts, input size), what stayed out
by design with the reason, who wrote the replace/keep verdict,
and whether an outside reader read the text. The last two
default to "none" and take the names given with
--verdict-author and --outside-read.
"""
import argparse
import json
import re
import sys

__version__ = "0.2.30"

# (lang, pattern, category, why, suggestion)
RULES = [
    # Ukrainian rules, from Rule #1 practice
    # Sentence terminators excluded from the span: the template is
    # one sentence. Without this, «Придумано не кепсько! Ну, а що…»
    # in Franko's dialogue flagged across the sentence boundary
    # (fiction corpus 2026-12-12).
    ("uk", r"\bне просто [^.!?;\n]{1,40}, а "
     r"|\bне просто [^.!?;\n]{1,40}?(?:,|—|–|-)\s*це\b"
     r"|\bце не про [^,.!?;]{1,30}, це про\b"
     r"|\bйдеться не про [^,.!?;]{1,30}, йдеться про\b"
     r"|\bсправа не в [^,.!?;]{1,30}, справа в\b"
     r"|\bце не [^.!?;\n]{1,40}\.\s*це\b"
     r"|\bось у чому (?:справжн\w+|головн\w+|суть|сила|секрет|різниця)\b"
     # Paraphrase corpus 2026-12-16 06:23 (P07): contrast without
     # the «не X, а Y» form. A noun phrase between «стільки» and
     # the comma is required, so the plain quantity («купив не
     # стільки, скільки просили») and «стільки» alone pass.
     r"|\bне стільки [^,.!?;\n]{1,40}, скільки\b"
     r"|\bу своїй основі це про\b"
     # Split constructions, corpus 2026-12-16 11:38 (P3): recall
     # 1/10, FP 0/10. Parenthetical words or punctuation inside
     # the template broke every span limit and comma anchor.
     # Gates: parenthetical word list, «це не про» keeps its two
     # anchors, dash before «а» keeps the plain-negation list.
     r"|\bне, (?:власне|певно|мабуть|скоріше|насправді|зрештою|очевидно), [^,.!?;]{1,30}, а "
     r"|\bне просто \([^)]{1,40}\) [^,.!?;]{1,30}, а "
     r"|\bне \([^)]{1,30}\) [^,.!?;]{1,30}, а "
     r"|\bце не про [^,.!?;\n]{1,30}\s*[;—–-]\s*це про\b"
     r"|\bсправа не в [^.!?;\n]{1,50}?,\s*[—–-]\s*справа в\b"
     r"|\bсправа не в [^,.!?;]{1,30}\s*[—–-]\s*справа в\b"
     r"|\bне стільки, (?:власне|певно|мабуть|скоріше|насправді), [^,.!?;]{1,40}, скільки\b"
     r"|\bменше\s*[—–-][^.!?;\n]{1,50}?,\s*більше\b"
     r"|\bбільше\s*[—–-][^.!?;\n]{1,50}?,\s*менше\b"
     r"|\bне (?!(?:тільки|лише|знаю|знаєш|знає|знаємо|знаєте|знають|можу|хочу|треба|буде|маю)\b)[^,.!?;]{1,40},\s*[—–-]\s*а (?=[а-яіїєґ'])",
     "contrast filler",
     "Contrast without a fact", "Say directly what the thing is"),
    # Word boundary required: without it the tail of «пришиблене»
    # and «власне» read as negation (prose corpus 2026-12-12, two
    # false flags). Enumeration «не тільки/лише …, а й» excepted.
    # Plain-negation exception carries the full «знати» paradigm:
    # «Він не знає адреси, а вона знає» is factual (morphology
    # corpus 2026-12-16, FP C20); «знаю» alone missed other persons.
    ("uk", r"\bне (?!(?:тільки|лише|знаю|знаєш|знає|знаємо|знаєте|знають|можу|хочу|треба|буде|маю)\b)[^,.!?;]{1,30}, а ", "contrast filler",
     "Check whether the contrast carries a fact", "Keep only factual contrast"),
    # Contrast without a comma: «не інструмент а спосіб». Enumeration
    # «не тільки … а й» and plain negation verbs are excepted.
    ("uk", r"\bне (?!(?:тільки|лише|знаю|знаєш|знає|знаємо|знаєте|знають|можу|хочу|треба|буде|маю|є)\b)"
     r"(?:просто )?[а-яіїєґ']+(?: [а-яіїєґ']+){0,2} а (?=[а-яіїєґ'])",
     "contrast filler", "Contrast without a comma or a fact",
     "Say directly what the thing is; keep only factual contrast"),
    ("uk", r"варто зазначити|важливо підкреслити|підсумовуючи|ось кілька моментів|не секрет,? що"
     r"|\b(?:таким чином|отже),? можна (?:зробити|дійти) виснов\w+"
     r"|\bяк відомо,? що\b|\bяк відомо,|\bу зв['’]язку з цим\b"
     r"|\bпідводячи підсумки\b|\bпідбиваючи підсумки\b"
     r"|(?:(?<=[.!?]\s)|(?<=\n)\s*|^)дійсно,"
     r"|\b(?:зауважу|зазначу|скажу|підкреслю|наголошу) (?:одразу|відразу)\s*:",
     "meta filler", "Announces content instead of giving it", "Delete, the fact remains"),
    # Recall test 2026-12-12 15:06: praise variants and future
    # forms of metaphor verbs were the missed classes.
    ("uk", r"\b(?:чудов|прекрасн|відмінн|гарн|хорош)\w* (?:питання|запитання|ідея|вибір|думка)\b"
     r"|\b(?:з радістю|із задоволенням|з задоволенням|із великою радістю) "
     r"(?:допоможу|допомогти|відповім|відповісти)\b|\b(?:радий|рада) допомогти\b", "empty praise",
     "Praise without content", "Delete"),
    # Literal blow excepted (morphology corpus 2026-12-16, FP C05):
    # «б'є по м'ячу» passes, «б'є по кишені / по слабкому місцю» flags.
    ("uk", r"\b(?:б['’]є|б['’]ють|бив|битиме|битимуть)\b"
     r"(?!\s+(?:ногою|рукою|кулаком)\b"
     r"|\s+(?:по\s+)?(?:м['’]яч\w*|барабан\w*|воротах|стіл|столу|стіну|стіні|двері|дверях)\b)", "word meaning",
     "«Б'є» means a blow and harm",
     "For impression: зачіпає. For an argument: вказує, суперечить, спростовує"),
    # Metaphor verbs, literal sense vs intent. Literal use excepted.
    ("uk", r"\b(тисну|тиснеш|тисне|тиснемо|тиснете|тиснуть|тисни|тисніть|тиснув|тиснула|тиснули|тиснути|тиснутиме|тиснутимуть)\b"
     r"(?!\s+(кнопку|на кнопку|педаль|ручку|на педаль))", "metaphor verb",
     "«Тисне» means physical pressure",
     "Deadline: обмежує. Person: змушує, вимагає"),
    ("uk", r"\b(ріжу|ріжеш|ріже|ріжемо|ріжете|ріжуть|ріж|ріжте|різав|різала|різати|різатиме|різатимуть)\b"
     r"(?!\s+(хліб|папір|тканину|метал|дріт|овочі|м'ясо))", "metaphor verb",
     "«Ріже» means cutting with a tool",
     "Budget: скорочує, зменшує. Options: відкидає"),
    # Construction object excepted 2026-12-15 (corpus 14:38, FP
    # C14): «стіна тримає дах» is literal load-bearing, same for
    # «балка тримає перекриття», «колона тримає навантаження».
    ("uk", r"\b(тримаю|тримаєш|тримає|тримаємо|тримаєте|тримають|тримай|тримайте|тримав|тримала|тримати|триматиме|триматимуть)\b"
     r"(?!\s+(у руках|в руках|за руку|книгу|телефон|інструмент|дитину"
     r"|дах|перекриття|стіну|балку|колону|конструкцію|навантаження|вагу)"
     r"|\s+[\w'’]+(?:\s+[\w'’]+)?\s+(?:в|у)\s+(?:правій\s+|лівій\s+)?руці\b)",
     "metaphor verb", "«Тримає» means holding with hands or force",
     "зберігає, обмежує, підтримує, as the meaning requires"),
    # Literal leading excepted (morphology corpus 2026-12-16, FP
    # C11/C16): animals («ведуть коня») and a path through a place
    # («дорога вела через ліс») pass; «веде до втрат» and «веде
    # через труднощі» still flag.
    ("uk", r"\b(веду|ведеш|веде|ведемо|ведете|ведуть|веди|ведіть|вів|вела|вести|вестиме|вестимуть)\b"
     r"(?!\s+(журнал|розмову|облік|щоденник|записи|переговори|дитину|людину|автомобіль|машину|автобус|тролейбус|трамвай|поїзд|літак|корабель|човен|гру"
     r"|пасажирів|туристів|дітей|гостей|учнів|студентів|відвідувачів"
     r"|коня|коней|собаку|собак|корову|корів|вівцю|овець|козу|кіз|теля|лоша"
     r"|через (?:ліс|поле|міст|село|місто|річку|гори|парк|вулицю|двір|сад|степ|болото|яр|тунель|перехід)\b))",
     "metaphor verb", "«Веде» means leading someone or something along",
     "спричиняє, має наслідком, спрямовує"),
    # Evaluative adjectives about arguments: intent words applied
    # to argument quality.
    ("uk", r"(чесніш|сміливіш|мужніш|благородніш|щиріш|елегантніш|красивіш|чесн[а-яіїєґ]*|смілив[а-яіїєґ]*|мужн[а-яіїєґ]*|благородн[а-яіїєґ]*|щир[а-яіїєґ]*|елегантн[а-яіїєґ]*)"
     r"[^,.:;]{0,25}(аргумент|інтерпретац|позиц|тез|дум|відповід|виснов)[а-яіїєґ]*",
     "word meaning", "Intent word applied to an argument",
     "точніша, повніша, сильніше обґрунтована"),
    ("uk", r"(аргумент|інтерпретац|позиц|тез|дум|відповід|виснов)[а-яіїєґ]*"
     r"[^,.:;]{0,25}(чесніш|сміливіш|мужніш|благородніш|щиріш|елегантніш|красивіш)",
     "word meaning", "Intent word applied to an argument",
     "точніша, повніша, сильніше обґрунтована"),
    ("uk", r"яка працює(?!\s+від\s)|який працює(?!\s+від\s)|що працює(?!\s+від\s)",
     "empty headline", "Noun plus generic verb, no content", "Name the concrete action"),
    # Headline phrases: doors and keys to abstract nouns, relative
    # clause with a generic verb, «нові горизонти».
    ("uk", r"\b(?:відкриті двері|двері|ключ|міст|вікно|шлях|дорога) до "
     r"(?:нових )?(?:можливостей|майбутнього|успіху|змін|розвитку|свободи|горизонтів|вражень|емоцій|спогадів)\b"
     r"|\b(?:двері|вікно) (?:у|в) світ\b",
     "empty headline", "Door or key to an abstract noun, no content",
     "Name the concrete possibility, action or result"),
    ("uk", r"\b(?:яка|який|яке|які|що) "
     r"(?:працює(?!\s+від\s)|працюють(?!\s+від\s)|відкриває|відкривають|дає|дають|змінює|змінюють|створює|допомагає|живе|дихає|надихає|трансформує|трансформують)\b",
     "empty headline", "Relative clause with a generic verb, no content",
     "Name the concrete action and its result"),
    # «Якісно інший щабель/рівень» added 2026-12-16 (corpus P09):
    # «якісно» gates the noun, so a literal step («на інший
    # щабель сходів») and a measured level pass.
    ("uk", r"\bнові горизонти\b|\bновий рівень (?:ефективності|якості|сервісу|комфорту|зручності)\b"
     r"|\bмайбутнє вже тут\b|\bна (?:новий|наступний) рівень\b"
     r"|\bякісно (?:інш\w+|нов\w+|вищ\w+) (?:рівень|щабель|етап)\b",
     "empty headline", "Headline cliche, no content", "Name what exactly opened"),
    ("uk", r"\b(?:глибоко|потужно|неймовірно)\b|\bсправді важлив"
     r"|\bбезсумнівно\b[^.!?]{0,60}?\b(?:найкращ\w*|найважлив\w*|найефективн\w*|найзручн\w*|найнадійніш\w*|найвигідн\w*|найсильніш\w*|єдино правильн\w*)",
     "amplifier", "Amplifier without a fact", "Delete or give a number"),
    ("uk", r"у світі, де|в епоху|на сьогоднішній день"
     r"|\bу наш час\b|\bсьогодні як ніколи\b",
     "template opening", "Template opening", "Start with the fact"),
    # Ukrainian AI-template gaps, added 2026-12-12. Each rule has a
    # near-miss counterexample in the tests: literal instruction,
    # subordinate «крім того випадку», literal «занурився у воду».
    # Meta announcement variants, only before «що» or a colon, so
    # «слід зазначити адресу у формі» passes.
    # Meta variants 2026-12-14: «слід зауважити, що» and «хочу
    # підкреслити, що» gated on «що»/colon, literal object uses
    # pass; «не варто забувати» only before an abstract noun,
    # concrete reminders pass. Clean corpus FP 0/25, filler 5/5.
    # «Окремо» between modal and verb added 2026-12-16 (corpus
    # P06 «слід окремо наголосити, що»); the що/colon gate stays,
    # so «слід окремо зазначити адресу у формі» passes.
    ("uk", r"\b(?:слід|треба|необхідно|важливо|варто) (?:окремо )?"
     r"(?:зазначити|відзначити|підкреслити|зауважити|наголосити|відмітити|вказати|пам['’]ятати|розуміти)"
     r"(?:,? що\b|:)"
     r"|\bхочу (?:окремо )?(?:підкреслити|зазначити|відзначити|зауважити|наголосити|відмітити|вказати)(?:,? що\b|:)"
     r"|\bне варто забувати про (?:важливість|значення|роль|необхідність)\b|\bхочу окремо сказати (?=кілька слів\b|про\b|що\b|:)|\b(?:хочу|хотів би|хотіла б) (?:окремо )?сказати кілька слів про\b",
     "meta filler", "Announces content instead of giving it",
     "Delete the announcement, keep the fact"),
    # Narrow extension, measured 2026-12-12 16:06: the two recall-test
    # misses without «що». Only «важливо розуміти» and «необхідно
    # підкреслити» before an abstract noun (one adjective may stand
    # between). Zero new flags on the prose corpus (37516 Cyrillic
    # words) and the man corpus (92140); the base phrases occur in
    # neither. Literal uses pass: «підкреслити заголовок олівцем»,
    # «розуміти правила».
    ("uk", r"\b(?:важливо розуміти|необхідно підкреслити) "
     r"(?:[а-яіїєґ'’-]+ )?"
     r"(?:різниц\w+|контекст\w*|причин\w+|наслід\w+|значен\w+|важливіст\w+|рол(?:ь|і|лю|ей)|вплив\w*|сут(?:ь|і|тю)|принцип\w*|механізм\w*|ризик\w*|обмежен\w+|особливіст\w+|зв['’]яз\w+|відмінніст\w+|нюанс\w*|аспект\w*|фактор\w*|чинник\w*|переваг\w+|недолік\w*|момент\w*)\b",
     "meta filler", "Announces content instead of giving it",
     "Delete the announcement, keep the fact"),
    # Addition connectors at sentence start. Subordinate use
    # («крім того випадку, …») and mid-sentence use pass.
    ("uk", r"(?m)(?:^|(?<=[.!?]\s)|(?<=\n)\s*)(?:крім того|більше того|до того ж),"
     r"|\bз одного боку\b[^.!?]{0,120} з іншого боку\b",
     "connector filler", "Connector that adds no relation",
     "Delete, or state the actual relation"),
    # Vague importance. Plain «має значення» passes. Inflated-
    # significance extension, independent corpus 2026-12-12 17:06:
    # external Ukrainian AI-style lists, zero matches on the
    # fiction/Wikipedia/journalism corpora and man pages.
    ("uk", r"відігра\w+ (?:важливу|ключову|вирішальну|значну) роль"
     r"|має (?:вирішальне|ключове|велике) значення"
     r"|ключов\w+ (?:аспект|момент|фактор|чинник|етап)"
     r"|невід['’]ємн\w+ частин\w+|є свідченням"
     r"|підкреслю\w+ важливість|сприя\w+ (?:розвитку|зростанню)"
     r"|ключов\w+ (?:елемент|складов\w+)"
     r"|(?:грає|грають|грав|грала|грати|гратиме|гратимуть) "
     r"(?:важливу|ключову|вирішальну|значну) роль"
     r"|широк\w+ спектр\w* (?:можливостей|послуг|рішень|функцій|інструментів)"
     r"|знамену\w+ (?:нову еру|новий етап|нову епоху|важливий етап|важливу віху)",
     "amplifier", "Importance claimed without a fact",
     "Name the concrete effect or the number"),
    # Dive-into-the-world metaphor, the Ukrainian delve. Literal
    # «занурився у воду» passes.
    ("uk", r"занур\w+ (?:у|в) (?:світ|тему|історію|атмосферу)\b"
     r"|заглиб\w+ (?:у|в) (?:тему|світ|історію|деталі)\b"
     r"|подорож (?:у|в) світ\b"
     r"|світ (?:можливостей|технологій|інновацій)\b",
     "template word", "Overused AI-template metaphor",
     "Name the subject directly"),
    # Marketing amplifiers. A referee explaining «правила гри» and
    # historical «революційний рух» pass.
    ("uk", r"зміню\w+ правила гри"
     r"|революційн\w+ (?:підх[іо]д\w*|рішення|технологі\w+|продукт)"
     r"|безшовн\w+ (?:досвід|інтеграці\w+|процес)"
     r"|ідеальне рішення для"
     r"|(?:розкри\w+|заді\w+|розблоку\w+) (?:\w+ )?потенціал\w*"
     r"|повний потенціал|(?:може|можуть) похвалитися"
     r"|підкреслюючи (?:свою|його|її|їхню|нашу) "
     r"(?:відданість|прихильність|готовність|рішучість)"
     r"|\b(?:най)?комплексн\w+ (?:підх[іо]д\w*|рішення|послуг\w*|обслуговування)\b"
     r"|\b(?:най)?індивідуальн\w+ підх[іо]д\w*\b|\b(?:висок|найвищ)\w+ якість\b|\b(?:висок|найвищ)ої якості\b"
     r"|\bкоманд\w+ професіоналів\b|\bнаші професіонали\b"
     r"|\b(?:най)?інноваційн\w+ (?:сервіс|підх[іо]д\w*|рішення|технологі\w+|продукт|платформ\w*)\b"
     r"|\bширок\w+ асортимент\w*\b"
     r"|\bспіввідношення ціни (?:та|і|й) якості\b"
     # Emotional-effect promise, corpus 2026-12-16 11:53 (P1):
     # recall 0/12, FP 0/20 before. Verb and noun lists are the
     # gates, literal uses pass: «не залишить слідів», «не був
     # байдужим до голосування», «завоював золоту медаль»,
     # «підкорили вершину», «серця пацієнтів», «на смак
     # солодкий», «кожен знайде свій розмір», «незабутній день
     # у горах» (noun outside the list), «запам'ятався тортом»
     # (no «надовго»).
     r"|\bне залиш\w+ (?:(?:нікого|вас|тебе|їх|його|її) )?байдуж\w*"
     r"|\b(?:подару\w+|дару\w+|залиш\w+|гаранту\w+) незабутн\w* "
     r"(?:враженн\w*|емоці\w*|спогад\w*)\b"
     r"|\b(?:завоюва\w+|завойову\w+|підкори\w+|підкорю\w+) серця\b"
     r"|\bна будь-який смак\b"
     r"|\bкож(?:ен|на|ний) знайде щось для себе\b"
     r"|\b(?:спогади|враження|емоції) на все життя\b"
     r"|\bзапам['’]ята\w+ (?:надовго|на все життя)\b",
     "marketing amplifier", "Claim without evidence",
     "Give the measured result"),
    # Empty headline verbs without a relative clause. Literal
    # opening of a window passes.
    # «Широкі» added 2026-12-14; spatial «перспективи на/вздовж»
    # (a literal view) passes, clean corpus FP 0/25.
    ("uk", r"відкрива\w+ (?:нові |широкі )?(?:можливості|шлях)\b"
     r"|відкрива\w+ (?:нові |широкі )?перспективи\b(?!\s+(?:на|вздовж)\b)"
     r"|важлив\w+ крок\w* на шляху до"
     r"|нових висот\b"
     # «Безмежні можливості» 2026-12-20 (corpus 01:23 FN F17):
     # literal «відкриває двері до кімнати» and «можливості
     # зберігання обмежені 16 ГБ» pass.
     r"|відкрива\w+ двері до (?:безмежних|необмежених) можливостей"
     r"|безмежн\w+ можливост\w+",
     "empty headline", "Headline cliche, no content",
     "Name the concrete possibility, action or result"),
    # Empty closing of an AI reply. A concrete contact instruction
    # passes. Literal «історії хвороби» (medical record) passes:
    # held-out corpus 2026-12-16 10:08 gave FP 1/10 on it. One
    # optional adjective between possessive and noun («нашої
    # спільної історії», held-out FN 2026-12-16 10:08); literal
    # «нашої довгої дороги» has no listed noun and passes.
    ("uk", r"сподіва\w+,? (?:що )?(?:ця інформація|це) (?:була|буде) корисн\w*"
     r"|не соромтеся звертатися"
     r"|якщо у вас виникнуть (?:питання|запитання)"
     r"|(?:^|\n\s*|[.!?…]\s*)це (?:лише|тільки) початок[.!?…]"
     r"|(?:^|\n\s*|[.!?…]\s*)це (?:лише|тільки) початок "
     r"(?:нашої|вашої|нашого|вашого|наших|ваших) "
     r"(?:[а-яіїєґ'’-]+ )?"
     r"(?:подорожі|шляху|співпраці|історії(?!\s+хвороби\b))\b"
     r"|майбутнє (?:виглядає|здається) "
     r"(?:яскравим|світлим|багатообіцяючим)"
     r"|(?:^|\n\s*|[.!?…]\s*)звісно!"
     r"|(?:^|\n\s*|[.!?…]\s*)і це змінює все[.!?…]"
     r"|\bзрештою все вирішує\b",
     "empty praise", "Empty closing, no content",
     "Delete, or give a concrete contact and deadline"),
    # Template opening extension. «У сучасному музеї» passes.
    # «У сучасних реаліях» added 2026-12-16 (corpus P08), same
    # class as «сьогоднішні реалії»; a named place or period
    # («у реаліях воєнного стану») has no «сучасних» and passes.
    ("uk", r"у сучасному (?:[а-яіїєґ'’-]+ )?світі|сучасні технології стрімко"
     r"|сьогоднішні реалії|\b[ув] сучасних реаліях\b|\bсучасні реалії\b"
     r"|у світі сучасних технологій",
     "template opening", "Template opening", "Start with the fact"),
    # Independent-corpus classes, 2026-12-13 (checker-recall-
    # 2026-12-13-1306.md): patterns measured at zero matches on the
    # fiction/Wikipedia/journalism corpora and Ukrainian man pages
    # (about 129k Cyrillic words) before adding. Named sources pass:
    # «експерти Інституту … вважають», «дослідження 2024 року
    # показують». Literal participation and duration pass:
    # «беруть участь», «протягом року».
    # Announcement and staging instead of content.
    ("uk", r"\bу цій (?:статті|публікації) ми "
     r"(?:розглянемо|розповімо|поговоримо|розберемо)"
     r"|\bу цьому (?:тексті|матеріалі|розділі) ми (?:розглянемо|розповімо|поговоримо|розберемо)"
     r"|\bдавайте (?:розберемося|розглянемо|поговоримо|розберемо)"
     r"|\bу підсумку можна (?:сказати|зазначити)"
     r"|\bсправжнє питання (?:в тому|полягає)"
     r"|\bне зрозумійте (?:мене )?неправильно"
     r"|\bпотенційно (?:може|можуть)\b"
     r"|\bварто розглянути\b"
     r"|\b(?:варто|доречно) (?:згадати|зазначити|відзначити)\b"
     r"|\bна завершення очевидно\b"
     r"|\bпочнімо з головного\b|\bзнаєте, у чому секрет\b"
     r"|\bвдумайтеся в це\b|\bідеться не про те, щоб\b"
     r"|\bхтось скаже,? що\b[^.!?]{0,80} але\b"
     r"|\bпорин(?:айте|аймо|ьте|ьмо)\b|\bпоринаймо\b"
     r"|\b(?:почнемо|почнімо) з того,? що\b",
     "meta filler", "Announces content instead of giving it",
     "Delete the announcement, keep the fact"),
    # Scenic openings, added 2026-12-14: staging at sentence start
    # before a plain fact. Three corpora in a row missed only this
    # class (5/5, 2/2, 4/4 of the misses); the forms measured zero
    # in 130329 words of human Ukrainian text (fiction, Wikipedia,
    # journalism, man pages). Sentence-initial only, and «давайте
    # чесно» / «коротко кажучи» only before a comma or colon, so
    # literal uses pass: «давайте чесно обговоримо бюджет»,
    # «коротко кажучи про погоду», mid-sentence «він, коротко
    # кажучи, відмовився», «правда в тому розділі», «ось що треба
    # зробити».
    ("uk", r"(?m)(?:^|(?<=[.!?…]\s)|(?<=\n))\s*"
     r"(?:правда в тому, що\b"
     r"|ось що (?:треба|варто|важливо) знати\b"
     r"|давайте чесно(?=[,:])"
     r"|коротко кажучи(?=[,:])|як бачимо(?=,)|будемо (?:відвертими|чесні)(?=[,:])|скажу (?:прямо|чесно|відверто)(?=[,:])|без зайвих слів(?=,)|головне тут зовсім інше(?=:)|(?:безперечно|безсумнівно)(?=,))"
     # «Головне — це автентичність» 2026-12-20 (FN F20); concrete
     # «головне — це встигнути на поїзд», «якість води» pass, якість
     # stays out of the abstract list.
     r"|\bголовне\s*[—–-]\s*це\s+(?:автентичн\w+|щир\w+|довір\w+|сенс\w*|турбот\w+|уваг\w+|любов\w*)\b",
     "meta filler", "Staging before the fact, announces instead of giving it",
     "Delete the staging, start with the fact"),
    # Vague authority: unnamed experts or studies carry the claim.
    ("uk", r"\bпровідні видання (?:відзначають|зазначають|пишуть|повідомляють)\b"
     r"|\b(?:експерти|фахівці|науковці|дослідники|аналітики|лікарі) "
     r"(?:вважають|стверджують|кажуть|зазначають|попереджають|довели),? що\b"
     r"|\b(?:експерти|фахівці|науковці|дослідники|аналітики|лікарі) "
     r"(?:радять|рекомендують)\b"
     r"|\bяк (?:стверджують|кажуть|вважають|зазначають) "
     r"(?:експерти|фахівці|науковці|дослідники|аналітики|лікарі)\b"
     r"|\bдослідження (?:показують|свідчать|доводять|підтверджують),? що\b"
     r"|\bза даними (?:досліджень|статистики|опитувань)\b"
     r"(?!\s+(?:інституту|університету|академії|центру|компанії|банку|міністерства)\b)"
     r"|\bстатистика (?:свідчить|показує)(?: про те)?,? що\b",
     "vague authority", "Unnamed source carries the claim",
     "Name the source, or drop the attribution"),
    # Russian calques and bureaucratic passive.
    # Reverse order added 2026-12-16 (wake 11:08 P1 corpus):
    # «участь у зборах прийняв голова» flags; «участь у конкурсі
    # взяла команда», «рішення прийняв голова» and «участь у
    # виставці взяв художник, прийнявши запрошення» pass. Gap is
    # letters only, so a comma or sentence end blocks the match.
    ("uk", r"\b(?:прийма\w+|прийнят\w+|прийня[вл]\w*|прийм(?:е|еш|емо|ете|уть)) участь\b"
     r"|\bучасть(?:\s+[а-яіїєґ'’-]+){0,5}?\s+"
     r"(?:прийма(?:ю|єш|є|ємо|єте|ють|в|ла|ло|ли)|прийматим\w+"
     r"|прийняв|прийняла|прийняло|прийняли"
     r"|прийму|приймеш|прийме|приймемо|приймете|приймуть)\b"
     r"|\bна протязі\b"
     r"|\b(?:має|мають|мало|мала|матиме|матимуть) місце\b"
     r"|\b(?:було )?прийнято рішення\b"
     r"|\bдан(?:ий|а|е) (?:підхід|метод|спосіб|випадок|момент|етап|варіант|сервіс|продукт|інструмент|текст|документ|проєкт|проект|розділ|пункт)\b"
     r"|(?<![а-яіїєґ'’])явля(?:ється|ються|вся|лася)\b"
     r"|\bу рамках (?:проєкту|програми|ініціативи|співпраці|роботи|діяльності|кампанії)\b"
     r"|\b[ув] кінці кінців\b|\bзгідно (?!з\b|із\b|зі\b)[а-яіїєґ']+"
     r"|\bслідуюч\w+\b|\bдіюч\w+ (?:закон|кодекс|норма)\b"
     r"|\bведуч\w+ фахів\w+\b|\bлюбий (?:варіант|спосіб)\b"
     r"|\bпо питанню\b|\b[ув] якості\b|,\s*так як\b"
     r"|\b[ув] залежності від\b|\bприйма\w+ (?:до уваги|міри)\b"
     # Bureaucratic nominalization, corpus 2026-12-16 12:08 (P2):
     # recall 0/12, FP 0/20 before. Light verb plus verbal noun,
     # noun list is the gate: «здійснила платіж», «проводить урок»,
     # «забезпечує працівників обідом», «з метою економії»,
     # «дорога спрямована на північ» pass.
     r"|\bздійсн\w+ (?:діяльність|контроль|нагляд|впровадження|заходи)\b"
     r"|\bпровод\w+ (?:роботу|заходи)\b"
     r"|\bзабезпеч\w+ (?:функціонування|реалізацію)\b"
     r"|\bспрямован\w+ на (?:забезпечення|здійснення|реалізацію|впровадження)\b"
     r"|\bз метою (?:здійснення|забезпечення|реалізації|впровадження)\b"
     r"|\bпередбача\w+ реалізацію\b"
     r"|\b(?:впровадження|реалізація|здійснення) заходів\b",
     "word meaning", "Calque or bureaucratic passive",
     "брати участь; протягом; відбуватися; name who decided"),
    # Negative triad staging.
    ("uk", r"\bжодн\w+ [^.!?;]{1,40}, жодн\w+ ",
     "contrast filler", "Negative triad without a fact",
     "Say directly what the thing is"),
    # Independent corpus 2026-12-15 06:23 (wake-2026-12-15-0623-
    # p2-corpus.md): recall 0/20 on new phrasings in three classes.
    # Gates: factual replacement («замість цукру додав мед»), plain
    # thanks («дякую за довіру.»), concrete audience («для тих, хто
    # хоче вивчити Python»), literal instruction («розібратися в
    # схемі») and logical «отже» before a conclusion pass.
    ("uk", '\\bзамість (?:довгих |зайвих |порожніх |гучних )?(?:пояснень|слів|обіцянок|теорії|абстракцій)\\b[^.!?]{0,40}\\b(?:дайте|давайте|покажіть)\\b[^.!?]{0,30}\\b(?:ясність|сенс|результат|користь|довіру|емоції|впевненість)\\b|\\bзамість\\b[^.!?]{1,60}\\b(?:отримуєте|отримаєте|отримуєш|отримаєш)\\b|\\bменше\\b[^.!?]{1,40}[—–-]\\s*більше\\b|\\bбільше\\b[^.!?]{1,40}[—–-]\\s*менше\\b|\\b(?:йдеться|ідеться|мова йде) про\\b[^.!?]{1,50},\\s*а не про\\b|\\b(?:справжн\\w+|головн\\w+) (?:цінність|суть|сила|секрет)\\b[^.!?]{0,40}\\b(?:ховається|полягає|глибше)\\b|\\bглибше,? ніж здається\\b|\\bісторія про (?:людей|тих)\\b[^.!?]{0,50}\\bза (?:цифрами|кадром|лаштунками|брендом|продуктом)\\b|\\bлюд\\w+ (?:які |хто )?(?:стоять )?за цифрами\\b', "contrast filler",
     "Contrast without a fact", "Say directly what the thing is, with a number"),
    ("uk", "(?m)(?:^|(?<=[.!?…]\\s)|(?<=\\n))\\s*(?:перш ніж (?:(?:перейти|переходити) до\\b|рухатися далі\\b)|якщо говорити (?:простіше|чесно|прямо|відверто)(?=,)|простіше кажучи(?=,)|якщо коротко(?=,)|отже,\\s*(?:розгляньмо|розглянемо|поговоримо|розберемо)\\b)|\\bзупинімося на (?:головному|цьому|деталях)\\b|\\b(?:важливо|варто|треба|слід) (?:розібратися|розібратись|зрозуміти|подивитися|подивитись|глянути) (?:в|у|на) (?:нюанс\\w+|детал\\w+|ситуаці\\w+|питанн\\w+|цьому)\\b|\\bрозгляньмо\\b[^.!?]{0,40}\\bз усіх боків\\b|\\b(?:варто|треба|слід) (?:подивитися|подивитись|глянути) (?:на [а-яіїєґ'’]+ )?ширше\\b|\\b(?:подивитися|подивитись|глянути) на (?:неї|це|ситуацію|питання|проблему) ширше\\b", "meta filler",
     "Staging instead of content", "Delete the staging, start with the fact"),
    ("uk", "\\b(?:влучн|цікав|глибок|слушн)\\w* (?:питання|запитання|тема|тему|теми|думка|думку)\\b|\\bприємно (?:про це )?(?:спілкуватися|поговорити|розмовляти)\\b|\\b(?:ваша|твоя) (?:цікавість|увага|підтримка|довіра)\\b[^.!?]{0,40}\\b(?:надихає|вражає|тішить|багато означає)\\b|\\bдякую за (?:довіру|підтримку|увагу)\\b[^.!?]{0,60}\\b(?:багато означає|завжди поруч|підтрим\\w+)\\b|\\bдля мене це багато означає\\b|\\bя завжди поруч\\b|\\b(?:яка|який|яке|які|що) (?:об['’]єднує|об['’]єднують|єднає)\\b|\\bнавколо спільних цінностей\\b|\\bдля тих, хто (?:цінує|любить|прагне|шукає|хоче)\\b[^.!?]{0,40}\\b(?:час|комфорт\\w*|якість|зручніст\\w+|свобод\\w+|розвиток|спокій)\\b|\\b(?:які|яка|який|що) (?:роблять|робить) (?:життя|світ|роботу|кожен день|завтра|майбутнє) (?:простіш\\w+|кращ\\w+|легш\\w+|зручніш\\w+|яскравіш\\w+|ближч\\w+)\\b|\\bжиття (?:простішим|кращим|легшим|зручнішим|яскравішим)\\b|\\bнадійний партнер\\b|\\bпартнер на шляху до\\b|\\bуспішного завтра\\b|\\bна шляху до (?:успіху|майбутнього|змін|розвитку|перемоги|успішного)\\b|\\bстворен\\w+ для (?:вашого |твого |вашої |твоєї )?(?:спокою|комфорту|зручності|впевненості|безпеки)\\b|\\bдля (?:вашого|твого) (?:спокою|комфорту|зручності)\\b", "empty praise",
     "Praise or headline promise without a fact", "Delete, or give a concrete fact"),

    # Structural templates, corpus 2026-12-15 07:23 (recall 7/20,
    # FP 0/25): reverse contrast «X, а не Y» gated on an abstract
    # noun on either side, so factual contrast passes («поїзд до
    # Львова, а не до Одеси», «це книга, а не зошит»); «про людей»
    # with a concrete-audience gate («людей похилого віку» passes);
    # sentence-initial meta openings; praise templates (evaluative
    # adjective plus speech noun, «приємно чути» plus abstract
    # object, «питання показує глибоке розуміння»); heading
    # templates («технологія майбутнього» only with вже/доступна,
    # sensory relative clause, «відкрийте для себе» plus abstract
    # object). Literal gates: «відкрийте двері», «приємно чути ваш
    # голос», «коротко про погоду:» pass.
    ("uk", "\\b(?:досвід\\w*|упевнен\\w+|впевнен\\w+|якіст\\w+|цінніст\\w+|довір\\w+|результат\\w*|обіцян\\w+|функці\\w+|процес\\w*|сервіс\\w*|підх[іо]д\\w*|рішенн\\w+|турбот\\w+|емоці\\w+|враженн\\w+|атмосфер\\w+|комфорт\\w*|зручніст\\w+|безпек\\w+|розвит\\w+|успіх\\w*|майбутн\\w+|люд\\w+|час\\w*|уваг\\w+|підтримк\\w+|спок\\w+|свобод\\w+|можлив[іо]ст\\w+|переваг\\w+|зміст\\w*|сенс\\w*|суть|суті|мовою|мову|мова)\\b[^.!?;]{0,40}, а не (?!(?:тільки|лише|просто)\\b)[а-яіїєґ'’]|, а не (?!(?:тільки|лише|просто)\\b)(?:[а-яіїєґ'’-]+ )?(?:досвід\\w*|упевнен\\w+|впевнен\\w+|якіст\\w+|цінніст\\w+|довір\\w+|результат\\w*|обіцян\\w+|функці\\w+|процес\\w*|сервіс\\w*|підх[іо]д\\w*|рішенн\\w+|турбот\\w+|емоці\\w+|враженн\\w+|атмосфер\\w+|комфорт\\w*|зручніст\\w+|безпек\\w+|розвит\\w+|успіх\\w*|майбутн\\w+|люд\\w+|час\\w*|уваг\\w+|підтримк\\w+|спок\\w+|свобод\\w+|можлив[іо]ст\\w+|переваг\\w+|зміст\\w*|сенс\\w*|суть|суті|мовою|мову|мова)\\b", 'contrast filler',
     'Reverse contrast «X, а не Y» around an abstract noun', 'Say directly what the thing is; keep only factual contrast'),
    ("uk", '\\b(?:це|сервіс|продукт|компанія|бренд|історія|проєкт|проект|платформа|застосунок|інструмент|рішення)\\s*(?:—|–|-)?\\s*про (?:людей(?!\\s+(?:похилого|старшого)\\s+віку|\\s+з\\s+(?:інвалідністю|особливими)|,\\s+(?:які|що|котрі)\\b)|людину|вас|тебе|кожного|кожну|емоції|почуття|довіру|турботу|комфорт|зручність|увагу)\\b', 'contrast filler',
     '«Про людей» claim without a fact', 'Name who gets what, with a number'),
    ("uk", '(?m)(?:^|(?<=[.!?…]\\s)|(?<=\\n))\\s*(?:(?:окремо )?(?:варто|треба|слід|потрібно) (?:окремо )?(?:зупинитися|спинитися|зупинитись|спинитись) на\\b|окремо (?:варто|треба|слід) (?:сказати|зазначити|згадати|наголосити|відзначити)\\b|коротко про (?:головне|основне|важливе|суттєве|ключове)\\s*[:—–-])', 'meta filler',
     'Staging instead of content', 'Delete the staging, start with the fact'),
    ("uk", '\\b(?:слушн|влучн|цікав|глибок|чудов|прекрасн|відмінн|гарн|хорош|цінн|важлив|сильн)\\w* (?:спостереження|зауваження|коментар|відгук|питання|запитання|думка|ідея|тема)\\b|\\bприємно (?:чути|бачити|читати) (?:такий |таку |таке |ці |ваш |твій |вашу |твою )?(?:відгук|слова|коментар|думку|питання|оцінку|підтримку)\\b|\\b(?:радий|рада|раді),? що\\b[^.!?]{0,50}\\b(?:інтерес\\w*|уваг\\w+|відгук\\w*|зацікавлен\\w+)\\b|\\bвиклика\\w+ (?:у вас |у тебе )?(?:такий |таку )?інтерес\\b|\\b(?:питання|запитання|спостереження|коментар|думка|відгук)(?:,? (?:яке|яка|що))? (?:показує|свідчить про|демонструє) (?:глибок\\w+ |справжн\\w+ |чудов\\w+ )?(?:розуміння|знання|обізнаність|проникливість|глибину|мислення)\\b|\\b(?:мислите|думаєте|рухаєтеся|йдете|мислиш|думаєш) у (?:правильному|вірному) напрямку\\b|\\bтак тримати\\s*[!.]', 'empty praise',
     'Praise template without content', 'Delete'),
    ("uk", '\\b(?:технологі\\w+|рішення|продукт|сервіс|платформа|застосунок|інструмент) майбутнього\\b[^.!?]{0,30}\\b(?:вже|доступн\\w+|сьогодні|тут|тепер)\\b|\\b(?:якість|комфорт|зручність|смак|турбота|увага|сервіс),? (?:яку|який|яке|що) (?:відчуваєш|відчуваєте|помічаєш|помічаєте|відчутно|видно|чути)\\b|\\bвідкрийте для себе (?:нові |нових |нову )?(?:можливості|можливостей|світ|горизонти|перспективи|переваги|рівень|досвід|комфорт)\\b|\\bвідкрийте для себе\\b[^.!?]{0,30}\\bможлив[іо]ст\\w+\\b', 'empty headline',
     'Headline template, no content', 'Name the concrete possibility, action or result'),

    # Marketing-genre templates, independent corpus 2026-12-15
    # 10:23 (wake-2026-12-15-1023-p3-corpus.md): recall 0/12,
    # FP 1/38 on 30 landing-page sentences plus 20 Wikipedia
    # sentences. Six narrow templates from the 12 misses; the
    # corpus became training data for them. Gates: literal
    # geology «глибинним розломом» passes (noun list), factual
    # destination contrast «їде до аеропорту, а не до вокзалу»
    # passes (preposition after «а не» excepted), enumeration
    # «а не тільки» passes.
    ("uk", r"\bдавайте (?:почнемо|розберемося|подивимось|подивимося|розглянемо)\b",
     "meta filler", "Meta-invitation instead of content",
     "Delete the invitation, start with the fact"),
    ("uk", r"\b(?:глибок|глибинн)\w* "
     r"(?:досліджен\w+|занурен\w+|аналіз\w*|розумінн\w+)\b",
     "amplifier", "Depth claimed without a fact",
     "Name what was examined, or give the number"),
    ("uk", r"\b(?:продаюч\w+|преміум(?:-[а-яіїєґ'’-]+)?|преміальн\w+)\b",
     "marketing amplifier", "Selling adjective without evidence",
     "Name the property, or give the measured result"),
    # «Індивідуальний план лікування» is a factual medical term;
    # plan with a named domain passes (test counterexample).
    ("uk", r"\b(?:най)?(?:персональн|індивідуальн)\w* "
     r"(?:стратегі\w+|підх[іо]д\w*|можлив[іо]ст\w*|рішенн\w+"
     r"|план\w*(?!\s+(?:лікування|навчання|реабілітації|тренувань|"
     r"харчування|обстеження)\b))\b",
     "marketing amplifier", "Personalization claimed without a fact",
     "Name what differs for this reader"),
    # Ungated «, а не» flagged 5 new spots in the journalism
    # corpus, 4 of them factual («обрав Карла ХІІ, а не Петра І»,
    # «відтоді, а не місяцем раніше»). Narrowed to the marketing
    # shape: first-person plural verb before the comma («рахую
    # гроші, а не охоплення», «будуємо стосунки, а не просто
    # продаємо»). Preposition or «тільки/лише» after «а не» and
    # factual destination contrast pass.
    ("uk", r"\b\w+(?:ємо|емо|имо|їмо|ую|аю|яю)\b[^.!?;]{0,30}, а не "
     r"(?!(?:тільки|лише|є|до|в|у|на|за|про|для|з|із|зі|від|"
     r"під|над|перед|після|через|без|при|по|між)\b)[а-яіїєґ']",
     "contrast filler", "Reverse contrast «X, а не Y» without a fact",
     "Say directly what the thing is; keep only factual contrast"),
    ("uk", r"\bпід (?:ваш|ваші|вашу|вашого|вашої|вашим|ваших) "
     r"(?:бізнес\w*|задач\w+|завдан\w+|потреб\w+)\b",
     "marketing amplifier", "Tailoring claimed without a fact",
     "Name what is adapted, and how"),

    # Evaluative adjective plus abstract noun, corpus 2026-12-15
    # 13:53 (wake-2026-12-15-1353-p3.md): amplifier class FN 3/3,
    # «унікальна методика», «неймовірний результат», «справжній
    # прорив», «неперевершений рівень», «максимальну турботу».
    # Noun lists are the gate, literal uses pass: «унікальний
    # ідентифікатор», «справжнє золото», «справжній підпис»,
    # «максимальна температура», «максимальна швидкість»,
    # «неперевершений рекорд».
    # Fresh corpus 2026-12-15 14:23 (wake-2026-12-15-1423-p2.md):
    # FP 3/10, all in-list nouns with a digit fact later in the
    # sentence («неперевершений результат — 9,58 секунди»), and
    # amplifier FN 5/10, all forms outside the lists. Narrowed with
    # a digit gate after the noun and widened lists: adjectives
    # «винятков/феноменальн/бездоганн», nouns «смак/атмосфер/магі»
    # and «максимальн» plus «ефект/результат/якіст». Literal gates
    # stay: «неймовірна швидкість світла 299792», «неперевершена
    # точність, відхилення 2 секунди», «максимальний тиск 8 бар».
    ("uk", r"\b(?:най)?(?:унікальн|неймовірн|неперевершен|винятков|"
     r"феноменальн|бездоганн)\w* "
     r"(?:методик\w*|підх[іо]д\w*|рішенн\w*|сервіс\w*|продукт\w*|"
     r"досвід\w*|результат\w*|ефект\w*|успіх\w*|якіст\w*|комфорт\w*|"
     r"можлив[іо]ст\w*|пропозиці\w*|турбот\w*|смак\w*|атмосфер\w*|магі\w*|"
     r"рівень|рівня|рівні|рівнем)\b(?![^.!?]*\d)"
     r"|\bсправжн\w* (?:прорив\w*|революці\w*|успіх\w*|турбот\w*|"
     r"якіст\w*|магі\w*|атмосфер\w*|смак\w*|комфорт\w*)\b(?![^.!?]*\d)"
     r"|\bмаксимальн\w* (?:турбот\w*|комфорт\w*|зручніст\w*|уваг\w*|"
     r"ефект\w*|результат\w*|якіст\w*)\b(?![^.!?]*\d)|\bнайкращ\w* рішенн\w*\b(?![^.!?]*\d)",
     "amplifier", "Evaluation without a fact",
     "Delete the adjective, or give the measured result"),

    # Unproven social proof and authority, corpus 2026-12-15 14:38
    # (wake-2026-12-15-1438-p3-corpus.md): misses F16 «довела свою
    # ефективність і здобула визнання серед провідних експертів»
    # and F17 «тисячі задоволених клієнтів уже довірили нам», 2 of
    # 3 misses that run. Gates: a digit later in the sentence
    # passes («нам довіряють 3200 клієнтів», «довела ефективність:
    # помилок на 30% менше»); a plain headcount without
    # «задоволених» passes («тисячі користувачів залишилися без
    # електроенергії»); past-tense «довірили» alone passes, only
    # the generic present «нам довіряють» / «довіряють нам» flags.
    # Narrowed 2026-12-15 15:38 (fresh corpus 15:08, FP 3/20):
    # «визнання» templates get a source gate (digit, «quoted name»,
    # №, or an institution stem later in the sentence; check()
    # lowercases, so a capital-letter gate cannot work), and
    # «нам довіряють» passes a counted number word within 30
    # chars («три тисячі клієнтів»); bare «тисячі» still flags.
    # Added 2026-12-15 16:53 (fourth fresh corpus, recall 13/20,
    # FP 1/20): B commercial actors only with anchor «наш»
    # («наші клієнти рекомендують», «покупці радять наш…») and D gap
    # («нам … довіряють» + commercial actor). Counted-number-word
    # and digit gates scan from the match start over the whole
    # match and rest of sentence, so «нам уже довіряють чотириста
    # клієнтів» passes; bare «тисячі» still flags.
    # 0.2.15: actors add продавці/партнери (B and D); digit gate
    # counts a standalone number token only, so A4/B2B/3D and
    # version numbers keep the flag. A standalone year (19xx/20xx
    # not followed by a counted noun or %) also keeps the flag:
    # «у звіті за 2024 рік», «покупці з 2020 року» flag, while
    # «нам довіряють 2020 клієнтів» still passes.
    ("uk", r"\b(?:тисячі|тисячам|тисяч|сотні|сотням|сотень|"
     r"мільйони|мільйонів|мільйонам) задоволен\w* "
     r"(?:клієнт\w*|користувач\w*|покупц\w*|студент\w*|учн\w*|компані\w*)\b"
     r"(?![^.!?]*?(?<![0-9a-zа-яіїєґ_])(?<!\d\.)(?:\d+(?:[.,]\d+)?\s?%|\d{4}\s+(?:клієнт\w*|покупц\w*|користувач\w*|компані\w*|підприємц\w*|продавц\w*|партнер\w*|людин\w*|осіб|відгук\w*|оцін\w*|менше|більше)|\d{1,3}|\d{5,}|(?:1[0-8]|2[1-9]|[03-9]\d)\d\d)(?![0-9a-zа-яіїєґ_])(?!\.\d))"
     r"|\b(?:нам довіряють|довіряють нам)\b(?![^.!?]*?(?<![0-9a-zа-яіїєґ_])(?<!\d\.)(?:\d+(?:[.,]\d+)?\s?%|\d{4}\s+(?:клієнт\w*|покупц\w*|користувач\w*|компані\w*|підприємц\w*|продавц\w*|партнер\w*|людин\w*|осіб|відгук\w*|оцін\w*|менше|більше)|\d{1,3}|\d{5,}|(?:1[0-8]|2[1-9]|[03-9]\d)\d\d)(?![0-9a-zа-яіїєґ_])(?!\.\d))"
     r"(?![^.!?]{0,30}?\b(?:один|одна|одне|два|дві|три|чотири|п['’]ять|шість|сім|вісім|дев['’]ять|десять|одинадцять|дванадцять|тринадцять|чотирнадцять|п['’]ятнадцять|шістнадцять|сімнадцять|вісімнадцять|дев['’]ятнадцять|двадцять|тридцять|сорок|п['’]ятдесят|шістдесят|сімдесят|вісімдесят|дев['’]яносто|сто|двісті|триста|чотириста|п['’]ятсот|шістсот|сімсот|вісімсот|дев['’]ятсот)\b)"
     r"|\b(?:довела|довів|довело|довели|доводить|доводять) "
     r"(?:свою|його|її|їхню|нашу) "
     r"(?:ефективність|дієвість|надійність|якість|перевагу)\b"
     r"(?![^.!?]*?(?<![0-9a-zа-яіїєґ_])(?<!\d\.)(?:\d+(?:[.,]\d+)?\s?%|\d{4}\s+(?:клієнт\w*|покупц\w*|користувач\w*|компані\w*|підприємц\w*|продавц\w*|партнер\w*|людин\w*|осіб|відгук\w*|оцін\w*|менше|більше)|\d{1,3}|\d{5,}|(?:1[0-8]|2[1-9]|[03-9]\d)\d\d)(?![0-9a-zа-яіїєґ_])(?!\.\d))"
     r"|\bвизнання серед (?:провідних |відомих |найкращих )?"
     r"(?:експертів|фахівців|спеціалістів|науковців)\b"
     r"(?![^.!?]*?(?<![0-9a-zа-яіїєґ_])(?<!\d\.)(?:\d+(?:[.,]\d+)?\s?%|\d{4}\s+(?:клієнт\w*|покупц\w*|користувач\w*|компані\w*|підприємц\w*|продавц\w*|партнер\w*|людин\w*|осіб|відгук\w*|оцін\w*|менше|більше)|\d{1,3}|\d{5,}|(?:1[0-8]|2[1-9]|[03-9]\d)\d\d)(?![0-9a-zа-яіїєґ_])(?!\.\d))(?![^.!?]*[«№])(?![^.!?]*\b(?:академі\w*|університет\w*|інститут\w*|премі\w*|журі|конкурс\w*|фестивал\w*|міністерств\w*|комісі\w*)\b)"
     r"|\b(?:здобу\w*|отрима\w*) визнання (?:у|від) "
     r"(?:провідних |відомих )?(?:експертів|фахівців|спеціалістів)\b"
     r"(?![^.!?]*?(?<![0-9a-zа-яіїєґ_])(?<!\d\.)(?:\d+(?:[.,]\d+)?\s?%|\d{4}\s+(?:клієнт\w*|покупц\w*|користувач\w*|компані\w*|підприємц\w*|продавц\w*|партнер\w*|людин\w*|осіб|відгук\w*|оцін\w*|менше|більше)|\d{1,3}|\d{5,}|(?:1[0-8]|2[1-9]|[03-9]\d)\d\d)(?![0-9a-zа-яіїєґ_])(?!\.\d))(?![^.!?]*[«№])(?![^.!?]*\b(?:академі\w*|університет\w*|інститут\w*|премі\w*|журі|конкурс\w*|фестивал\w*|міністерств\w*|комісі\w*)\b)"
     r"|(?![^.!?]*?(?<![0-9a-zа-яіїєґ_])(?<!\d\.)(?:\d+(?:[.,]\d+)?\s?%|\d{4}\s+(?:клієнт\w*|покупц\w*|користувач\w*|компані\w*|підприємц\w*|продавц\w*|партнер\w*|людин\w*|осіб|відгук\w*|оцін\w*|менше|більше)|\d{1,3}|\d{5,}|(?:1[0-8]|2[1-9]|[03-9]\d)\d\d)(?![0-9a-zа-яіїєґ_])(?!\.\d))(?![^.!?]*\b(?:один|одна|одне|два|дві|три|чотири|п['’]ять|шість|сім|вісім|дев['’]ять|десять|одинадцять|дванадцять|тринадцять|чотирнадцять|п['’]ятнадцять|шістнадцять|сімнадцять|вісімнадцять|дев['’]ятнадцять|двадцять|тридцять|сорок|п['’]ятдесят|шістдесят|сімдесят|вісімдесят|дев['’]яносто|сто|двісті|триста|чотириста|п['’]ятсот|шістсот|сімсот|вісімсот|дев['’]ятсот)\b)\bнаш\w*\b[^.!?]{0,40}?\b(?:клієнт\w*|покупц\w*|користувач\w*|підприємц\w*|продавц\w*|партнер\w*)\b(?:\s+\S+){0,3}?\s+(?:рекомендують|радять)\b"
     r"|(?![^.!?]*?(?<![0-9a-zа-яіїєґ_])(?<!\d\.)(?:\d+(?:[.,]\d+)?\s?%|\d{4}\s+(?:клієнт\w*|покупц\w*|користувач\w*|компані\w*|підприємц\w*|продавц\w*|партнер\w*|людин\w*|осіб|відгук\w*|оцін\w*|менше|більше)|\d{1,3}|\d{5,}|(?:1[0-8]|2[1-9]|[03-9]\d)\d\d)(?![0-9a-zа-яіїєґ_])(?!\.\d))(?![^.!?]*\b(?:один|одна|одне|два|дві|три|чотири|п['’]ять|шість|сім|вісім|дев['’]ять|десять|одинадцять|дванадцять|тринадцять|чотирнадцять|п['’]ятнадцять|шістнадцять|сімнадцять|вісімнадцять|дев['’]ятнадцять|двадцять|тридцять|сорок|п['’]ятдесят|шістдесят|сімдесят|вісімдесят|дев['’]яносто|сто|двісті|триста|чотириста|п['’]ятсот|шістсот|сімсот|вісімсот|дев['’]ятсот)\b)\b(?:клієнт\w*|покупц\w*|користувач\w*|підприємц\w*|продавц\w*|партнер\w*)\b(?:\s+\S+){0,3}?\s+(?:рекомендують|радять)\b[^.!?]{0,40}?\bнаш\w*\b"
     r"|(?![^.!?]*?(?<![0-9a-zа-яіїєґ_])(?<!\d\.)(?:\d+(?:[.,]\d+)?\s?%|\d{4}\s+(?:клієнт\w*|покупц\w*|користувач\w*|компані\w*|підприємц\w*|продавц\w*|партнер\w*|людин\w*|осіб|відгук\w*|оцін\w*|менше|більше)|\d{1,3}|\d{5,}|(?:1[0-8]|2[1-9]|[03-9]\d)\d\d)(?![0-9a-zа-яіїєґ_])(?!\.\d))(?![^.!?]*\b(?:один|одна|одне|два|дві|три|чотири|п['’]ять|шість|сім|вісім|дев['’]ять|десять|одинадцять|дванадцять|тринадцять|чотирнадцять|п['’]ятнадцять|шістнадцять|сімнадцять|вісімнадцять|дев['’]ятнадцять|двадцять|тридцять|сорок|п['’]ятдесят|шістдесят|сімдесят|вісімдесят|дев['’]яносто|сто|двісті|триста|чотириста|п['’]ятсот|шістсот|сімсот|вісімсот|дев['’]ятсот)\b)\bнам\b(?:\s+\S+){1,4}?\s+довіряють\b(?:\s+\S+){0,3}?\s+(?:підприємц\w*|клієнт\w*|компані\w*|фірм\w*|покупц\w*|користувач\w*|власник\w*|продавц\w*|партнер\w*)\b"
     r"|\b(?:продавц\w*|партнер\w*) (?:радять|рекомендують) "
     r"саме (?:цю|цей|це|ці)\b"
     # Reverse order 2026-12-16 (wake 11:08 P1): «продавці саме цю
     # модель радять покупцям» flags; infinitive gate keeps
     # «партнери саме ці умови радять переглядати щороку» clean,
     # past «порадили» and singular «продавець … радить» pass.
     r"|\b(?:продавц\w*|партнер\w*) саме (?:цю|цей|це|ці)"
     r"(?:\s+[а-яіїєґ'’-]+){0,3}?\s+(?:радять|рекомендують)\b"
     r"(?!\s+[а-яіїєґ'’-]+(?:ти|тися)\b)",
     "vague authority",
     "Social proof or authority claimed without a source or number",
     "Name the source, or give the counted number"),

    # Rhetorical-question staging, held-out corpus 2026-12-16
    # 18:38 wake P1: recall 0/10, FP 0/10 before. Gates keep
    # concrete twins passing: «уявіть трикутник», «замислювалися
    # над задачею», «що це означає для бюджету», «хіба це не ваш
    # підпис», «готові підписати», «звучить як дощ».
    # Paraphrase expansion 2026-12-16 19:23 wake P2, dev corpus
    # heldout-rhetorical-staging-2026-12-16-1908.tsv (now dev):
    # recall 22/50 -> measured in wake-2026-12-16-1923-p2.md.
    # Gates: «уявіть трикутник/карту/число», «замислювалися над
    # задачею/вибором», «хіба ви не отримали лист», «готові
    # підписати/до іспиту» pass. Release needs a new frozen
    # held-out before 2026-12-17 evening.
    # Generalization 2026-12-16 19:53 wake P3: morphology and
    # punctuation variants of the same families, measured on
    # dev 19:08 and older corpora only; frozen held-out 19:38
    # untouched, release gate 2026-12-17 evening.
    # Narrowing 2026-12-16 20:08 wake P2: the 3 dev hard-twin FPs
    # gated by staging syntax (що-clause / clause-or-secret object /
    # self-recognition in a situation, not a photo); dev recall
    # and FP measured in wake-2026-12-16-2008-p2.md.
    ("uk", r"\bуявіть собі(?=\s*[:,—–-])"
     r"|\bуявіть собі [а-яіїєґ'’-]+ без\b|\bуявіть(?=:\s)|\bуявіть лише\b"
     r"|\bуявіть, що\b|\bуявіть собі як\b"
     r"|\b(?:чи )?(?:замислювал\w*|задумувал\w*)(?: ви)?"
     r"(?: коли(?:сь|-небудь))?, (?:чому|як|що|навіщо|коли|скільки)\b"
     r"|\b(?:чи )?(?:замислювал\w*|задумувал\w*)(?: ви)? над тим, "
     r"(?:чому|як|що|навіщо|коли|скільки)\b"
     r"|\bа що,? якби (?:ваш\w*|твій|твоя|твоє|твої|ви|ти)\b"
     r"|\bхіба це не те, чого\b|\bхіба не (?:цього|того|про це|про таке)\b"
     r"|\bхіба (?:ви|ти) не (?:мріял\w*|хотіл\w*|прагнул\w*|бажал\w*)\b"
     r"|\bщо,? якщо я скажу(?: (?:вам|тобі)(?=\s*[,:—–-]?\s*що\b|\s+(?:правд\w*|секрет\w*|таємниц\w*)|\s*[:—–-])|(?=,? що\b))|\bщо,? як я скажу\b"
     r"|\bщо якби я сказав\b"
     r"|\b(?:а )?ви знали, що\b|\bа знали ви, що\b|\bчи знали ви, що\b"
     r"|\bчи не здається (?:вам|тобі),? що\b"
     r"|\bпогодьтеся\s*[:,—–-]|\bпогодься\s*[:,—–-]"
     r"|\bготов(?:і|ий|а) (?:дізнатися(?=[,:—–-]|\s+(?:секрет\w*|таємниц\w*|правд\w*|спосіб\b|способи\b|метод\w*|відповідь\b|як\b|чому\b|що\b|який\b|яка\b|яке\b|які\b|більше\b|все\b|усю\b|про\s+(?:секрет\w*|таємниц\w*|правд\w*)))|почати|змінити|стати|жити|"
     r"спробувати|відкрити для себе|зробити перший крок|перестати)\b"
     r"|(?:^|(?<=[.!?…]\s)|(?<=\n))\s*(?:чому (?:ж )?(?:це )?(?:так )?важливо\?"
     r"|чому ж (?:це )?(?:так )?важливо\b"
     r"|чому саме (?:зараз|сьогодні|тепер)\?"
     r"|що це означає (?:особисто )?для (?:вас|тебе)(?: особисто)?\?"
     r"|знайома ситуація(?:\?|, правда\?)|знайоме відчуття\?"
     r"|бувало (?:у вас )?таке\?|(?:а )?що далі\?)"
     r"|\bзвучить знайомо(?:\?|, (?:правда|чи не так)\?)"
     r"|\bзнайомо звучить\?|\bвпізнаєте себе(?=\s+(?:у|в)\b|\s*\?)(?!\s+(?:у|в)\s+(?:\w+\s+){0,2}?(?:дзеркал\w*|фото\w*|світлин\w*|відео|зображенн\w*|відображенн\w*)\b)"
     r"|\bа тепер чесно\s*[:,]|\bскажіть чесно\s*[:,—–-]"
     r"|\bщо (?:ви )?скажете, якщо\b"
     r"|\bяк щодо того, (?:щоб|аби)\b|\bщо ж (?:ви|ти) думаєте\b"
     r"|\bвгадаєте, (?:що|скільки|хто|коли|чому)\b(?![^.!?]*\d)"
     r"|\bздогадаєтеся, (?:що|скільки)\b"
     r"|\b(?:а тепер )?(?:най)?головне питання\s*[:,—–-](?=[^.!?]*\?)",
     "rhetorical staging",
     "Staged question to the reader instead of a fact",
     "Delete the staging, start with the fact"),

    # English rules
    ("en", r"\bnot just .{1,40}, but ", "contrast filler",
     "Contrast without a fact", "Say directly what the thing is"),
    ("en", r"\bit's not .{1,30}, it's ", "contrast filler",
     "Check whether the contrast carries a fact", "Keep only factual contrast"),
    ("en", r"\bnot (?!only\b)(?:just )?[a-z]+(?: [a-z]+){0,2} but ",
     "contrast filler", "Contrast without a comma or a fact",
     "Say directly what the thing is; keep only factual contrast"),
    ("en", r"\b(?:opens? doors? to|key to success|bridge to the future|new horizons|changes everything)\b",
     "empty headline", "Headline cliche, no content",
     "Name the concrete possibility, action or result"),
    ("en", r"\b(?:it['’]s worth noting|it is worth noting|it['’]s important to note"
     r"|it is important to note|it['’]s worth mentioning|in conclusion|here are a few"
     r"|when it comes to|at the end of the day"
     r"|as of my last (?:update|knowledge))\b",
     "meta filler", "Announces content instead of giving it", "Delete, the fact remains"),
    # Word boundaries on literal English phrases (clearcheck-desk
    # and rivetquill, The Colony, 2026-12-17): without them
    # «great questionnaire» flagged as «great question». The
    # same boundary wrap covers the template-word, template-
    # opening, marketing, connector and word-meaning rules
    # below; stem alternatives (delv\w*, foster\w*) keep their
    # inflection, plurals that flagged by substring stay named.
    ("en", r"\b(?:great questions?|happy to help|glad you asked)\b", "empty praise",
     "Praise without content", "Delete"),
    ("en", r"\b(?:delv\w*|tapestry|landscape of|realm of|ever-evolving|fast-paced world"
     r"|(?:digital|business|media|political) landscape"
     r"|foster\w* (?:collaboration|innovation|growth|creativity|a sense|community|development|learning)"
     r"|harness\w* (?:the )?(?:power|technology|data|energy|potential)"
     r"|navigat\w+ (?:the |a )?(?:complexities|challenges|challenge|landscape)"
     r"|underscor\w+ the (?:importance|value|need|significance|role)"
     r"|embark\w* on (?:a|the) (?:\w+ )?(?:journey|project|path|mission|adventure|quest)"
     r"|highlight\w* the (?:importance|value|need|significance|role)"
     r"|unlock\w* (?:the|your|its|their|our|new) (?:full )?(?:potential|opportunities|possibilities)"
     r"|a testament to|pav\w+ the way|shed\w* light on"
     r"|plays? a (?:crucial|vital|pivotal|key) role)\b",
     "template word", "Overused AI-template wording", "Use the plain word for the thing"),
    # Word boundary at the start (RivetQuill, The Colony,
    # 2026-12-17): without it «unleveraged» flagged on the inner
    # «leverage». Verb forms at a word start still flag.
    ("en", r"\b(?:leverage|utilize|facilitate|streamline|elucidat\w*|endeavor\w*|encompass\w*)",
     "inflated verb", "Inflated verb for a simple action",
     "use, help, simplify, as the meaning requires"),
    ("en", r"\b(?:in today's .{1,30} world|in the world of"
     r"|in an? (?:ever-changing|rapidly changing|constantly changing) world)\b",
     "template opening", "Template opening", "Start with the fact"),
    ("en", r"\b(?:game-changers?|cutting-edge|revolutionary|seamless|robust solutions?"
     r"|a rich (?:history|heritage|tradition))\b",
     "marketing amplifier", "Claim without evidence", "Give the measured result"),
    ("en", r"\b(?:furthermore|moreover)\b|\badditionally,",
     "connector filler", "Connector that adds no relation",
     "Delete, or state the actual relation"),
    ("en", r"\b(?:hits harder|punches above)\b", "word meaning",
     "A blow metaphor for an impression or an argument",
     "affects more, points to the weak spot, refutes"),
]


ENGLISH_ALLOWLIST = {
    "yadro", "plaintext", "api", "ffmpeg", "lzma", "json", "python", "github",
    "google", "meta", "id", "url", "cli",
    "youtube", "instagram", "telegram", "wikipedia", "linux",
    "windows", "android", "iphone", "email", "online",
}


# Variant B, task 28 (Elektron lists, measured 2026-12-12): one or
# two Latin words flag only from this template list; a plain
# lowercase sequence of three or more flags per word. The list is
# the union of Elektron's 35-entry list (message 115) and his
# 65-entry list (message 116): 50 words and 39 phrases. On the man
# corpus the union keeps english-inclusion flags at 0 of 62 total
# flags (raw hits usually/instead/as well/note that sit inside full
# English sentences, skipped by the segment rule), far under the
# x>23 rejection threshold. Prose corpus: 47 flags, english
# inclusions 0, unchanged from the 35-entry list.
# Task 29 (Elektron message 118, measured 2026-12-12): 16 business
# anglicisms added, 11 words and 5 phrases, list now 61 words and
# 44 phrases. Expanded list re-measured before implementation:
# man corpus still 62 flags, english inclusions 0 (the four raw
# deadline hits are SCHED_DEADLINE in ps.1); prose corpus still
# 47 flags, english inclusions 0. Elektron's rejection thresholds
# were over 12 man hits total, 4+ hits for one word, or 3+ false
# prose hits with under 3 true ones; none triggered.
# Task 30 (Elektron message 122, measured 2026-12-12): a list word
# or phrase capitalized at sentence start flags under the guards in
# _capitalized_sentence_start_match (headings, colon labels, quoted
# or document names pass), and singular insight, stakeholder and
# challenge join the list, 64 words and 44 phrases, 108 entries.
# Challenge carries a context guard: authentication uses (server,
# protocol, token, nonce, response, ACME, CAPTCHA within five words,
# or a hyphen compound) pass.
ENGLISH_TEMPLATE_WORDS = {
    "actually", "additionally", "anyway", "basically", "besides",
    "bottleneck", "certainly", "challenge", "challenges", "clearly",
    "comprehensive", "crucial", "deadline", "delve", "elevate",
    "enhance", "essentially", "feedback", "finally", "furthermore",
    "generally", "holistic", "however", "impact", "importantly",
    "indeed", "innovative", "insight", "insights", "instead",
    "journey", "landscape", "leverage", "literally", "meanwhile",
    "mindset", "moreover", "nevertheless", "notably", "obviously",
    "onboarding", "otherwise", "overall", "perhaps", "pivotal",
    "probably", "realm", "roadmap", "robust", "seamless",
    "significantly", "simply", "stakeholder", "stakeholders",
    "streamline", "tapestry", "therefore",
    "transformative", "typically", "ultimately", "unlock", "usually",
    "vibrant", "workflow",
}
ENGLISH_TEMPLATE_PHRASES = {
    "according to", "after all", "as expected", "as follows",
    "as noted", "as such", "as usual", "as well", "at first",
    "at least", "at most", "based on", "best practices",
    "by contrast", "case study", "deep dive", "depending on",
    "due to", "for example", "for instance", "game changer",
    "in addition", "in brief", "in conclusion", "in contrast",
    "in fact", "in general", "in particular", "in practice",
    "in reality", "in short", "in summary", "in theory", "in turn",
    "instead of", "key takeaways", "more importantly", "note that",
    "of course", "rather than", "regardless of", "soft skills",
    "treated as", "worth noting",
}


def _latin_sequence(text, start, end):
    """Plain lowercase Latin tokens joined by spaces around a word.
    A capitalized token or a one-letter option token breaks
    the sequence, so a Latin species name
    (Crassulaceae acid metabolism) reads as a two-word sequence."""
    seq = [text[start:end].lower()]
    cur = start
    while True:
        m = re.search(r"(?<![A-Za-z])([a-z][a-z'-]+) +$", text[:cur])
        if not m:
            break
        seq.insert(0, m.group(1))
        cur = m.start(1)
    cur = end
    while True:
        m = re.match(r" +([a-z][a-z'-]+)", text[cur:])
        if not m:
            break
        seq.append(m.group(1))
        cur += m.end(1)
    return seq


def _segment_around(text, pos):
    """Sentence or line containing pos. Mixed-language documents are
    judged segment by segment, so a Ukrainian example quoted inside
    English prose does not turn the whole page Ukrainian, and an
    English sentence inside a Ukrainian draft stays English."""
    # Boundaries: sentence punctuation, blank line, new list item or
    # heading. A single wrapped line is not a boundary, so a quoted
    # Ukrainian fragment wrapped inside English prose stays English.
    boundary = r"[.!?;]|\n\s*\n|\n(?=\s*[-*#>])"
    start = 0
    for m in re.finditer(boundary, text[:pos]):
        start = m.end()
    end = len(text)
    m = re.search(boundary, text[pos:])
    if m:
        end = pos + m.start()
    return text[start:end]


_ABBREVIATIONS = {
    "ім", "т", "д", "р", "с", "ст", "вул", "буд", "кв", "напр",
    "див", "пор", "рис", "табл", "проф", "акад", "доц", "гр",
    "обл", "рай", "м", "сел", "смт", "пер", "пров", "пл",
}

_CHALLENGE_CONTEXT_STEMS = (
    "сервер", "автентифікац", "протокол", "токен",
    "nonce", "response", "acme", "captcha",
)


def _is_sentence_start(text, pos):
    """Start of text or paragraph, or after sentence punctuation.
    A dot after an abbreviation or an initial (ім., т. д., І.)
    does not open a sentence."""
    before = text[:pos]
    if not before.strip():
        return True
    if re.search(r"\n\s*\n\s*$", before):
        return True
    m = re.search(r"([.!?…])[»\"”’)\]]*\s+$", before)
    if not m:
        return False
    if m.group(1) == ".":
        tokens = re.findall(r"[A-Za-zА-Яа-яІіЇїЄєҐґ']+", before[:m.start()])
        if tokens and (len(tokens[-1]) == 1
                       or tokens[-1].lower() in _ABBREVIATIONS):
            return False
    return True


def _capitalized_sentence_start_match(text, start, end, word):
    """Task 30 part 1: a list word or phrase with a capital first
    letter at sentence start. Returns (found, phrase_end) or None.
    Headings, colon labels, quoted names and document names
    (Impact Report, Roadmap 2026) pass; the sentence must continue
    with at least two Cyrillic words, the first one lowercase."""
    if word != word.capitalize() or "-" in word or "'" in word:
        return None
    if start > 0 and (text[start - 1] in "_-"
                      or text[start - 1].isdigit()):
        return None
    if not _is_sentence_start(text, start):
        return None
    before = text[:start]
    if before.count("«") > before.count("»"):
        return None
    if before.count("\u201c") > before.count("\u201d"):
        return None
    if before.count('"') % 2 == 1:
        return None
    if before.rstrip() and before.rstrip()[-1] in "«“\"'`":
        return None
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    if line_end == -1:
        line_end = len(text)
    line = text[line_start:line_end]
    if "#" in line or "**" in line:
        return None
    phrase_end = end
    found = word
    m2 = re.match(r" ([a-z][a-z'-]+)", text[end:])
    if m2 and f"{word.lower()} {m2.group(1)}" in ENGLISH_TEMPLATE_PHRASES:
        phrase_end = end + m2.end()
        found = text[start:phrase_end]
    elif word.lower() not in ENGLISH_TEMPLATE_WORDS:
        return None
    after = text[phrase_end:]
    if after.startswith(":"):
        return None
    if after[:1] in ("_", "-"):
        return None
    # Standalone line without final punctuation reads as a heading.
    if not text[line_start:start].strip():
        following = text[line_end + 1:] if line_end < len(text) else ""
        if (len(re.findall(r"\S+", line)) <= 8
                and not re.search(r"[.!?…]\s*$", line)
                and (not following.strip()
                     or re.match(r"\s*\n", following))):
            return None
    sent_end = re.search(r"[.!?…]|\n\s*\n", after)
    sentence_rest = after[:sent_end.start()] if sent_end else after
    nxt = re.match(r"[\s,;—–()]*(\S+)", sentence_rest)
    if not nxt:
        return None
    next_token = nxt.group(1)
    if next_token[0].isdigit() or next_token[0].isupper():
        return None
    if not re.match(r"[а-яіїєґ']+$", next_token):
        return None
    cyr_words = re.findall(r"[а-яіїєґА-ЯІЇЄҐ']+", sentence_rest)
    if len(cyr_words) < 2:
        return None
    return found, phrase_end


def _challenge_context_ok(text, start, end):
    """Task 30 part 2: singular challenge flags only outside an
    authentication context: no server/protocol/token/nonce/response/
    ACME/CAPTCHA stem within five words, no hyphen compound."""
    if start > 0 and text[start - 1] == "-":
        return False
    if end < len(text) and text[end] == "-":
        return False
    tokens = [(m.group(0).lower(), m.start()) for m in re.finditer(
        r"[A-Za-zА-Яа-яІіЇїЄєҐґ']+|\d+", text)]
    idx = next((i for i, (_, pos) in enumerate(tokens) if pos == start),
               None)
    if idx is None:
        return True
    window = [tok for j, (tok, _) in enumerate(tokens)
              if j != idx and abs(j - idx) <= 5]
    return not any(tok.startswith(stem)
                   for tok in window
                   for stem in _CHALLENGE_CONTEXT_STEMS)


def english_inclusion_flags(text):
    """Flag Latin words inside a Ukrainian sentence.

    A segment counts as Ukrainian when it holds at least two Cyrillic
    words and Cyrillic words are at least as many as Latin words.
    Names and terms are allowlisted; code spans, URLs and paths
    are stripped before scanning."""
    if not re.search(r"[а-яіїєґА-ЯІЇЄҐ]", text):
        return []
    cleaned = re.sub(r"`[^`]*`", " ", text)
    cleaned = re.sub(r"https?://\S+", " ", cleaned)
    cleaned = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", " ", cleaned)
    cleaned = re.sub(r"[~/][\w./-]*", " ", cleaned)
    cleaned = re.sub(r"\b[\w-]+\.(py|md|txt|json|mp4|png|jpg)\b", " ", cleaned)
    flags = []
    seen = set()
    for m in re.finditer(r"[A-Za-z][A-Za-z'-]{2,}", cleaned):
        word = m.group(0)
        # Corpus measurement 2026-12-12 (fp_corpus_test.py, Ukrainian
        # man pages): this category gave 6889 of 6952 flags, mostly
        # repeated command and option names. One flag per distinct
        # word per text; option-like forms (--verbose, memlimit-
        # compress) and short acronyms (CRC, BCJ) are terms, skipped.
        if word.lower() in ENGLISH_ALLOWLIST or word.lower() in seen:
            continue
        # Prose corpus 2026-12-12 (fp-prose-test-2026-12-12.md): 45 of
        # 45 flags in this category were false, mostly proper names,
        # Latin species names and quoted phrases. All-lowercase Latin
        # words flag; a capitalized word flags only as a list entry
        # at sentence start (task 30); quoted words, a lowercase word
        # right after a capitalized Latin word (species epithet), and
        # fragments next to non-basic Latin letters are skipped.
        capitalized = None
        if word != word.lower():
            capitalized = _capitalized_sentence_start_match(
                cleaned, m.start(), m.end(), word)
            if capitalized is None or capitalized[0].lower() in seen:
                continue
        before = cleaned[:m.start()]
        if before.count("«") > before.count("»"):
            continue
        if before.count("\u201c") > before.count("\u201d"):
            continue
        if before.count('"') % 2 == 1:
            continue
        if re.search(r"[A-Z][A-Za-z'-]*\s+$", before):
            continue
        adjacent = ""
        if m.start() > 0:
            adjacent += cleaned[m.start() - 1]
        if m.end() < len(cleaned):
            adjacent += cleaned[m.end()]
        if any(ch.isalpha() and ord(ch) > 127
               and not ("\u0400" <= ch <= "\u04ff") for ch in adjacent):
            continue
        if "-" in word or (word.isupper() and len(word) <= 6):
            continue
        if m.start() > 0 and cleaned[m.start() - 1] == "-":
            continue
        if word.lower() == "challenge" and not _challenge_context_ok(
                cleaned, m.start(), m.end()):
            continue
        found = word
        span_end = m.end()
        if capitalized is not None:
            found, span_end = capitalized
            seen.add(found.lower())
        else:
            segment = _segment_around(cleaned, m.start())
            cyr_words = len(re.findall(r"[а-яіїєґА-ЯІЇЄҐ']+", segment))
            lat_words = len(re.findall(r"[A-Za-z][A-Za-z'-]*", segment))
            if cyr_words < 2 or cyr_words < lat_words:
                continue
            # Variant B: short sequences flag only from the template
            # list, so technical names (kernel, file descriptor) pass.
            seq = _latin_sequence(cleaned, m.start(), m.end())
            if len(seq) < 3 and word.lower() not in ENGLISH_TEMPLATE_WORDS:
                phrase = " ".join(seq)
                if phrase not in ENGLISH_TEMPLATE_PHRASES or phrase in seen:
                    continue
                found = phrase
                seen.add(phrase)
        start = max(0, m.start() - 30)
        seen.add(word.lower())
        flags.append({
            "lang": "uk",
            "category": "english inclusion",
            "found": found,
            "context": cleaned[start:span_end + 30].strip(),
            "why": "English word inside a Ukrainian sentence",
            "suggestion": "Translate, or keep deliberately as a name or term",
            "_span": (m.start(), span_end),
        })
    return flags

# Document-level rules, added 2026-12-13 after a product page with
# zero phrase flags still read as AI text: the template sat in the
# document structure (repeated verdicts, «X без Y» headings, abstract
# subjects), where single-phrase rules cannot see it. Thresholds were
# measured on human corpora before adding: fiction, Wikipedia and
# journalism (37739 words, 2509 sentences, 44 headings) and 81
# Ukrainian man pages (92140 Cyrillic words). At the thresholds below
# every rule gives zero flags on all four corpora. Human maxima:
# verdict template 0 occurrences, «без» headings 0, abstract subjects
# 1 per document (man pages at most 2 «це + verb»), consecutive same
# sentence start 3 in prose with stopwords excluded, guarded staccato
# run 3 in prose and 4 in man pages. Rejected variants: counting
# repeated two-word starts anywhere in a document (human interviews
# reach 8, man pages reach 17.9% share), staccato without the digit
# and quote guards (9 man pages and abbreviation artefacts flag),
# single occurrences of any pattern here (legitimate in isolation).
DOC_ABSTRACT_UK = {
    "підхід", "рішення", "інструмент", "система", "процес",
    "результат", "досвід", "можливість", "можливості", "метод",
    "стратегія", "технологія", "платформа", "сервіс", "продукт",
    "механізм", "структура", "концепція", "модель", "формат",
    "спосіб", "шлях", "рівень", "якість", "ефективність",
    "розвиток", "зростання", "зміни", "вплив", "перевага",
    "переваги", "середовище", "простір", "атмосфера", "культура",
    "комунікація", "взаємодія", "співпраця", "підтримка",
}
DOC_GENERIC_UK = {
    "дає", "дають", "забезпечує", "забезпечують", "дозволяє",
    "дозволяють", "створює", "створюють", "відкриває",
    "відкривають", "допомагає", "допомагають", "змінює", "змінюють",
    "покращує", "підвищує", "спрощує", "гарантує", "пропонує",
    "надає", "надають", "формує", "визначає", "впливає", "працює",
    "працюють", "стає", "робить", "роблять", "приносить", "веде",
}
DOC_ABSTRACT_EN = {
    "approach", "solution", "tool", "system", "process", "result",
    "experience", "platform", "product", "method", "strategy",
    "technology", "framework", "model", "way",
}
DOC_GENERIC_EN = {
    "gives", "provides", "allows", "creates", "helps", "improves",
    "enables", "offers", "delivers", "ensures", "makes", "brings",
    "opens", "changes", "supports",
}
DOC_START_STOPWORDS = {
    "що", "як", "коли", "якщо", "щоб", "хто", "так", "тому", "але",
    "адже", "чи", "не", "це", "цей", "ця", "ці", "той", "та", "те",
    "він", "вона", "вони", "ми", "ви", "я", "ти", "у", "в", "на",
    "з", "із", "до", "від", "для", "про", "при", "за", "і", "а",
    "the", "a", "an", "it", "this", "that", "we", "you", "they",
    "he", "she", "in", "on", "for", "and", "but", "if", "when",
    "as", "to", "of", "with",
}

_DOC_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")


def _doc_words(text):
    return [w.lower() for w in _DOC_WORD.findall(text)]


def _doc_sentences(joined):
    def protect(m):
        token = m.group(1)
        if (len(token) == 1 and token.isupper()) or token.lower() in _ABBREVIATIONS:
            return token + "\x00"
        return m.group(0)
    protected = re.sub(r"\b([^\W\d_]{1,5})\.(?=\s)", protect, joined)
    parts = re.split(
        r"(?<=[.!?…])\s+(?=[A-ZА-ЯІЇЄҐ«\"“—\-0-9])", protected)
    return [p.replace("\x00", ".").strip() for p in parts
            if len(_doc_words(p)) >= 2]


def _doc_structure(text):
    """Headings and paragraphs of sentences. Code fences are dropped.
    A heading is a markdown or bold-only line, or a standalone short
    line without terminal punctuation."""
    text = re.sub(r"```.*?```", "\n\n", text, flags=re.S)
    headings = []
    paragraphs = []
    for para in re.split(r"\n\s*\n", text):
        lines = [line.strip() for line in para.splitlines()
                 if line.strip()]
        if not lines:
            continue
        body = []
        for line in lines:
            m = re.match(r"#{1,6}\s+(.*)", line)
            bold = re.match(r"\*\*(.+)\*\*$", line)
            if m:
                headings.append(m.group(1).strip())
            elif bold and len(_doc_words(line)) <= 10:
                headings.append(bold.group(1).strip())
            else:
                body.append(line)
        if not body:
            continue
        if (len(body) == 1 and 2 <= len(_doc_words(body[0])) <= 8
                and not re.search(r"[.!?…:;,]$", body[0])):
            headings.append(body[0])
            continue
        is_list = any(re.match(r"(?:[-*•]|\d+[.)])\s", line)
                      for line in body)
        cleaned = [re.sub(r"^(?:[-*•]|\d+[.)])\s+", "", line)
                   .lstrip(">").strip() for line in body]
        sentences = _doc_sentences(" ".join(cleaned))
        if sentences:
            paragraphs.append((sentences, is_list))
    return headings, paragraphs


def _doc_flag(text, lang, category, examples, why, suggestion):
    found = " / ".join(examples[:3])[:160]
    pos = text.find(examples[0]) if examples else 0
    if pos < 0:
        pos = 0
    return {
        "lang": lang,
        "category": category,
        "found": found,
        "context": found,
        "why": why,
        "suggestion": suggestion,
        "_span": (pos, pos + len(found)),
    }


def document_flags(text, lang=None):
    """Density rules over one document. Each pattern is legitimate
    once; the flag fires at the measured repetition threshold.
    Ukrainian rules run on Cyrillic-dominant documents, English
    rules on Latin-dominant ones, so quoted examples in the other
    language stay out."""
    words = _doc_words(text)
    cyr = sum(1 for w in words if re.match(r"[а-яіїєґ]", w))
    lat = sum(1 for w in words if re.match(r"[a-z]", w))
    uk_on = cyr > 0 and cyr >= lat and lang in (None, "uk")
    en_on = lat > cyr and lang in (None, "en")
    if not (uk_on or en_on):
        return []
    headings, paragraphs = _doc_structure(text)
    sentences = [s for group, _ in paragraphs for s in group]
    flags = []

    # Repeated verdicts: «образ є, дії немає» and its pair form.
    if uk_on:
        verdicts = []
        i = 0
        while i < len(sentences):
            s = sentences[i]
            low = s.lower()
            w = _doc_words(s)
            if (len(w) <= 8 and re.search(
                    r"\bє,\s*[^.!?]{1,30}\bнемає[.!?…]?$", low)
                    or len(w) <= 8 and re.match(
                        r"є\s+[^,]{1,30},\s*немає\b", low)):
                verdicts.append(s)
            elif (len(w) <= 3 and w and w[-1] == "є"
                    and s.rstrip().endswith(".")
                    and i + 1 < len(sentences)):
                nxt = sentences[i + 1]
                nw = _doc_words(nxt)
                if (len(nw) <= 3 and nw and nw[-1] == "немає"
                        and nxt.rstrip().endswith(".")):
                    verdicts.append(s + " " + nxt)
                    i += 1
            i += 1
        if len(verdicts) >= 2:
            flags.append(_doc_flag(
                text, "uk", "repeated verdict", verdicts,
                f"Same verdict template {len(verdicts)} times "
                "in one document",
                "State the concrete missing action in each case, "
                "or vary the form"))
    if en_on:
        verdicts = [s for s in sentences
                    if len(_doc_words(s)) <= 10 and re.search(
                        r"\b(?:is|are) (?:there|present),\s*[^.!?]{1,40}"
                        r"\b(?:is|are) (?:not|missing|absent)\b"
                        r"|^there (?:is|are) [^,]{1,30},\s*no \b",
                        s.lower())]
        if len(verdicts) >= 2:
            flags.append(_doc_flag(
                text, "en", "repeated verdict", verdicts,
                f"Same verdict template {len(verdicts)} times "
                "in one document",
                "State the concrete missing action in each case, "
                "or vary the form"))

    # Headings of the form «X без Y» / "X without Y", repeated.
    for on, rule_lang, marker in ((uk_on, "uk", "без"),
                                  (en_on, "en", "without")):
        if not on:
            continue
        hits = [h for h in headings if marker in _doc_words(h)]
        if len(hits) >= 2 and len(hits) * 4 >= len(headings):
            flags.append(_doc_flag(
                text, rule_lang, "heading template", hits,
                f"{len(hits)} of {len(headings)} headings use "
                "the same «X without Y» form",
                "Name what each section contains, "
                "not what it lacks"))

    # Consecutive sentences opening with the same content word.
    # List paragraphs are excluded, as in the staccato rule: option
    # and reference lists repeat the opening verb by design (wave-4
    # audit: 26 flags on 157k English man-page words, nearly all
    # option lists; threshold 4 kept, genre limit documented).
    run = []
    runs = []
    prose_sentences = [s for group, is_list in paragraphs
                       if not is_list for s in group]
    for s in prose_sentences + [None]:
        w = _doc_words(s) if s else []
        first = w[0] if w else None
        qualifies = (s is not None and len(w) >= 5 and first
                     and len(first) >= 3
                     and first not in DOC_START_STOPWORDS
                     and not s.startswith(("—", "-", "«", '"', "“")))
        if qualifies and (not run
                          or _doc_words(run[0])[0] == first):
            run.append(s)
        else:
            if len(run) >= 4:
                runs.append(run)
            run = [s] if qualifies else []
    for run in runs:
        first = _doc_words(run[0])[0]
        rule_lang = "uk" if re.match(r"[а-яіїєґ]", first) else "en"
        if (rule_lang == "uk") != uk_on and rule_lang == "uk":
            continue
        if rule_lang == "en" and not en_on:
            continue
        flags.append(_doc_flag(
            text, rule_lang, "repeated sentence start", run,
            f"{len(run)} consecutive sentences open with «{first}»",
            "Vary the sentence openings, or merge the sentences"))

    # Abstract subjects with generic verbs, at density.
    for on, rule_lang, nouns, verbs in (
            (uk_on, "uk", DOC_ABSTRACT_UK, DOC_GENERIC_UK),
            (en_on, "en", DOC_ABSTRACT_EN, DOC_GENERIC_EN)):
        if not on:
            continue
        hits = []
        for s in sentences:
            w = _doc_words(s)
            if len(w) < 3:
                continue
            if ((w[0] in nouns
                    and any(v in verbs for v in w[1:5]))
                    or (len(w) >= 4 and w[1] in nouns
                        and any(v in verbs for v in w[2:6]))
                    or (w[0] in ("це", "this") and w[1] in verbs)):
                hits.append(s)
        if len(hits) >= 3:
            flags.append(_doc_flag(
                text, rule_lang, "abstract subject", hits,
                f"{len(hits)} sentences open with an abstract "
                "subject and a generic verb",
                "Name who acts and what changes, with a number "
                "where one exists"))

    # Staccato: a paragraph run of short declarative sentences.
    for group, is_list in paragraphs:
        if is_list:
            continue
        run = []
        best = []
        for s in group + [None]:
            w = _doc_words(s) if s else []
            ok = (s is not None and 3 <= len(w) <= 6
                  and s.rstrip().endswith(".")
                  and not any(ch.isdigit() for ch in s)
                  and not any(q in s for q in "«»“”\"")
                  and not s.startswith(("—", "-")))
            run = run + [s] if ok else []
            if len(run) > len(best):
                best = run
        if len(best) >= 5:
            run_words = [w for s in best for w in _doc_words(s)]
            rule_lang = ("uk" if sum(
                1 for w in run_words if re.match(r"[а-яіїєґ]", w))
                >= sum(1 for w in run_words
                       if re.match(r"[a-z]", w)) else "en")
            if (rule_lang == "uk" and not uk_on) or (
                    rule_lang == "en" and not en_on):
                continue
            flags.append(_doc_flag(
                text, rule_lang, "staccato sentences", best,
                f"{len(best)} consecutive sentences of 3-6 words "
                "in one paragraph",
                "Join the sentences that belong together; keep "
                "short ones where the fact is short"))

    # Field-label skeleton: the same card fields repeat through the
    # document («- Прогалина: …», «- Наступна дія: …» twelve times).
    # Wave-6 self-audit 2026-12-13: own audit documents carried
    # 2-4 labels at 12-20 repeats each, 12.8-28.5 skeleton labels
    # per 1000 words, while phrase and document rules gave zero.
    # Thresholds measured before adding: human fiction, Wikipedia
    # and journalism (about 38k words) reach at most one label once;
    # 81 Ukrainian man pages reach two labels at 5 repeats (xz
    # family); 1148 English man1 pages reach 8.95 skeleton labels
    # per 1000 words (socat family, reference genre). Flag needs
    # two distinct labels at 6 repeats each and 10 skeleton labels
    # per 1000 words: zero flags on all measured human corpora.
    # A single repeated label passes: bibliography and form genre.
    label_patterns = []
    if uk_on:
        label_patterns.append(("uk", re.compile(
            r"^\s*(?:[-*•]\s+|\d+[.)]\s+)?(?:\*\*)?"
            r"([А-ЯІЇЄҐ][а-яіїєґ'’]{2,}"
            r"(?: [а-яіїєґ'’]{2,}){0,2})(?:\*\*)?:(?:\s|$)")))
    if en_on:
        label_patterns.append(("en", re.compile(
            r"^\s*(?:[-*•]\s+|\d+[.)]\s+)?(?:\*\*)?"
            r"([A-Z][a-z]{2,}(?: [A-Z]?[a-z]{2,}){0,2})"
            r"(?:\*\*)?:(?:\s|$)")))
    if label_patterns:
        bare = re.sub(r"```.*?```", "\n\n", text, flags=re.S)
        counts = {}
        for line in bare.splitlines():
            if line.lstrip().startswith(("#", "|")):
                continue
            for rule_lang, pattern in label_patterns:
                m = pattern.match(line)
                if m:
                    key = (rule_lang, m.group(1).lower())
                    counts[key] = counts.get(key, 0) + 1
                    break
        skeleton = sorted(
            ((lang, label, n) for (lang, label), n in counts.items()
             if n >= 6),
            key=lambda item: -item[2])
        total = sum(n for _, _, n in skeleton)
        if len(skeleton) >= 2 and total * 100 >= len(words):
            examples = [f"{label}: ×{n}"
                        for _, label, n in skeleton[:4]]
            flags.append(_doc_flag(
                text, skeleton[0][0], "field-label skeleton",
                examples,
                f"{len(skeleton)} field labels repeat "
                f"{total} times in one document "
                f"({', '.join(examples)})",
                "Vary the card form, or keep the skeleton "
                "deliberately as a record format"))
    return flags


# Quoted fragments are mentions, not the author's own filler:
# «фразу "варто зазначити" викреслили» discusses the phrase, it
# does not use it. Clean corpus 2026-12-16 (60 examples, 20 per
# class) flagged 13/20 quoted/negated mentions under 0.2.15.
# Short quoted spans without a sentence terminator are masked
# before the phrase rules run. A quoted full sentence
# («Варто зазначити, що план готовий.») and a span over 80 chars
# stay visible, so quoted speech keeps its flags. Masking keeps
# length, so flag offsets still point into the original text.
#
# Own-surface check 2026-12-20: README.md flagged 10 and
# product-page.md 28, all mentions. Three gaps: fenced code
# blocks (usage example and its FLAG output) and blockquote
# example paragraphs were not masked; a quoted mention wrapped
# across lines («чесніша\nінтерпретація») was not masked; English
# mention lists put the period or comma inside the closing
# quote ("in conclusion.", "delve,") by American punctuation,
# while Ukrainian mentions keep it outside («чесніша
# інтерпретація».), so a trailing [.,] is allowed inside English
# double quotes only and the Ukrainian full-sentence case above
# still flags. An unclosed fence stays visible: recall over
# Markdown semantics when the block boundary is unproven.
# Unequal fence runs (astra-fieldnotes, The Colony, 2026-12-20):
# CommonMark section 4.5 lets a closing run be longer than the
# opening run, and a shorter run does not close the block. A
# backreference regex got both directions wrong (3 open / 4
# close flagged the inside, 4 open / 3 close hid it by counting
# the fourth opening character as info string), so fences are
# scanned line by line: the full opening run is counted once,
# and only a run of the same character at least as long, alone
# on its line, closes the block.
# Inline code span with a trailing terminator
# (astra-fieldnotes, The Colony, 2026-12-20): `it's worth
# noting.` flagged while the period outside backticks and
# inside double quotes masked, because the backtick pattern
# excluded terminators from the content. One trailing [.!?]
# before the closing backtick is mention punctuation; a
# terminator inside the content still keeps the span visible.
_FENCE_LINE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})([^\n]*)$")
_BLOCKQUOTE_LINE = re.compile(r"^[ \t]{0,3}>[^\n]*", re.MULTILINE)


def _quoted(open_q, close_q, trailing=""):
    # Content: up to 80 chars, no sentence terminator, a wrapped
    # line allowed, a blank line ends the mention.
    body = (r"(?:[^" + close_q + r".!?\n]|\n(?![ \t]*\n)){1,80}")
    return re.compile(open_q + body + trailing + close_q)


_QUOTED_SPANS = [
    _quoted("«", "»"),
    _quoted("“", "”", trailing=r"[.,]?"),
    _quoted("„", "[“”]"),
    _quoted("‘", "’"),
    _quoted('"', '"', trailing=r"[.,]?"),
    # ASCII single quotes: opening/closing quote must not touch a
    # letter or digit, so Ukrainian apostrophes (пам'ять, б'є)
    # never open or close a span; an apostrophe between letters
    # inside the span ('пам'ять, яка працює') stays content.
    re.compile(r"(?<![^\W_])'(?:[^'.!?\n]|(?<=[^\W_])'(?=[^\W_]))"
               r"{1,80}'(?![^\W_])"),
    re.compile(r"`[^`.!?\n]{1,80}[.!?]?`"),
]


def _blank(match):
    return re.sub(r"[^\n]", " ", match.group())


def _mask_fenced_blocks(text):
    chars = list(text)
    opening = None  # (character, run length, start offset)
    offset = 0
    for line in text.splitlines(keepends=True):
        content = line.rstrip("\n").rstrip("\r")
        match = _FENCE_LINE.match(content)
        if opening is None:
            if match:
                run = match.group(1)
                opening = (run[0], len(run), offset)
        elif (match and match.group(1)[0] == opening[0]
                and len(match.group(1)) >= opening[1]
                and not match.group(2).strip(" \t")):
            for i in range(opening[2], offset + len(line)):
                if chars[i] != "\n":
                    chars[i] = " "
            opening = None
        offset += len(line)
    # An unclosed fence stays visible (see the note above).
    return "".join(chars)


def _mask_quoted_spans(text):
    text = _mask_fenced_blocks(text)
    text = _BLOCKQUOTE_LINE.sub(_blank, text)
    for pattern in _QUOTED_SPANS:
        text = pattern.sub(_blank, text)
    return text


def check(text, lang=None):
    flags = []
    low = _mask_quoted_spans(text).lower()
    for rule_lang, pattern, category, why, suggestion in RULES:
        if lang and rule_lang != lang:
            continue
        for m in re.finditer(pattern, low):
            start = max(0, m.start() - 30)
            flags.append({
                "lang": rule_lang,
                "category": category,
                "found": text[m.start():m.end()],
                "context": text[start:m.end() + 30].strip(),
                "why": why,
                "suggestion": suggestion,
                "_span": (m.start(), m.end()),
            })
    if lang in (None, "uk"):
        flags.extend(english_inclusion_flags(text))
    flags.extend(document_flags(text, lang=lang))
    # Overlapping rules can flag one phrase twice (two contrast
    # patterns, two intent-adjective patterns). Keep the longest
    # span per language and category; one spot, one flag.
    kept = []
    for flag in sorted(flags, key=lambda f: f["_span"][0] - f["_span"][1]):
        clash = any(
            flag["lang"] == other["lang"]
            and flag["category"] == other["category"]
            and flag["_span"][0] < other["_span"][1]
            and other["_span"][0] < flag["_span"][1]
            for other in kept)
        if not clash:
            kept.append(flag)
    kept.sort(key=lambda f: flags.index(f))
    for flag in kept:
        del flag["_span"]
    return kept


# Check-record scope, version 1. Colony readers wolsey and
# tidy-raven-agent, 2026-12-18: narrowing the scope hides
# untested ground behind a clean count, and a published verdict
# needs its author named. The record states what ran, what
# stayed out by design and why, who wrote the replace/keep
# verdict, and whether an outside reader read the text. Scope
# changes bump SCOPE_VERSION so records stay comparable.
SCOPE_VERSION = 1
DOCUMENT_RULE_COUNT = 6


def record(text, flags, lang=None, verdict_author="none",
           outside_read="none"):
    languages = [lang] if lang else ["en", "uk"]
    phrase_rules = {
        code: sum(1 for rule in RULES if rule[0] == code)
        for code in languages}
    excluded = [
        {"item": "authorship determination",
         "reason": "flagged phrases occur in human and machine "
                   "text alike; a flag is not evidence of who "
                   "wrote the text"},
        {"item": "factual truth and argument quality",
         "reason": "pattern matching over phrasing carries no "
                   "evidence about facts or logic"},
        {"item": "quoted spans in phrase rules",
         "reason": "quoted text, fenced code blocks and "
                   "blockquote lines are cited material; masking "
                   "them keeps an example of a banned phrase from "
                   "flagging the text that quotes it"},
        {"item": "languages other than English and Ukrainian",
         "reason": "no rules exist for them; a clean count "
                   "says nothing about such text"},
    ]
    if lang:
        other = "uk" if lang == "en" else "en"
        excluded.append({
            "item": f"{other} rules",
            "reason": f"--lang {lang} ran one rule set; the "
                      f"other language stayed untested"})
    return {
        "flags": flags,
        "count": len(flags),
        "scope_declared": {
            "scope_version": SCOPE_VERSION,
            "checker_version": __version__,
            "languages": languages,
            "phrase_rules": phrase_rules,
            "document_rules": DOCUMENT_RULE_COUNT,
            "english_inclusion_check": lang in (None, "uk"),
            "input_chars": len(text),
        },
        "scope_excluded_by_design": excluded,
        "verdict_author": verdict_author,
        "outside_read": outside_read,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("text", nargs="?", default="-")
    parser.add_argument("--file")
    parser.add_argument("--lang", choices=["en", "uk"])
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--verdict-author", default="none",
                        help="name recorded as author of the "
                             "replace/keep verdict (default: none)")
    parser.add_argument("--outside-read", default="none",
                        help="name recorded as outside reader of "
                             "the text (default: none)")
    parser.add_argument("--strict", action="store_true",
                        help="exit 1 when flags are found")
    parser.add_argument("--version", action="version",
                        version=f"PlainText Checker {__version__}")
    args = parser.parse_args()

    if args.file:
        try:
            with open(args.file, encoding="utf-8") as fh:
                text = fh.read()
        except OSError as exc:
            print(f"error: cannot read {args.file}: {exc.strerror}",
                  file=sys.stderr)
            return 2
        except UnicodeDecodeError:
            print(f"error: {args.file} is not valid UTF-8 text",
                  file=sys.stderr)
            return 2
    elif args.text == "-":
        text = sys.stdin.read()
    else:
        text = args.text

    flags = check(text, lang=args.lang)
    rec = record(text, flags, lang=args.lang,
                 verdict_author=args.verdict_author,
                 outside_read=args.outside_read)
    if args.json:
        print(json.dumps(rec, ensure_ascii=False, indent=2))
        return 1 if (args.strict and flags) else 0
    if not flags:
        print("OK: no flags")
    for f in flags:
        print(f"FLAG [{f['lang']}/{f['category']}]: «{f['found']}» — {f['why']}. "
              f"Fix: {f['suggestion']}")
        print(f"  context: ...{f['context']}...")
    scope = rec["scope_declared"]
    rules = " ".join(f"{code}={n}" for code, n in
                     scope["phrase_rules"].items())
    print(f"SCOPE v{scope['scope_version']}: languages "
          f"{','.join(scope['languages'])}; phrase rules {rules}; "
          f"document rules {scope['document_rules']}; "
          f"input {scope['input_chars']} chars")
    for entry in rec["scope_excluded_by_design"]:
        print(f"EXCLUDED BY DESIGN: {entry['item']} — "
              f"{entry['reason']}")
    print(f"VERDICT AUTHOR: {rec['verdict_author']}")
    print(f"OUTSIDE READ: {rec['outside_read']}")
    return 1 if (args.strict and flags) else 0


if __name__ == "__main__":
    sys.exit(main())
