#!/usr/bin/env python3
"""Tests for PlainText Checker. Run: python3 -m unittest discover -s tests -v"""
import json
import pathlib
import subprocess
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import text_tool  # noqa: E402

TOOL = str(pathlib.Path(__file__).resolve().parent.parent / "text_tool.py")


def categories(text, lang=None):
    return [f["category"] for f in text_tool.check(text, lang=lang)]


class EnglishRules(unittest.TestCase):
    def test_filler_sentence_flags(self):
        cats = categories(
            "It's worth noting that this is not just a tool, "
            "but a game-changer for the ever-evolving landscape.")
        self.assertIn("meta filler", cats)
        self.assertIn("contrast filler", cats)
        self.assertIn("marketing amplifier", cats)
        self.assertIn("template word", cats)

    def test_clean_english_passes(self):
        self.assertEqual(categories(
            "The checker flags filler phrases and suggests plain "
            "replacements. It runs from the command line."), [])

    def test_word_meaning_metaphor(self):
        self.assertIn("word meaning",
                      categories("This argument hits harder than mine."))


class UkrainianRules(unittest.TestCase):
    def test_filler_sentence_flags(self):
        cats = categories(
            "Варто зазначити, що рідкісна річ б'є сильніше, а твоя "
            "інтерпретація чесніша за мою відповідь.")
        self.assertIn("meta filler", cats)
        self.assertIn("word meaning", cats)

    def test_metaphor_verbs_flag(self):
        cats = categories(
            "Строк тисне, план ріже бюджет, страх тримає в рамці, "
            "а звичка веде до втрат.")
        self.assertEqual(cats.count("metaphor verb"), 4)

    def test_literal_verbs_pass(self):
        self.assertEqual(categories(
            "Він тисне кнопку, ріже хліб, тримає книгу в руках "
            "і веде журнал рішень."), [])

    def test_overlapping_rules_flag_once(self):
        cats = categories(
            "Це не просто інструмент, а пам'ять, яка працює. "
            "Твоя інтерпретація чесніша за мою відповідь.")
        self.assertEqual(cats.count("contrast filler"), 1)
        self.assertEqual(cats.count("empty headline"), 1)
        self.assertEqual(cats.count("word meaning"), 1)

    def test_enumeration_passes(self):
        # RULES.md promises «не тільки … а й» passes clean.
        self.assertEqual(categories("Він не тільки читає, а й пише."), [])
        self.assertEqual(categories("Вона не лише співає, а й танцює."), [])

    def test_cleaned_examples_pass(self):
        # The "after" texts in examples/before-after.md must be clean.
        self.assertEqual(categories(
            "Строк обмежує час на рішення, план скорочує бюджет, "
            "страх помилки обмежує вибір; звичка спричиняє втрати. "
            "Твоя інтерпретація точніша, а я вважав ліміт "
            "фіксованою стелею."), [])

    def test_word_boundary_no_flag_inside_word(self):
        # Prose corpus 2026-12-12: the tail of «пришиблене» and
        # «власне» read as negation without a word boundary.
        self.assertEqual(categories(
            "Око пришиблене було стрілою, а друге дивилось убік."), [])
        self.assertEqual(categories(
            "Записки у власне назві, а видавництво пише інакше."), [])
        # Plain contrast with a comma still flags.
        self.assertIn("contrast filler", categories(
            "Це не інструмент, а спосіб мислення."))

    def test_contrast_no_flag_across_sentence_boundary(self):
        # Fiction corpus 2026-12-12 (Franko, «Сон князя Святослава»):
        # the span crossed «!» into the next sentence and flagged
        # dialogue with no contrast in it.
        self.assertEqual(categories(
            "Придумано не кепсько! Ну, а що якби про це дізналися?"), [])
        self.assertEqual(categories(
            "Це не просто інструмент! Ну, а спосіб лишається."), [])
        # Same-sentence contrast still flags.
        self.assertIn("contrast filler", categories(
            "Це не просто інструмент, а спосіб мислення."))

    def test_proper_name_species_and_quote_pass(self):
        # Prose corpus 2026-12-12: 45 of 45 english-inclusion flags
        # were false. Only all-lowercase Latin words flag now.
        self.assertEqual(categories(
            "Пишуть Kyiv замість Kiev, ціанобактерії "
            "Gloeobacter violaceus відомі науці."), [])
        self.assertEqual(categories(
            "Вислів «dealing with the past» обговорюють у статті "
            "про пам'ять."), [])

    def test_intent_adjective_about_person_passes(self):
        cats = categories("Вона чесна людина і смілива у вчинках.")
        self.assertNotIn("word meaning", cats)


