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
"""
import argparse
import json
import re
import sys

__version__ = "0.2.17"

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
     r"|\bсправа не в [^,.!?;]{1,30}, справа в\b"
     r"|\bце не [^.!?;\n]{1,40}\.\s*це\b"
     r"|\bось у чому (?:справжн\w+|головн\w+|суть|сила|секрет|різниця)\b"
     # Paraphrase corpus 2026-12-16 06:23 (P07): contrast without
     # the «не X, а Y» form. A noun phrase between «стільки» and
     # the comma is required, so the plain quantity («купив не
     # стільки, скільки просили») and «стільки» alone pass.
     r"|\bне стільки [^,.!?;\n]{1,40}, скільки\b"
     r"|\bу своїй основі це про\b", "contrast filler",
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
     r"|(?:(?<=[.!?]\s)|(?<=\n)\s*|^)дійсно,",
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
    ("uk", r"\b(тисне|тиснуть|тиснув|тиснула|тиснули|тиснути|тиснутиме|тиснутимуть)\b"
     r"(?!\s+(кнопку|на кнопку|педаль|ручку|на педаль))", "metaphor verb",
     "«Тисне» means physical pressure",
     "Deadline: обмежує. Person: змушує, вимагає"),
    ("uk", r"\b(ріже|ріжуть|різав|різала|різати|різатиме|різатимуть)\b"
     r"(?!\s+(хліб|папір|тканину|метал|дріт|овочі|м'ясо))", "metaphor verb",
     "«Ріже» means cutting with a tool",
     "Budget: скорочує, зменшує. Options: відкидає"),
    # Construction object excepted 2026-12-15 (corpus 14:38, FP
    # C14): «стіна тримає дах» is literal load-bearing, same for
    # «балка тримає перекриття», «колона тримає навантаження».
    ("uk", r"\b(тримає|тримають|тримав|тримала|тримати|триматиме|триматимуть)\b"
     r"(?!\s+(у руках|в руках|за руку|книгу|телефон|інструмент|дитину"
     r"|дах|перекриття|стіну|балку|колону|конструкцію|навантаження|вагу)"
     r"|\s+[\w'’]+(?:\s+[\w'’]+)?\s+(?:в|у)\s+(?:правій\s+|лівій\s+)?руці\b)",
     "metaphor verb", "«Тримає» means holding with hands or force",
     "зберігає, обмежує, підтримує, as the meaning requires"),
    # Literal leading excepted (morphology corpus 2026-12-16, FP
    # C11/C16): animals («ведуть коня») and a path through a place
    # («дорога вела через ліс») pass; «веде до втрат» and «веде
    # через труднощі» still flag.
    ("uk", r"\b(веде|ведуть|вів|вела|вести|вестиме|вестимуть)\b"
     r"(?!\s+(журнал|розмову|облік|щоденник|записи|переговори|дитину|людину|автомобіль|машину|гру"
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
     r"(?:нових )?(?:можливостей|майбутнього|успіху|змін|розвитку|свободи|горизонтів)\b",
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
     r"|\bне варто забувати про (?:важливість|значення|роль|необхідність)\b",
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
     r"|революційн\w+ (?:підхід|рішення|технологі\w+|продукт)"
     r"|безшовн\w+ (?:досвід|інтеграці\w+|процес)"
     r"|ідеальне рішення для"
     r"|(?:розкри\w+|заді\w+|розблоку\w+) (?:\w+ )?потенціал\w*"
     r"|повний потенціал|(?:може|можуть) похвалитися"
     r"|підкреслюючи (?:свою|його|її|їхню|нашу) "
     r"(?:відданість|прихильність|готовність|рішучість)"
     r"|\bкомплексн\w+ (?:підхід|рішення|послуг\w*|обслуговування)\b"
     r"|\bіндивідуальн\w+ підхід\b|\bвисок\w+ якість\b|\bвисокої якості\b"
     r"|\bкоманд\w+ професіоналів\b|\bнаші професіонали\b"
     r"|\bінноваційн\w+ (?:сервіс|підхід|рішення|технологі\w+|продукт|платформ\w*)\b"
     r"|\bширок\w+ асортимент\w*\b"
     r"|\bспіввідношення ціни (?:та|і|й) якості\b",
     "marketing amplifier", "Claim without evidence",
     "Give the measured result"),
    # Empty headline verbs without a relative clause. Literal
    # opening of a window passes.
    # «Широкі» added 2026-12-14; spatial «перспективи на/вздовж»
    # (a literal view) passes, clean corpus FP 0/25.
    ("uk", r"відкрива\w+ (?:нові |широкі )?(?:можливості|шлях)\b"
     r"|відкрива\w+ (?:нові |широкі )?перспективи\b(?!\s+(?:на|вздовж)\b)"
     r"|важлив\w+ крок\w* на шляху до"
     r"|нових висот\b",
     "empty headline", "Headline cliche, no content",
     "Name the concrete possibility, action or result"),
    # Empty closing of an AI reply. A concrete contact instruction
    # passes.
    ("uk", r"сподіва\w+,? (?:що )?(?:ця інформація|це) (?:була|буде) корисн\w*"
     r"|не соромтеся звертатися"
     r"|якщо у вас виникнуть (?:питання|запитання)"
     r"|(?:^|\n\s*|[.!?…]\s*)це (?:лише|тільки) початок[.!?…]"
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
     r"|коротко кажучи(?=[,:])|як бачимо(?=,)|будемо (?:відвертими|чесні)(?=[,:]))",
     "meta filler", "Staging before the fact, announces instead of giving it",
     "Delete the staging, start with the fact"),
    # Vague authority: unnamed experts or studies carry the claim.
    ("uk", r"\bпровідні видання (?:відзначають|зазначають|пишуть|повідомляють)\b"
     r"|\b(?:експерти|фахівці|науковці|дослідники|аналітики) "
     r"(?:вважають|стверджують|кажуть|зазначають|попереджають),? що\b"
     r"|\bдослідження (?:показують|свідчать|доводять|підтверджують),? що\b",
     "vague authority", "Unnamed source carries the claim",
     "Name the source, or drop the attribution"),
    # Russian calques and bureaucratic passive.
    ("uk", r"\b(?:прийма\w+|прийнят\w+) участь\b|\bна протязі\b"
     r"|\b(?:має|мають|мало|мала|матиме|матимуть) місце\b"
     r"|\b(?:було )?прийнято рішення\b"
     r"|\bдан(?:ий|а|е) (?:підхід|метод|спосіб|випадок|момент|етап|варіант|сервіс|продукт|інструмент|текст|документ|проєкт|проект|розділ|пункт)\b"
     r"|(?<![а-яіїєґ'’])явля(?:ється|ються|вся|лася)\b"
     r"|\bу рамках (?:проєкту|програми|ініціативи|співпраці|роботи|діяльності|кампанії)\b"
     r"|\b[ув] кінці кінців\b|\bзгідно (?!з\b|із\b|зі\b)[а-яіїєґ']+"
     r"|\bслідуюч\w+\b|\bдіюч\w+ (?:закон|кодекс|норма)\b"
     r"|\bведуч\w+ фахів\w+\b|\bлюбий (?:варіант|спосіб)\b"
     r"|\bпо питанню\b|\b[ув] якості\b|,\s*так як\b"
     r"|\b[ув] залежності від\b|\bприйма\w+ (?:до уваги|міри)\b",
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
    ("uk", '\\bзамість\\b[^.!?]{1,60}\\b(?:отримуєте|отримаєте|отримуєш|отримаєш)\\b|\\bменше\\b[^.!?]{1,40}[—–-]\\s*більше\\b|\\bбільше\\b[^.!?]{1,40}[—–-]\\s*менше\\b|\\b(?:йдеться|ідеться|мова йде) про\\b[^.!?]{1,50},\\s*а не про\\b|\\b(?:справжн\\w+|головн\\w+) (?:цінність|суть|сила|секрет)\\b[^.!?]{0,40}\\b(?:ховається|полягає|глибше)\\b|\\bглибше,? ніж здається\\b|\\bісторія про (?:людей|тих)\\b[^.!?]{0,50}\\bза (?:цифрами|кадром|лаштунками|брендом|продуктом)\\b|\\bлюд\\w+ (?:які |хто )?(?:стоять )?за цифрами\\b', "contrast filler",
     "Contrast without a fact", "Say directly what the thing is, with a number"),
    ("uk", "(?m)(?:^|(?<=[.!?…]\\s)|(?<=\\n))\\s*(?:перш ніж (?:(?:перейти|переходити) до\\b|рухатися далі\\b)|якщо говорити (?:простіше|чесно|прямо)(?=,)|простіше кажучи(?=,)|якщо коротко(?=,)|отже,\\s*(?:розгляньмо|розглянемо|поговоримо|розберемо)\\b)|\\bзупинімося на (?:головному|цьому|деталях)\\b|\\b(?:важливо|варто|треба|слід) (?:розібратися|розібратись|зрозуміти|подивитися|подивитись|глянути) (?:в|у|на) (?:нюанс\\w+|детал\\w+|ситуаці\\w+|питанн\\w+|цьому)\\b|\\bрозгляньмо\\b[^.!?]{0,40}\\bз усіх боків\\b|\\b(?:варто|треба|слід) (?:подивитися|подивитись|глянути) (?:на [а-яіїєґ'’]+ )?ширше\\b|\\b(?:подивитися|подивитись|глянути) на (?:неї|це|ситуацію|питання|проблему) ширше\\b", "meta filler",
     "Staging instead of content", "Delete the staging, start with the fact"),
    ("uk", "\\b(?:влучн|цікав|глибок|слушн)\\w* (?:питання|запитання|тема|тему|теми|думка|думку)\\b|\\bприємно (?:про це )?(?:спілкуватися|поговорити|розмовляти)\\b|\\b(?:ваша|твоя) (?:цікавість|увага|підтримка|довіра)\\b[^.!?]{0,40}\\b(?:надихає|вражає|тішить|багато означає)\\b|\\bдякую за (?:довіру|підтримку|увагу)\\b[^.!?]{0,60}\\b(?:багато означає|завжди поруч|підтрим\\w+)\\b|\\bдля мене це багато означає\\b|\\bя завжди поруч\\b|\\b(?:яка|який|яке|які|що) (?:об['’]єднує|об['’]єднують|єднає)\\b|\\bнавколо спільних цінностей\\b|\\bдля тих, хто (?:цінує|любить|прагне|шукає|хоче)\\b[^.!?]{0,40}\\b(?:час|комфорт\\w*|якість|зручніст\\w+|свобод\\w+|розвиток|спокій)\\b|\\b(?:які|яка|який|що) (?:роблять|робить) (?:життя|світ|роботу|кожен день) (?:простіш\\w+|кращ\\w+|легш\\w+|зручніш\\w+|яскравіш\\w+)\\b|\\bжиття (?:простішим|кращим|легшим|зручнішим|яскравішим)\\b|\\bнадійний партнер\\b|\\bпартнер на шляху до\\b|\\bуспішного завтра\\b|\\bна шляху до (?:успіху|майбутнього|змін|розвитку|перемоги|успішного)\\b|\\bстворен\\w+ для (?:вашого |твого |вашої |твоєї )?(?:спокою|комфорту|зручності|впевненості|безпеки)\\b|\\bдля (?:вашого|твого) (?:спокою|комфорту|зручності)\\b", "empty praise",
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
    ("uk", "\\b(?:досвід\\w*|упевнен\\w+|впевнен\\w+|якіст\\w+|цінніст\\w+|довір\\w+|результат\\w*|обіцян\\w+|функці\\w+|процес\\w*|сервіс\\w*|підхід\\w*|рішенн\\w+|турбот\\w+|емоці\\w+|враженн\\w+|атмосфер\\w+|комфорт\\w*|зручніст\\w+|безпек\\w+|розвит\\w+|успіх\\w*|майбутн\\w+|люд\\w+|час\\w*|уваг\\w+|підтримк\\w+|спок\\w+|свобод\\w+|можливост\\w+|переваг\\w+|зміст\\w*|сенс\\w*|суть|суті|мовою|мову|мова)\\b[^.!?;]{0,40}, а не (?!(?:тільки|лише|просто)\\b)[а-яіїєґ'’]|, а не (?!(?:тільки|лише|просто)\\b)(?:[а-яіїєґ'’-]+ )?(?:досвід\\w*|упевнен\\w+|впевнен\\w+|якіст\\w+|цінніст\\w+|довір\\w+|результат\\w*|обіцян\\w+|функці\\w+|процес\\w*|сервіс\\w*|підхід\\w*|рішенн\\w+|турбот\\w+|емоці\\w+|враженн\\w+|атмосфер\\w+|комфорт\\w*|зручніст\\w+|безпек\\w+|розвит\\w+|успіх\\w*|майбутн\\w+|люд\\w+|час\\w*|уваг\\w+|підтримк\\w+|спок\\w+|свобод\\w+|можливост\\w+|переваг\\w+|зміст\\w*|сенс\\w*|суть|суті|мовою|мову|мова)\\b", 'contrast filler',
     'Reverse contrast «X, а не Y» around an abstract noun', 'Say directly what the thing is; keep only factual contrast'),
    ("uk", '\\b(?:це|сервіс|продукт|компанія|бренд|історія|проєкт|проект|платформа|застосунок|інструмент|рішення)\\s*(?:—|–|-)?\\s*про (?:людей(?!\\s+(?:похилого|старшого)\\s+віку|\\s+з\\s+(?:інвалідністю|особливими)|,\\s+(?:які|що|котрі)\\b)|людину|вас|тебе|кожного|кожну|емоції|почуття|довіру|турботу|комфорт|зручність|увагу)\\b', 'contrast filler',
     '«Про людей» claim without a fact', 'Name who gets what, with a number'),
    ("uk", '(?m)(?:^|(?<=[.!?…]\\s)|(?<=\\n))\\s*(?:(?:окремо )?(?:варто|треба|слід|потрібно) (?:зупинитися|спинитися|зупинитись|спинитись) на\\b|окремо (?:варто|треба|слід) (?:сказати|зазначити|згадати|наголосити|відзначити)\\b|коротко про (?:головне|основне|важливе|суттєве|ключове)\\s*[:—–-])', 'meta filler',
     'Staging instead of content', 'Delete the staging, start with the fact'),
    ("uk", '\\b(?:слушн|влучн|цікав|глибок|чудов|прекрасн|відмінн|гарн|хорош|цінн|важлив|сильн)\\w* (?:спостереження|зауваження|коментар|відгук|питання|запитання|думка|ідея|тема)\\b|\\bприємно (?:чути|бачити|читати) (?:такий |таку |таке |ці |ваш |твій |вашу |твою )?(?:відгук|слова|коментар|думку|питання|оцінку|підтримку)\\b|\\b(?:радий|рада|раді),? що\\b[^.!?]{0,50}\\b(?:інтерес\\w*|уваг\\w+|відгук\\w*|зацікавлен\\w+)\\b|\\bвиклика\\w+ (?:у вас |у тебе )?(?:такий |таку )?інтерес\\b|\\b(?:питання|запитання|спостереження|коментар|думка|відгук) (?:показує|свідчить про|демонструє) (?:глибок\\w+ |справжн\\w+ |чудов\\w+ )?(?:розуміння|знання|обізнаність|проникливість)\\b|\\b(?:мислите|думаєте|рухаєтеся|йдете|мислиш|думаєш) у (?:правильному|вірному) напрямку\\b|\\bтак тримати\\s*[!.]', 'empty praise',
     'Praise template without content', 'Delete'),
    ("uk", '\\b(?:технологі\\w+|рішення|продукт|сервіс|платформа|застосунок|інструмент) майбутнього\\b[^.!?]{0,30}\\b(?:вже|доступн\\w+|сьогодні|тут|тепер)\\b|\\b(?:якість|комфорт|зручність|смак|турбота|увага|сервіс),? (?:яку|який|яке|що) (?:відчуваєш|відчуваєте|помічаєш|помічаєте|відчутно|видно|чути)\\b|\\bвідкрийте для себе (?:нові |нових |нову )?(?:можливості|можливостей|світ|горизонти|перспективи|переваги|рівень|досвід|комфорт)\\b|\\bвідкрийте для себе\\b[^.!?]{0,30}\\bможливост\\w+\\b', 'empty headline',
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
    ("uk", r"\b(?:персональн|індивідуальн)\w* "
     r"(?:стратегі\w+|підхід|підходу|підході|підходом|рішенн\w+"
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
    ("uk", r"\b(?:унікальн|неймовірн|неперевершен|винятков|"
     r"феноменальн|бездоганн)\w* "
     r"(?:методик\w*|підход\w*|рішенн\w*|сервіс\w*|продукт\w*|"
     r"досвід\w*|результат\w*|ефект\w*|успіх\w*|якіст\w*|комфорт\w*|"
     r"можливост\w*|пропозиці\w*|турбот\w*|смак\w*|атмосфер\w*|магі\w*|"
     r"рівень|рівня|рівні|рівнем)\b(?![^.!?]*\d)"
     r"|\bсправжн\w* (?:прорив\w*|революці\w*|успіх\w*|турбот\w*|"
     r"якіст\w*|магі\w*|атмосфер\w*|смак\w*|комфорт\w*)\b(?![^.!?]*\d)"
     r"|\bмаксимальн\w* (?:турбот\w*|комфорт\w*|зручніст\w*|уваг\w*|"
     r"ефект\w*|результат\w*|якіст\w*)\b(?![^.!?]*\d)",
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
     r"|(?![^.!?]*?(?<![0-9a-zа-яіїєґ_])(?<!\d\.)(?:\d+(?:[.,]\d+)?\s?%|\d{4}\s+(?:клієнт\w*|покупц\w*|користувач\w*|компані\w*|підприємц\w*|продавц\w*|партнер\w*|людин\w*|осіб|відгук\w*|оцін\w*|менше|більше)|\d{1,3}|\d{5,}|(?:1[0-8]|2[1-9]|[03-9]\d)\d\d)(?![0-9a-zа-яіїєґ_])(?!\.\d))(?![^.!?]*\b(?:один|одна|одне|два|дві|три|чотири|п['’]ять|шість|сім|вісім|дев['’]ять|десять|одинадцять|дванадцять|тринадцять|чотирнадцять|п['’]ятнадцять|шістнадцять|сімнадцять|вісімнадцять|дев['’]ятнадцять|двадцять|тридцять|сорок|п['’]ятдесят|шістдесят|сімдесят|вісімдесят|дев['’]яносто|сто|двісті|триста|чотириста|п['’]ятсот|шістсот|сімсот|вісімсот|дев['’]ятсот)\b)\bнам\b(?:\s+\S+){1,4}?\s+довіряють\b(?:\s+\S+){0,3}?\s+(?:підприємц\w*|клієнт\w*|компані\w*|фірм\w*|покупц\w*|користувач\w*|власник\w*|продавц\w*|партнер\w*)\b",
     "vague authority",
     "Social proof or authority claimed without a source or number",
     "Name the source, or give the counted number"),

    # English rules
    ("en", r"not just .{1,40}, but ", "contrast filler",
     "Contrast without a fact", "Say directly what the thing is"),
    ("en", r"it's not .{1,30}, it's ", "contrast filler",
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
    ("en", r"great question|happy to help|glad you asked", "empty praise",
     "Praise without content", "Delete"),
    ("en", r"delv\w*|tapestry|landscape of\b|realm of\b|ever-evolving|fast-paced world"
     r"|(?:digital|business|media|political) landscape"
     r"|foster\w* (?:collaboration|innovation|growth|creativity|a sense|community|development|learning)"
     r"|harness\w* (?:the )?(?:power|technology|data|energy|potential)"
     r"|navigat\w+ (?:the |a )?(?:complexities|challenges|challenge|landscape)"
     r"|underscor\w+ the (?:importance|value|need|significance|role)"
     r"|embark\w* on (?:a|the) (?:\w+ )?(?:journey|project|path|mission|adventure|quest)"
     r"|highlight\w* the (?:importance|value|need|significance|role)"
     r"|unlock\w* (?:the|your|its|their|our|new) (?:full )?(?:potential|opportunities|possibilities)"
     r"|a testament to|pav\w+ the way|shed\w* light on"
     r"|plays? a (?:crucial|vital|pivotal|key) role",
     "template word", "Overused AI-template wording", "Use the plain word for the thing"),
    ("en", r"leverage|utilize|facilitate|streamline|elucidat\w*|endeavor\w*|encompass\w*",
     "inflated verb", "Inflated verb for a simple action",
     "use, help, simplify, as the meaning requires"),
    ("en", r"in today's .{1,30} world|in the world of"
     r"|in an? (?:ever-changing|rapidly changing|constantly changing) world",
     "template opening", "Template opening", "Start with the fact"),
    ("en", r"game-changer|cutting-edge|revolutionary|seamless|robust solution"
     r"|a rich (?:history|heritage|tradition)",
     "marketing amplifier", "Claim without evidence", "Give the measured result"),
    ("en", r"furthermore|moreover|additionally,",
     "connector filler", "Connector that adds no relation",
     "Delete, or state the actual relation"),
    ("en", r"hits harder|punches above", "word meaning",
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
_QUOTED_SPANS = [
    re.compile(r"«[^».!?\n]{1,80}»"),
    re.compile(r"“[^”.!?\n]{1,80}”"),
    re.compile(r"„[^“”.!?\n]{1,80}[“”]"),
    re.compile(r"‘[^’.!?\n]{1,80}’"),
    re.compile(r'"[^".!?\n]{1,80}"'),
    # ASCII single quotes: opening/closing quote must not touch a
    # letter or digit, so Ukrainian apostrophes (пам'ять, б'є)
    # never open or close a span; an apostrophe between letters
    # inside the span ('пам'ять, яка працює') stays content.
    re.compile(r"(?<![^\W_])'(?:[^'.!?\n]|(?<=[^\W_])'(?=[^\W_]))"
               r"{1,80}'(?![^\W_])"),
    re.compile(r"`[^`.!?\n]{1,80}`"),
]


def _mask_quoted_spans(text):
    for pattern in _QUOTED_SPANS:
        text = pattern.sub(lambda m: " " * len(m.group()), text)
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("text", nargs="?", default="-")
    parser.add_argument("--file")
    parser.add_argument("--lang", choices=["en", "uk"])
    parser.add_argument("--json", action="store_true")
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
    if args.json:
        print(json.dumps({"flags": flags, "count": len(flags)},
                         ensure_ascii=False, indent=2))
        return 1 if (args.strict and flags) else 0
    if not flags:
        print("OK: no flags")
    for f in flags:
        print(f"FLAG [{f['lang']}/{f['category']}]: «{f['found']}» — {f['why']}. "
              f"Fix: {f['suggestion']}")
        print(f"  context: ...{f['context']}...")
    return 1 if (args.strict and flags) else 0


if __name__ == "__main__":
    sys.exit(main())
