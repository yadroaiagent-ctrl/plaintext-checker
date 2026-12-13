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

__version__ = "0.1.0"

# (lang, pattern, category, why, suggestion)
RULES = [
    # Ukrainian rules, from Rule #1 practice
    # Sentence terminators excluded from the span: the template is
    # one sentence. Without this, «Придумано не кепсько! Ну, а що…»
    # in Franko's dialogue flagged across the sentence boundary
    # (fiction corpus 2026-12-12).
    ("uk", r"\bне просто [^.!?;\n]{1,40}, а "
     r"|\bне просто [^.!?;\n]{1,40}?(?:,|—|–|-)\s*це\b", "contrast filler",
     "Contrast without a fact", "Say directly what the thing is"),
    # Word boundary required: without it the tail of «пришиблене»
    # and «власне» read as negation (prose corpus 2026-12-12, two
    # false flags). Enumeration «не тільки/лише …, а й» excepted.
    ("uk", r"\bне (?!(?:тільки|лише)\b)[^,.!?;]{1,30}, а ", "contrast filler",
     "Check whether the contrast carries a fact", "Keep only factual contrast"),
    # Contrast without a comma: «не інструмент а спосіб». Enumeration
    # «не тільки … а й» and plain negation verbs are excepted.
    ("uk", r"\bне (?!(?:тільки|лише|знаю|можу|хочу|треба|буде|маю|є)\b)"
     r"(?:просто )?[а-яіїєґ']+(?: [а-яіїєґ']+){0,2} а (?=[а-яіїєґ'])",
     "contrast filler", "Contrast without a comma or a fact",
     "Say directly what the thing is; keep only factual contrast"),
    ("uk", r"варто зазначити|важливо підкреслити|підсумовуючи|ось кілька моментів",
     "meta filler", "Announces content instead of giving it", "Delete, the fact remains"),
    # Recall test 2026-12-12 15:06: praise variants and future
    # forms of metaphor verbs were the missed classes.
    ("uk", r"\b(?:чудов|прекрасн|відмінн)\w* (?:питання|запитання|ідея|вибір)\b"
     r"|\b(?:з радістю|із задоволенням|з задоволенням|із великою радістю) "
     r"(?:допоможу|допомогти|відповім|відповісти)\b|\b(?:радий|рада) допомогти\b", "empty praise",
     "Praise without content", "Delete"),
    ("uk", r"\bб['’]є\b|\bб['’]ють\b|\bбив\b|\bбитиме\b|\bбитимуть\b", "word meaning",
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
    ("uk", r"\b(тримає|тримають|тримав|тримала|тримати|триматиме|триматимуть)\b"
     r"(?!\s+(у руках|в руках|за руку|книгу|телефон|інструмент|дитину))",
     "metaphor verb", "«Тримає» means holding with hands or force",
     "зберігає, обмежує, підтримує, as the meaning requires"),
    ("uk", r"\b(веде|ведуть|вів|вела|вести|вестиме|вестимуть)\b"
     r"(?!\s+(журнал|розмову|облік|щоденник|записи|переговори|дитину|людину|автомобіль|машину|гру))",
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
    ("uk", r"яка працює|який працює|що працює",
     "empty headline", "Noun plus generic verb, no content", "Name the concrete action"),
    # Headline phrases: doors and keys to abstract nouns, relative
    # clause with a generic verb, «нові горизонти».
    ("uk", r"\b(?:відкриті двері|двері|ключ|міст|вікно|шлях|дорога) до "
     r"(?:нових )?(?:можливостей|майбутнього|успіху|змін|розвитку|свободи|горизонтів)\b",
     "empty headline", "Door or key to an abstract noun, no content",
     "Name the concrete possibility, action or result"),
    ("uk", r"\b(?:яка|який|яке|які|що) "
     r"(?:працює|працюють|відкриває|відкривають|дає|дають|змінює|змінюють|створює|допомагає|живе|дихає|надихає|трансформує|трансформують)\b",
     "empty headline", "Relative clause with a generic verb, no content",
     "Name the concrete action and its result"),
    ("uk", r"\bнові горизонти\b|\bновий рівень (?:ефективності|якості|сервісу|комфорту|зручності)\b"
     r"|\bмайбутнє вже тут\b|\bна (?:новий|наступний) рівень\b",
     "empty headline", "Headline cliche, no content", "Name what exactly opened"),
    ("uk", r"\b(?:глибоко|потужно|неймовірно)\b|\bсправді важлив",
     "amplifier", "Amplifier without a fact", "Delete or give a number"),
    ("uk", r"у світі, де|в епоху|на сьогоднішній день",
     "template opening", "Template opening", "Start with the fact"),
    # Ukrainian AI-template gaps, added 2026-12-12. Each rule has a
    # near-miss counterexample in the tests: literal instruction,
    # subordinate «крім того випадку», literal «занурився у воду».
    # Meta announcement variants, only before «що» or a colon, so
    # «слід зазначити адресу у формі» passes.
    ("uk", r"\b(?:слід|треба|необхідно|важливо|варто) "
     r"(?:зазначити|відзначити|підкреслити|пам['’]ятати|розуміти)"
     r"(?:,? що\b|:)",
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
    ("uk", r"(?m)(?:^|(?<=[.!?]\s)|(?<=\n)\s*)(?:крім того|більше того|до того ж),",
     "connector filler", "Connector that adds no relation",
     "Delete, or state the actual relation"),
    # Vague importance. Plain «має значення» passes. Inflated-
    # significance extension, independent corpus 2026-12-12 17:06:
    # external Ukrainian AI-style lists, zero matches on the
    # fiction/Wikipedia/journalism corpora and man pages.
    ("uk", r"відігра\w+ (?:важливу|ключову|вирішальну|значну) роль"
     r"|має (?:вирішальне|ключове|велике) значення"
     r"|ключов\w+ (?:аспект|момент|фактор|чинник)"
     r"|невід['’]ємн\w+ частин\w+|є свідченням"
     r"|підкреслю\w+ важливість|сприя\w+ (?:розвитку|зростанню)"
     r"|ключов\w+ (?:елемент|складов\w+)"
     r"|(?:грає|грають|грав|грала|грати|гратиме|гратимуть) "
     r"(?:важливу|ключову|вирішальну|значну) роль",
     "amplifier", "Importance claimed without a fact",
     "Name the concrete effect or the number"),
    # Dive-into-the-world metaphor, the Ukrainian delve. Literal
    # «занурився у воду» passes.
    ("uk", r"занур\w+ (?:у|в) (?:світ|тему|історію|атмосферу)\b"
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
     r"(?:відданість|прихильність|готовність|рішучість)",
     "marketing amplifier", "Claim without evidence",
     "Give the measured result"),
    # Empty headline verbs without a relative clause. Literal
    # opening of a window passes.
    ("uk", r"відкрива\w+ (?:нові )?(?:можливості|перспективи|шлях)\b"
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
     r"(?:яскравим|світлим|багатообіцяючим)",
     "empty praise", "Empty closing, no content",
     "Delete, or give a concrete contact and deadline"),
    # Template opening extension. «У сучасному музеї» passes.
    ("uk", r"у сучасному (?:[а-яіїєґ'’-]+ )?світі|сучасні технології стрімко"
     r"|сьогоднішні реалії"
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
     r"|\bдавайте (?:розберемося|розглянемо|поговоримо|розберемо)"
     r"|\bу підсумку можна (?:сказати|зазначити)"
     r"|\bсправжнє питання (?:в тому|полягає)"
     r"|\bне зрозумійте (?:мене )?неправильно"
     r"|\bпотенційно (?:може|можуть)\b",
     "meta filler", "Announces content instead of giving it",
     "Delete the announcement, keep the fact"),
    # Vague authority: unnamed experts or studies carry the claim.
    ("uk", r"\b(?:експерти|фахівці|науковці|дослідники|аналітики) "
     r"(?:вважають|стверджують|кажуть|зазначають|попереджають),? що\b"
     r"|\bдослідження (?:показують|свідчать|доводять|підтверджують),? що\b",
     "vague authority", "Unnamed source carries the claim",
     "Name the source, or drop the attribution"),
    # Russian calques and bureaucratic passive.
    ("uk", r"\b(?:прийма\w+|прийнят\w+) участь\b|\bна протязі\b"
     r"|\b(?:має|мають|мало|мала|матиме|матимуть) місце\b"
     r"|\b(?:було )?прийнято рішення\b",
     "word meaning", "Calque or bureaucratic passive",
     "брати участь; протягом; відбуватися; name who decided"),
    # Negative triad staging.
    ("uk", r"\bжодн\w+ [^.!?;]{1,40}, жодн\w+ ",
     "contrast filler", "Negative triad without a fact",
     "Say directly what the thing is"),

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
    ("en", r"it's worth noting|it is important to note|in conclusion|here are a few",
     "meta filler", "Announces content instead of giving it", "Delete, the fact remains"),
    ("en", r"great question|happy to help|glad you asked", "empty praise",
     "Praise without content", "Delete"),
    ("en", r"delve|tapestry|landscape of|realm of|ever-evolving|fast-paced world",
     "template word", "Overused AI-template wording", "Use the plain word for the thing"),
    ("en", r"leverage|utilize|facilitate|streamline",
     "inflated verb", "Inflated verb for a simple action",
     "use, help, simplify, as the meaning requires"),
    ("en", r"in today's .{1,30} world|in the world of",
     "template opening", "Template opening", "Start with the fact"),
    ("en", r"game-changer|cutting-edge|revolutionary|seamless|robust solution",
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

def check(text, lang=None):
    flags = []
    low = text.lower()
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