class UkrainianAiTemplates20261212(unittest.TestCase):
    """Eight Ukrainian rules added 2026-12-12. Each: a typical
    AI-template example that must flag in its category, a near-miss
    counterexample that must pass clean."""

    CASES = [
        ("meta filler",
         "Важливо розуміти, що ціна залежить від строку.",
         "Слід зазначити адресу отримувача у формі."),
        ("meta filler",
         "Важливо розуміти різницю між цими підходами.",
         "Необхідно підкреслити заголовок олівцем."),
        ("meta filler",
         "Необхідно підкреслити значення цього факту.",
         "Важливо розуміти правила гри перед матчем."),
        ("connector filler",
         "Ціна зросла. Крім того, строк скоротився.",
         "Крім того випадку, інших помилок не було."),
        ("amplifier",
         "Освіта відіграє ключову роль у розвитку суспільства.",
         "Ціна має значення для покупця з бюджетом 500 гривень."),
        ("amplifier",
         "Технології є невід’ємною частиною повсякденного життя.",
         "Добриво сприяє росту рослин на двадцять відсотків."),
        ("amplifier",
         "Цей крок підкреслює важливість співпраці між відділами.",
         "Він підкреслює заголовок олівцем."),
        ("template word",
         "Зануртеся у світ сучасних технологій.",
         "Він занурився у воду і поплив до берега."),
        ("marketing amplifier",
         "Цей застосунок змінює правила гри для редакторів.",
         "Суддя пояснив правила гри перед матчем."),
        ("empty headline",
         "Сервіс відкриває нові можливості для авторів.",
         "Вона відкриває вікно і впускає повітря."),
        ("empty praise",
         "Сподіваюся, ця інформація була корисною.",
         "Якщо питання про оплату, напишіть бухгалтеру до п'ятниці."),
        ("template opening",
         "У сучасному світі технології змінюються щодня.",
         "У сучасному музеї експонати лежать під склом."),
    ]

    def test_examples_flag(self):
        for category, example, _ in self.CASES:
            with self.subTest(category=category):
                self.assertIn(category, categories(example))

    def test_counterexamples_pass(self):
        for category, _, counterexample in self.CASES:
            with self.subTest(category=category):
                self.assertEqual(categories(counterexample), [])


class MixedLanguage(unittest.TestCase):
    """Regression: one Cyrillic word used to flag every English word
    on the page as an inclusion."""

    def test_ukrainian_quote_in_english_prose(self):
        cats = categories(
            "This page explains the Ukrainian word «зачіпає» "
            "in plain English text for editors.")
        self.assertNotIn("english inclusion", cats)

    def test_english_word_in_ukrainian_sentence(self):
        cats = categories("Це seamless рішення для команди проєкту.")
        self.assertIn("english inclusion", cats)

    def test_mixed_document_per_sentence(self):
        text = ("This draft is clean and plain.\n"
                "Це seamless рішення для команди і це помилка.\n"
                "The Ukrainian example «зачіпає» stays a quotation here.")
        inclusions = [f for f in text_tool.check(text)
                      if f["category"] == "english inclusion"]
        self.assertEqual([f["found"] for f in inclusions], ["seamless"])

    def test_wrapped_ukrainian_fragment_in_english(self):
        text = ("Metaphor verbs in the literal sense, such as\n"
                "«строк тисне» and «план ріже бюджет». Literal use passes.")
        self.assertNotIn("english inclusion", categories(text))

    def test_allowlisted_term_passes(self):
        cats = categories("Скрипт на Python перевіряє чернетку перед відправкою.")
        self.assertNotIn("english inclusion", cats)

    def test_code_span_ignored(self):
        cats = categories("Запусти `text_tool.py --strict` перед публікацією тексту.")
        self.assertNotIn("english inclusion", cats)

    def test_repeated_term_flagged_once(self):
        # Corpus measurement 2026-12-12: repeated command names gave
        # thousands of duplicate flags on Ukrainian man pages.
        text = ("Це seamless рішення. Друге seamless рішення також "
                "тут. Третє seamless рішення завершує приклад.")
        inclusions = [f for f in text_tool.check(text)
                      if f["category"] == "english inclusion"]
        self.assertEqual([f["found"] for f in inclusions], ["seamless"])

    def test_option_and_acronym_pass(self):
        cats = categories(
            "Параметр --verbose і межа memlimit-compress, контроль CRC "
            "у цьому реченні лишаються термінами.")
        self.assertNotIn("english inclusion", cats)

    def test_variant_b_short_sequences(self):
        # Task 28: one or two Latin words flag only from the
        # template list; technical names and plain words pass,
        # a three-word sequence flags per word.
        for text in ("Ядро kernel і socket, file descriptor та "
                     "опція --unlock описані у довідці докладно.",
                     "Я treated ліміт як фіксовану стелю."):
            self.assertNotIn("english inclusion", categories(text))
        inclusions = [f for f in text_tool.check(
            "Він назвав це game changer учора ввечері.")
            if f["category"] == "english inclusion"]
        self.assertEqual([f["found"] for f in inclusions],
                         ["game changer"])
        inclusions = [f for f in text_tool.check(
            "Це дає seamless user experience для команди.")
            if f["category"] == "english inclusion"]
        self.assertEqual([f["found"] for f in inclusions],
                         ["seamless", "user", "experience"])

    def test_task29_business_anglicisms(self):
        # Task 29: 16 entries added after a zero-hit re-measure on
        # the man and prose corpora. Mid-sentence lowercase forms
        # flag.
        for text, found in (
                ("Команда знову зірвала deadline на два дні.",
                 "deadline"),
                ("Ми зібрали feedback і нічого не змінили.",
                 "feedback"),
                ("Ми дотримуємося best practices у комунікації.",
                 "best practices"),
                ("Мовчання treated as згода.", "treated as")):
            inclusions = [f for f in text_tool.check(text)
                          if f["category"] == "english inclusion"]
            self.assertEqual([f["found"] for f in inclusions],
                             [found])
    def test_task30_capitalized_and_singular(self):
        # Task 30: capitalized list entries at sentence start flag,
        # headings, colon labels and document names pass; singular
        # insight, stakeholder, challenge flag, challenge only
        # outside an authentication context.
        for text, found in (
                ("Onboarding нового працівника триває тиждень.",
                 "Onboarding"),
                ("Roadmap на квартал уже затверджено.", "Roadmap"),
                ("Key takeaways зустрічі записані нижче.",
                 "Key takeaways"),
                ("Bottleneck процесу — ручна перевірка.",
                 "Bottleneck"),
                ("Цей insight допоможе краще зрозуміти клієнта.",
                 "insight"),
                ("Кожен stakeholder отримав листа вчора.",
                 "stakeholder"),
                ("Це challenge для команди.", "challenge")):
            inclusions = [f for f in text_tool.check(text)
                          if f["category"] == "english inclusion"]
            self.assertEqual([f["found"] for f in inclusions],
                             [found], text)
        for text in ("## Roadmap\n\nТекст далі йде тут.",
                     "Roadmap: план на квартал",
                     "Ми затвердили Roadmap.",
                     "Impact Report опубліковано.",
                     "Roadmap 2026 затверджено радою.",
                     "Roadmap\n\nПлан на квартал уже готовий.",
                     "Отримали challenge від сервера.",
                     "ACME challenge підтверджує домен власника.",
                     "Механізм challenge-response описано "
                     "у протоколі докладно."):
            self.assertNotIn("english inclusion", categories(text),
                             text)



class IndependentCorpus20261213(unittest.TestCase):
    """Recall classes 2026-12-13: independent corpus 11/40 to 35/40,
    zero new false flags on the human corpora. See
    checker-recall-2026-12-13-1306.md in the work journal."""

    def test_new_classes_flag(self):
        for text, cat in (
                ("Це не просто інструмент, це партнер.", "contrast filler"),
                ("У сучасному стрімкому світі бізнес потребує рішень.",
                 "template opening"),
                ("Це ключовий елемент стратегії компанії.", "amplifier"),
                ("Експерти вважають, що ринок зростатиме.",
                 "vague authority"),
                ("Дослідження показують, що швидкість важлива.",
                 "vague authority"),
                ("Платформа допоможе розкрити потенціал команди.",
                 "marketing amplifier"),
                ("Застосунок може похвалитися зручним інтерфейсом.",
                 "marketing amplifier"),
                ("Курс допоможе вивести навички на новий рівень.",
                 "empty headline"),
                ("У цій статті ми розглянемо способи економії.",
                 "meta filler"),
                ("Давайте розберемося, чому ціна зросла.", "meta filler"),
                ("Це лише початок.", "empty praise"),
                ("Майбутнє виглядає яскравим!", "empty praise"),
                ("Учасники приймають участь у конференції.",
                 "word meaning"),
                ("Ціни зростали на протязі року.", "word meaning"),
                ("Жодної води, жодного жаргону, тільки результат.",
                 "contrast filler")):
            self.assertIn(cat, categories(text), text)

    def test_counterexamples_pass(self):
        for text in (
                "Він грає роль Гамлета у виставі театру.",
                "Експерти Інституту економіки вважають, що ринок зростатиме.",
                "Дослідження 2024 року показують зростання на 5 відсотків.",
                "Потенціал батареї становить п'ять вольт.",
                "У цій статті наведено таблицю цін за грудень.",
                "Давайте підемо додому пішки.",
                "Це 2010 рік, і це тільки початок, до 2020 року частка зросла.",
                "Учасники беруть участь у конференції, ціни зростали протягом року.",
                "Жодної води в пляшці не лишилося."):
            self.assertEqual(categories(text), [], text)


class ScenicOpenings20261214(unittest.TestCase):
    """Scenic openings at sentence start, added 2026-12-14 after
    three corpora missed only this class (5/5, 2/2, 4/4 of the
    misses) and the forms measured zero in 130329 words of human
    Ukrainian text. Corpus sentences: wake-2026-12-14-0223-p2.md
    and checker-corpus-2026-12-13-2338.md in the work journal."""

    def test_scenic_openings_flag(self):
        for text in (
                "Давайте чесно: люди не читають інструкцій.",
                "Правда в тому, що ринок змінився назавжди.",
                "Коротко кажучи, проєкт потребує ще двох тижнів.",
                "Ось що важливо знати про нову версію.",
                "Правда в тому, що більшість команд просто не має часу на це.",
                "Ось що треба знати перед стартом проєкту цієї весни.",
                "Ось що варто знати про строки доставки замовлень.",
                "Ціна зросла у грудні. Правда в тому, що попит упав.",
                "Перший абзац про ціни.\nКоротко кажучи: строк зсунуто."):
            self.assertIn("meta filler", categories(text), text)

    def test_literal_uses_pass(self):
        for text in (
                "Правда в тому розділі описана на сторінці десять.",
                "Ось що треба зробити до п'ятниці: замінити підшипник.",
                "Давайте чесно обговоримо бюджет на нараді у вівторок.",
                "Коротко кажучи про погоду, синоптик назвав цифри тижня.",
                "Він, коротко кажучи, відмовився від пропозиції вчора."):
            self.assertEqual(categories(text), [], text)


class DocumentRules(unittest.TestCase):
    # Thresholds measured 2026-12-13 on human corpora (fiction,
    # Wikipedia, journalism, man pages): zero flags at these counts.
    def test_repeated_verdict_flagged(self):
        cats = categories(
            "Образ є, дії немає. Текст звучить рівно щодня. "
            "Стиль є, голосу немає.")
        self.assertIn("repeated verdict", cats)

    def test_single_verdict_ok(self):
        self.assertEqual(categories(
            "Образ є, дії немає. Автор додав сцену з дією далі."), [])

    def test_verdict_pair_flagged(self):
        cats = categories(
            "Образ є. Дії немає. Текст довгий і рівний тут. "
            "Стиль є. Голосу немає.")
        self.assertIn("repeated verdict", cats)

    def test_heading_template_flagged(self):
        cats = categories(
            "## Образ без дії\n\nТекст про образ і сцену тут.\n\n"
            "## Стиль без голосу\n\nТекст про стиль і голос тут.\n\n"
            "## Ціни\n\nЦіна становить дванадцять доларів щомісяця.")
        self.assertIn("heading template", cats)

    def test_single_without_heading_ok(self):
        self.assertEqual(categories(
            "## Місто без річки\n\nМісто стоїть на пагорбі над долиною.\n\n"
            "## Ціни\n\nЦіна становить дванадцять доларів щомісяця."), [])

    def test_repeated_sentence_start_flagged(self):
        cats = categories(
            "Читач бачить рівну поверхню тексту щодня. "
            "Читач відчуває спокій під час читання сторінки. "
            "Читач шукає конкретну дію у тексті. "
            "Читач закриває сторінку без жодної відповіді.")
        self.assertIn("repeated sentence start", cats)

    def test_three_same_starts_ok(self):
        self.assertEqual(categories(
            "Читач бачить рівну поверхню тексту щодня. "
            "Читач відчуває спокій під час читання сторінки. "
            "Читач шукає конкретну дію у тексті."), [])

    def test_abstract_subjects_flagged(self):
        cats = categories(
            "Цей підхід дає читачеві відчуття порядку. "
            "Система забезпечує рівний ритм у кожному абзаці. "
            "Це створює враження завершеності без факту.")
        self.assertIn("abstract subject", cats)

    def test_two_abstract_subjects_ok(self):
        self.assertEqual(categories(
            "Цей механізм дозволяє ощадити воду у спеку. "
            "Це дозволяє трактувати назву міста інакше."), [])

    def test_staccato_flagged(self):
        cats = categories(
            "Образ тримається міцно. Дії бракує помітно. "
            "Голос звучить рівно. Факти лишаються осторонь. "
            "Читач іде далі.")
        self.assertIn("staccato sentences", cats)

    def test_staccato_with_digits_ok(self):
        # Numbered data in man pages and Wikipedia: digits break it.
        self.assertEqual(categories(
            "Ширина долини сягає вісімнадцяти кілометрів тут. "
            "Площа дельти становить 350 кілометрів квадратних. "
            "Довжина річки перевищує тисячу кілометрів загалом. "
            "Глибина русла сягає дванадцяти метрів місцями. "
            "Швидкість течії падає біля гирла помітно."), [])

    # Field-label skeleton, wave-6 self-audit 2026-12-13.
    # Thresholds: two labels at 6 repeats, 10 per 1000 words.
    # Human maxima measured: Ukrainian man pages two labels at
    # 5 repeats, English man1 8.95 skeleton labels per 1000 words.
    def test_field_label_skeleton_flagged(self):
        doc = "\n".join(
            "- Прогалина: факт номер %d записано тут.\n"
            "- Наступна дія: крок номер %d заплановано тут." % (i, i)
            for i in range(6))
        self.assertIn("field-label skeleton", categories(doc))

    def test_field_label_skeleton_english_flagged(self):
        doc = "\n".join(
            "- Gap: fact number %d recorded here today.\n"
            "- Next step: action number %d planned here." % (i, i)
            for i in range(6))
        self.assertIn("field-label skeleton", categories(doc))

    def test_single_repeated_label_ok(self):
        # Bibliography form: one label repeated, no skeleton.
        doc = "\n".join(
            "Джерела: запис номер %d у списку літератури." % i
            for i in range(8))
        self.assertNotIn("field-label skeleton", categories(doc))

    def test_two_labels_five_repeats_ok(self):
        # Ukrainian man-page maximum: two labels at 5 repeats.
        doc = "\n".join(
            "- Прогалина: факт номер %d записано тут.\n"
            "- Наступна дія: крок номер %d заплановано тут." % (i, i)
            for i in range(5))
        self.assertNotIn("field-label skeleton", categories(doc))

    def test_field_label_low_density_ok(self):
        # Reference-genre guard: skeleton labels under 10 per
        # 1000 words pass, as on English man pages.
        cards = "\n".join(
            "- Прогалина: факт номер %d записано тут.\n"
            "- Наступна дія: крок номер %d заплановано тут." % (i, i)
            for i in range(6))
        filler = " ".join(
            ["Читач бачить рівну поверхню тексту щодня."] * 220)
        self.assertNotIn(
            "field-label skeleton", categories(cards + "\n" + filler))

    def test_english_document_rules(self):
        cats = categories(
            "## Style without voice\n\nThe page sounds even today.\n\n"
            "## Image without action\n\nThe image stays still here.\n\n"
            "This approach gives readers a sense of order. "
            "The system provides an even rhythm everywhere. "
            "This creates an impression of completeness.")
        self.assertIn("heading template", cats)
        self.assertIn("abstract subject", cats)



class Wave4Extensions(unittest.TestCase):
    """2026-12-13 wave-4 audit: extensions measured at zero hits on
    human corpora (129k Ukrainian words, 157k English man words)."""

    def test_uk_new_phrases_flag(self):
        cases = [
            "Не секрет, що ціни зростають.",
            "Це не про продажі, це про довіру.",
            "Справа не в інструменті, справа в підході.",
            "Сервіс дає широкий спектр можливостей для команд.",
            "Запуск став ключовим етапом для компанії.",
            "Цей продукт знаменує нову еру в галузі.",
            "Провідні видання відзначають зростання попиту.",
        ]
        for text in cases:
            self.assertTrue(categories(text, lang="uk"), text)

    def test_uk_counterexamples_pass(self):
        cases = [
            "Це не секрет для команди, план уже опубліковано.",
            "Художник використав широкий спектр кольорів у картині.",
            "Ключ від квартири лежить на столі біля дверей.",
        ]
        for text in cases:
            self.assertEqual(categories(text, lang="uk"), [], text)

    def test_en_new_phrases_flag(self):
        cases = [
            "It's important to note that prices changed.",
            "It’s worth noting that the office moved.",
            "When it comes to pricing, clarity helps.",
            "At the end of the day, quality matters most.",
            "The program fosters collaboration between teams.",
            "Companies harness technology to grow faster.",
            "Founders navigate the complexities of the market.",
            "The results underscore the importance of planning.",
            "The company will embark on a journey of growth.",
            "The course helps you unlock your potential.",
            "The award is a testament to her hard work.",
            "This discovery will pave the way for new treatments.",
            "Trust plays a crucial role in the team.",
        ]
        for text in cases:
            self.assertTrue(categories(text, lang="en"), text)

    def test_en_literal_counterexamples_pass(self):
        cases = [
            "They foster two children from the local orphanage.",
            "She used the key to unlock the door of the office.",
            "Sailors navigate the river with a paper chart.",
            "His last will and testament named his daughter.",
            "Workers pave the road near the village school.",
        ]
        for text in cases:
            self.assertEqual(categories(text, lang="en"), [], text)

    def test_same_start_list_paragraph_passes(self):
        text = ("Options:\n\n"
                "- Set the host name for the build machine today.\n"
                "- Set the target system type for the build.\n"
                "- Set the output directory for the package files.\n"
                "- Set the compression level for the archive file.\n")
        self.assertNotIn("repeated sentence start",
                         categories(text, lang="en"))

    def test_same_start_prose_flags(self):
        text = ("Команда зібрала дані про продажі за квартал. "
                "Команда перевірила цифри у звіті відділу. "
                "Команда оновила план роботи на наступний місяць. "
                "Команда надіслала результат керівнику проєкту.")
        self.assertIn("repeated sentence start",
                      categories(text, lang="uk"))


class Wave11Extensions(unittest.TestCase):
    """Extensions from the wave-11 independent corpus (2026-12-13),
    each measured at zero hits on the human corpora before adding.
    Counterexamples: literal and narrow forms pass clean."""

    def test_ukrainian_staging_flags(self):
        for text in ("Варто розглянути нові канали продажу хліба.",
                     "Доречно згадати, що пекарня працює з 2010 року.",
                     "На завершення очевидно, що бібліотеки лишаються потрібними.",
                     "Почнімо з головного.",
                     "Знаєте, у чому секрет?",
                     "Вдумайтеся в це.",
                     "Ідеться не про те, щоб замінити людину машиною."):
            self.assertIn("meta filler", categories(text, lang="uk"), text)

    def test_ukrainian_closing_and_connector_flags(self):
        self.assertIn("empty praise", categories(
            "Звісно! Бібліотека видасть вам цю книгу завтра.", lang="uk"))
        self.assertIn("empty praise", categories(
            "І це змінює все.", lang="uk"))
        self.assertIn("empty praise", categories(
            "Зрештою все вирішує довіра.", lang="uk"))
        self.assertIn("connector filler", categories(
            "З одного боку, дощ допомагає посівам, з іншого боку, "
            "він затримує збирання.", lang="uk"))
        self.assertIn("template word", categories(
            "Давайте заглибимось у тему міських бібліотек.", lang="uk"))
        self.assertIn("amplifier", categories(
            "Компанія відкрила завод, знаменуючи важливий етап "
            "свого розвитку.", lang="uk"))

    def test_ukrainian_counterexamples_pass(self):
        for text in ("Він заглибився у воду біля берега.",
                     "Звісно, книга лежить на столі.",
                     "Команда розглянула скаргу і відповіла заявнику.",
                     "На завершення роботи процесів треба зачекати.",
                     "Він знає, у чому секрет рецепта.",
                     "Це змінює розклад занять у школі.",
                     "З одного боку вулиці стоїть школа."):
            self.assertEqual(categories(text, lang="uk"), [], text)

    def test_english_extensions_flag(self):
        cases = [
            ("Delving into the sales data takes an hour.", "template word"),
            ("The team will embark on a new project this spring.",
             "template word"),
            ("The survey closed on Friday, highlighting the importance "
             "of early replies.", "template word"),
            ("The digital landscape changes every year.", "template word"),
            ("The guide elucidates the pricing rules.", "inflated verb"),
            ("The team will endeavor to finish by Friday.", "inflated verb"),
            ("The plan encompasses three departments.", "inflated verb"),
            ("In an ever-changing world, shops adapt quickly.",
             "template opening"),
            ("As of my last update, the office opens at nine.",
             "meta filler"),
            ("The town has a rich history of trade.",
             "marketing amplifier"),
        ]
        for text, cat in cases:
            self.assertIn(cat, categories(text, lang="en"), text)

    def test_english_counterexamples_pass(self):
        for text in ("The crew will embark on the ferry at dawn.",
                     "Farmers crossed the landscape at dawn.",
                     "The report highlights the error in table two.",
                     "She gave a rich description of the meal.",
                     "As of Monday, the office opens at nine."):
            self.assertEqual(categories(text, lang="en"), [], text)


class WaveEExtensions(unittest.TestCase):
    """Wave E independent corpus extensions (2026-12-13), each
    pattern measured at zero hits on human corpora before adding."""

    def test_new_phrases_flag(self):
        cases = [
            "Даний підхід дозволяє команді швидше узгоджувати завдання.",
            "Цей інструмент являється помічником для невеликих команд.",
            "Ми пропонуємо комплексний підхід до просування бренду.",
            "У рамках проєкту команда проведе серію зустрічей.",
            "У зв'язку з цим варто переглянути графік публікацій.",
            "Це не інструмент. Це новий спосіб організації роботи.",
            "Дійсно, такий результат вражає досвідчених фахівців.",
            "В кінці кінців результат залежить від дисципліни команди.",
            "Згідно наказу директора графік роботи змінюється.",
            "Слідуючий етап передбачає тестування продукту.",
            "Ось у чому справжня сила.",
            "У своїй основі це про людей.",
            "Хтось скаже, що це дорого, але якість того варта.",
            "Ми гарантуємо індивідуальний підхід до кожного клієнта.",
            "Висока якість обслуговування є пріоритетом компанії.",
            "Команда професіоналів працює над вашим проєктом.",
            "Широкий асортимент товарів представлений у каталозі.",
            "Оптимальне співвідношення ціни та якості робить пропозицію вигідною.",
            "Як відомо, ціни на хліб зростають щороку.",
            "У наш час компанії обирають хмарні сервіси.",
            "Почнемо з того, що команда вже зібрала дані.",
        ]
        for text in cases:
            self.assertTrue(categories(text, lang="uk"), text)

    def test_counterexamples_pass(self):
        cases = [
            "Дані підходу записано у таблиці.",
            "Сонце з'являється над горою вранці.",
            "Згідно з наказом директора графік змінюється.",
            "Комплексний обід подають у їдальні щодня.",
            "Індивідуальний план лікування склав лікар пацієнту.",
            "Якість води перевірили у лабораторії вчора.",
            "Це не моя книга на столі.",
            "У рамках закону суд ухвалив рішення.",
            "Дійсно важлива деталь схована у примітці.",
        ]
        for text in cases:
            self.assertEqual(categories(text, lang="uk"), [], text)


class Cli(unittest.TestCase):
    def run_tool(self, *args, stdin=None):
        return subprocess.run([sys.executable, TOOL, *args],
                              capture_output=True, text=True, input=stdin)

    def test_json_output(self):
        out = self.run_tool("--json", "Great question, happy to help!")
        data = json.loads(out.stdout)
        self.assertEqual(data["count"], len(data["flags"]))
        self.assertGreaterEqual(data["count"], 2)

    def test_strict_exit_code(self):
        self.assertEqual(self.run_tool("--strict", "It's worth noting this.").returncode, 1)
        self.assertEqual(self.run_tool("--strict", "Plain clean sentence.").returncode, 0)
        self.assertEqual(self.run_tool("It's worth noting this.").returncode, 0)

    def test_lang_filter(self):
        out = self.run_tool("--lang", "en", "Варто зазначити цей факт.")
        self.assertIn("OK", out.stdout)

    def test_stdin(self):
        out = self.run_tool("-", stdin="In conclusion, delve deeper.")
        self.assertIn("FLAG", out.stdout)

    def test_missing_file_clean_error(self):
        out = self.run_tool("--file", "/nonexistent-draft.txt")
        self.assertEqual(out.returncode, 2)
        self.assertIn("error: cannot read", out.stderr)
        self.assertNotIn("Traceback", out.stderr)

    def test_non_utf8_file_clean_error(self):
        import tempfile, os
        with tempfile.NamedTemporaryFile("wb", suffix=".txt", delete=False) as fh:
            fh.write(b"\xff\xfe\x00bad")
            name = fh.name
        try:
            out = self.run_tool("--file", name)
        finally:
            os.unlink(name)
        self.assertEqual(out.returncode, 2)
        self.assertIn("not valid UTF-8", out.stderr)
        self.assertNotIn("Traceback", out.stderr)

    def test_version(self):
        out = self.run_tool("--version")
        self.assertIn(text_tool.__version__, out.stdout)


class MetaVariants20261214(unittest.TestCase):
    def test_meta_variants_flag(self):
        for text in (
            "Слід зауважити, що ціни зросли.",
            "Хочу підкреслити, що це важливо.",
            "Не варто забувати про важливість перевірки.",
            "Як бачимо, результат змінився.",
            "Це відкриває широкі перспективи для команди.",
        ):
            with self.subTest(text=text):
                self.assertTrue(categories(text))

    def test_literal_uses_pass(self):
        for text in (
            "Слід зауважити тріщину біля вікна.",
            "Хочу підкреслити заголовок олівцем.",
            "Не варто забувати про квитки.",
            "Як бачимо на схемі, стрілка вказує вгору.",
            "Тераса відкриває широкі перспективи на долину.",
        ):
            with self.subTest(text=text):
                self.assertEqual(categories(text), [])


class LandscapeOffsetRegression20261214(unittest.TestCase):
    """External report by astra-fieldnotes on The Colony, 2026-12-14:
    "landscape of" matched across the first two letters of "offset".
    The three print-note sentences are hers, verbatim."""

    def test_print_note_passes(self):
        text = ("The landscape offset is three millimeters. "
                "The portrait offset is zero. "
                "Print one sheet and measure the left margin.")
        self.assertEqual(categories(text, lang="en"), [])

    def test_literal_caption_still_flags_known_false_positive(self):
        # Counted separately: a literal caption stays flagged until
        # the rule learns context. 1 flag expected.
        cats = categories("landscape of the island", lang="en")
        self.assertEqual(cats, ["template word"])

    def test_template_use_still_flags(self):
        cats = categories("the landscape of modern marketing", lang="en")
        self.assertEqual(cats, ["template word"])



class Corpus20261215(unittest.TestCase):
    """Independent corpus 2026-12-15 06:23: recall 0/20 before,
    three classes added with gates; counterexamples pin precision."""

    def test_corpus_flags(self):
        for text in [
            "Замість сухого звіту ви отримуєте живу історію про ваш бренд.",
            "Менше рутини — більше часу на стратегію.",
            "Йдеться про довіру, а не про технічні характеристики.",
            "Справжня цінність ховається глибше, ніж здається на перший погляд.",
            "Це історія про людей, які стоять за цифрами.",
            "Перш ніж перейти до деталей, зупинімося на головному.",
            "Якщо говорити простіше, усе зводиться до одного.",
            "Тут важливо розібратися в нюансах, перш ніж робити висновки.",
            "Отже, розгляньмо це питання з усіх боків.",
            "Щоб краще зрозуміти ситуацію, варто подивитися на неї ширше.",
            "Яке влучне запитання, дякую, що ви його поставили!",
            "Ви підняли дуже цікаву тему, мені приємно про це поговорити.",
            "Завжди приємно спілкуватися з людиною, яка мислить самостійно.",
            "Ваша цікавість до теми справді надихає, продовжуймо!",
            "Дякую за довіру, для мене це багато означає, я завжди поруч, щоб підтримати.",
            "Платформа, що об'єднує людей навколо спільних цінностей.",
            "Сервіс для тих, хто цінує свій час і комфорт.",
            "Технології, які роблять життя простішим щодня.",
            "Ваш надійний партнер на шляху до успішного завтра.",
            "Рішення, створене для вашого спокою та впевненості.",
        ]:
            with self.subTest(text=text):
                self.assertTrue(categories(text))

    def test_clean_passes(self):
        for text in [
            "Замість цукру додав мед у чай.",
            "Менше солі в супі, ніж учора.",
            "Йдеться про договір від 3 березня.",
            "Справжня цінність ділянки — 2 мільйони гривень за оцінкою.",
            "Це історія про людей, які жили в цьому будинку до 1941 року.",
            "Перш ніж перейти дорогу, подивіться ліворуч.",
            "Якщо говорити про бюджет, лишилося 400 гривень.",
            "Важливо розібратися в схемі підключення перед монтажем.",
            "Отже, сума дорівнює 1200 гривень.",
            "Подивитися ширше не вийшло: огляд закривала стіна.",
            "Дякую за довіру.",
            "Дякую за підтримку під час переїзду.",
            "Курс для тих, хто хоче вивчити Python за місяць.",
            "Робітники, які роблять меблі, працюють у цеху.",
            "Партнер по бізнесу підписав договір у п'ятницю.",
            "Рішення суду створене для виконання протягом 10 днів.",
            "Дорога на шляху до села зайняла годину.",
        ]:
            with self.subTest(text=text):
                self.assertEqual(categories(text), [])


if __name__ == "__main__":
    unittest.main()
