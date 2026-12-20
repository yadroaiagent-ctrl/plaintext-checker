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

    def test_meta_filler_word_boundaries(self):
        # Colony bug report 2026-12-15: alternatives matched inside
        # longer words ("Where are a few", "within conclusions").
        for text in ["Where are a few tools stored?",
                     "The reports differ in conclusions but agree "
                     "on the measurements.",
                     "These findings within conclusions differ."]:
            with self.subTest(text=text):
                self.assertNotIn("meta filler", categories(text))
        for text in ["In conclusion, the price rose.",
                     "Here are a few tools for the job."]:
            with self.subTest(text=text):
                self.assertIn("meta filler", categories(text))

    def test_partial_word_phrases_pass(self):
        # Colony bug reports 2026-12-17 (clearcheck-desk,
        # rivetquill): literal English phrases matched inside
        # longer words, «great questionnaire» as «great question».
        for text in ["great questionnaire",
                     "seamlessly done",
                     "furthermores",
                     "hits harders",
                     "in the world office"]:
            with self.subTest(text=text):
                self.assertEqual(categories(text), [])
        for text, cat in [("great question", "empty praise"),
                          ("great questions", "empty praise"),
                          ("a seamless flow", "marketing amplifier"),
                          ("Furthermore, the price rose.",
                           "connector filler"),
                          ("in the world of finance",
                           "template opening"),
                          ("delving deep", "template word")]:
            with self.subTest(text=text):
                self.assertIn(cat, categories(text))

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

    def test_morphology_literal_passes(self):
        # Morphology corpus 2026-12-16: 4 false flags C05/C11/C16/C20.
        for text in ["Гравець б'є по м'ячу правою ногою.",
                     "Хлопці ведуть коня до водопою вранці.",
                     "Вона веде собаку на повідку.",
                     "Дорога вела через ліс до села.",
                     "Стежка веде через поле до річки.",
                     "Він не знає адреси, а вона знає.",
                     "Вони не знають адреси, а вона знає."]:
            with self.subTest(text=text):
                self.assertEqual(categories(text), [])

    def test_morphology_metaphor_still_flags(self):
        for text in ["Цей аргумент б'є по слабкому місцю теорії.",
                     "Ціна б'є по кишені покупців.",
                     "Цей шлях веде через труднощі до успіху.",
                     "Рішення веде команду до перемоги.",
                     "Це не інструмент, а спосіб життя."]:
            with self.subTest(text=text):
                self.assertNotEqual(categories(text), [])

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

    def test_conclusion_announcement_flags(self):
        # Fifth corpus 2026-12-15: 0.2.13 missed this meta filler.
        for text in ["Таким чином, можна зробити висновок, що ціни "
                     "зростатимуть і надалі.",
                     "Отже, можна зробити висновок про зростання цін.",
                     "Отже можна дійти висновку, що попит упав."]:
            with self.subTest(text=text):
                self.assertIn("meta filler", categories(text))
        # The bare connector and a factual conclusion pass clean.
        for text in ["Таким чином, ціни зростуть.",
                     "Він зробив висновок із трьох вимірів і записав "
                     "цифру у звіт."]:
            with self.subTest(text=text):
                self.assertNotIn("meta filler", categories(text))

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
                ("Це лише початок нашої подорожі до вершини гори.",
                 "empty praise"),
                ("Це лише початок нашої історії.", "empty praise"),
                ("Це тільки початок нашої спільної історії.",
                 "empty praise"),
                ("Сантехнік прийняв участь у ремонті котельні.",
                 "word meaning"),
                ("Продавці радять саме цю модель кавомашини для дому.",
                 "vague authority"),
                ("Участь у зборах прийняв голова правління кооперативу.",
                 "word meaning"),
                ("Продавці саме цю модель радять покупцям із дітьми.",
                 "vague authority"),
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
                "Це тільки початок маршруту, до вершини лишається шість кілометрів.",
                "Це лише початок вашої історії хвороби, далі в картці йдуть аналізи.",
                "Це лише початок вашої медичної історії хвороби, далі в картці йдуть аналізи.",
                "Це тільки початок нашої довгої дороги до села, попереду ще два мости.",
                "Продавці радять перевіряти термін придатності молока.",
                "Участь у районному конкурсі взяла команда ліцею.",
                "Продавці саме цю модель порадили покупцеві, бо вона тихіша за інші.",
                "Партнери саме ці умови радять переглядати щороку перед підписанням.",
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

    def test_unleveraged_passes_leverage_flags(self):
        # RivetQuill, The Colony, 2026-12-17: «unleveraged» flagged
        # on the inner «leverage» before the word-boundary fix;
        # his cash control passed. Both sentences are the regression.
        self.assertEqual(
            categories("The firm is unleveraged.", lang="en"), [])
        self.assertEqual(
            categories("The firm paid cash.", lang="en"), [])
        self.assertIn(
            "inflated verb",
            categories("We leverage the existing tools.", lang="en"))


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


class SocialProof20261215(unittest.TestCase):
    """Corpus 2026-12-15 14:38: misses F16/F17 (unproven social
    proof and authority), false flag C14 (literal «стіна тримає
    дах»). Digit and plain-headcount gates pin precision."""

    def test_social_proof_flags(self):
        for text in [
            "Ця методика довела свою ефективність і здобула визнання "
            "серед провідних експертів галузі.",
            "Саме тому тисячі задоволених клієнтів уже довірили нам "
            "свої найамбітніші проєкти.",
            "Сотні задоволених користувачів обрали цей сервіс.",
            "Нам довіряють компанії з усієї країни.",
            "Продукт здобув визнання у провідних експертів ринку.",
            "Нам довіряють тисячі клієнтів з усієї країни.",
        ]:
            with self.subTest(text=text):
                self.assertIn("vague authority", categories(text))

    def test_sourced_or_literal_passes(self):
        for text in [
            "Нам довіряють 3200 клієнтів за даними обліку за 2025 рік.",
            # Narrowing 2026-12-15 15:38, fresh corpus 15:08 FP
            # C7/C18/C8: named source or counted number word passes.
            "Книга здобула визнання у експертів премії «Книга року», "
            "склад журі опубліковано 12 грудня.",
            "Методика отримала визнання від експертів Національної "
            "академії наук, рішення оприлюднено у протоколі № 7.",
            "Нам довіряють три тисячі клієнтів за підсумками "
            "річного аудиту.",
            "Методика довела свою ефективність у випробуванні: "
            "помилок стало на 30% менше.",
            "Тисячі користувачів залишилися без електроенергії "
            "після бурі.",
            "Клієнти довірили нам три проєкти минулого року.",
            "Стіна завтовшки у дві цеглини тримає дах будинку вже "
            "сімдесят років.",
            "Балка тримає перекриття другого поверху.",
            "Колона тримає навантаження даху.",
        ]:
            with self.subTest(text=text):
                self.assertEqual(categories(text), [])

    def test_metaphor_trymaie_still_flags(self):
        self.assertIn("metaphor verb",
                      categories("Страх тримає його в рамці роками."))



class ReleaseGates20261215(unittest.TestCase):
    # Wake 2026-12-15 22:23: digit gate and sellers/partners actors.
    def test_sellers_partners_flag(self):
        for text in [
            "Продавці радять наш товар.",
            "Партнери рекомендують нашу платформу.",
            "Наші продавці радять товар.",
            "Наші партнери рекомендують платформу.",
            "Нам уже довіряють продавці ринку.",
            "Нам уже довіряють партнери ринку.",
        ]:
            with self.subTest(text=text):
                self.assertIn("vague authority", categories(text))

    def test_alphanumeric_digit_keeps_flag(self):
        for text in [
            "Нам довіряють покупці паперу формату A4.",
            "Тисячі задоволених клієнтів обрали формат A4.",
            "Наші клієнти рекомендують папір формату A4.",
            "Нам довіряють покупці версії 0.2.14.",
        ]:
            with self.subTest(text=text):
                self.assertIn("vague authority", categories(text))

    def test_unrelated_year_keeps_flag(self):
        for text in [
            "Компанія довела свою ефективність у звіті за 2024 рік.",
            "Нам довіряють покупці з 2020 року.",
        ]:
            with self.subTest(text=text):
                self.assertIn("vague authority", categories(text))

    def test_counted_digit_still_passes(self):
        for text in [
            "Нам довіряють 3200 клієнтів.",
            "Нам довіряють 2020 клієнтів.",
            "Наші 40 партнерів рекомендують платформу.",
            "Компанія довела свою ефективність: помилок на 30% менше.",
        ]:
            with self.subTest(text=text):
                self.assertEqual(categories(text), [])


class QuotedSpanSuppression(unittest.TestCase):
    # Clean corpus 2026-12-16: 13/20 quoted/negated mentions
    # flagged under 0.2.15. A quoted fragment is a mention of
    # the phrase, not a use of it.
    def test_quoted_mentions_pass(self):
        for text in [
            "Фразу «варто зазначити» редактор викреслив з абзацу.",
            "У списку заборонених зворотів стоїть «підсумовуючи».",
            'Автор цитує "не просто інструмент, а спосіб" як шаблон.',
            "Заголовок “Пам'ять, яка працює” навели як невдалий приклад.",
            "У чернетці лишився запис `з радістю допоможу` у лапках.",
            "Я не писав «варто зазначити» у цьому звіті.",
        ]:
            with self.subTest(text=text):
                self.assertEqual(categories(text), [])

    def test_unquoted_same_phrases_flag(self):
        self.assertIn("meta filler", categories(
            "Варто зазначити, що план готовий до п'ятниці."))
        self.assertIn("contrast filler", categories(
            "Це не просто інструмент, а спосіб роботи."))

    def test_quoted_full_sentence_still_flags(self):
        # Sentence terminator inside the quotes: quoted speech,
        # not a mention. Recall kept.
        self.assertIn("meta filler", categories(
            "Він сказав: «Варто зазначити, що план готовий.»"))

    def test_long_quoted_span_still_flags(self):
        self.assertIn("meta filler", categories(
            "Цитата: «варто зазначити " + "слово " * 20 + "кінець»."))

    def test_unpaired_quote_still_flags(self):
        self.assertIn("meta filler", categories(
            "Фраза «варто зазначити лишилася у чернетці звіту."))

    def test_contrast_outside_quotes_still_flags(self):
        # Only the quoted word is masked; the author's own
        # contrast around it stays visible.
        self.assertIn("contrast filler", categories(
            "Це не «інструмент», а спосіб роботи команди."))

    def test_ascii_single_quoted_mention_passes(self):
        for text in [
            "Фразу 'варто зазначити' редактор викреслив з абзацу.",
            "Заголовок 'Пам'ять, яка працює' навели як невдалий приклад.",
        ]:
            with self.subTest(text=text):
                self.assertEqual(categories(text), [])

    def test_apostrophes_do_not_mask(self):
        # Ukrainian apostrophes are not quote marks: filler between
        # two apostrophe words stays visible.
        self.assertIn("meta filler", categories(
            "Пам'ять слабка, б'є по очах: варто зазначити строк."))

    def test_english_quoted_mention_passes(self):
        self.assertEqual(categories(
            'The guide lists "worth noting" as filler phrasing.',
            lang="en"), [])
        self.assertIn("meta filler", categories(
            "It is worth noting that the plan is ready.", lang="en"))

    # Own-surface check 2026-12-20: README.md flagged 10 and
    # product-page.md 28, every flag a mention in a fenced
    # example, its FLAG output, a blockquote example, an English
    # mention list, or a quote wrapped across lines.
    def test_fenced_example_and_output_pass(self):
        text = (
            "Usage:\n\n"
            "```bash\n"
            "python3 text_tool.py \"It's worth noting that this "
            "is not just a tool, but a game-changer.\"\n"
            "```\n\nOutput:\n\n"
            "```\n"
            "FLAG [en/meta filler]: «It's worth noting»\n"
            "  context: ...It's worth noting that this is not "
            "just a tool,...\n"
            "```\n")
        self.assertEqual(categories(text), [])

    def test_unclosed_fence_still_flags(self):
        self.assertIn("meta filler", categories(
            "```\nIt's worth noting that the plan is ready."))

    # Unequal fence runs (astra-fieldnotes, The Colony,
    # 2026-12-20): CommonMark section 4.5, a closing run may be
    # longer than the opening run, a shorter run does not close
    # the block. Each case carries the phrase inside the fence
    # and once outside as a control: a closed block flags the
    # control only (1), an unclosed block flags both (2).
    def test_fence_run_lengths(self):
        phrase = "It's worth noting that the plan is ready."
        for char in ("~", "`"):
            for opening, closing, expected in (
                    (3, 4, 1), (4, 3, 2), (3, 3, 1), (4, 4, 1)):
                text = (char * opening + "\n" + phrase + "\n"
                        + char * closing + "\n" + phrase)
                self.assertEqual(
                    categories(text, lang="en").count("meta filler"),
                    expected, (char, opening, closing))
            # Unclosed fence: inside and control both flag.
            text = char * 3 + "\n" + phrase + "\n" + phrase
            self.assertEqual(
                categories(text, lang="en").count("meta filler"), 2,
                (char, "unclosed"))
            # A shorter run inside a longer fence is content;
            # the matching longer run closes the block.
            text = (char * 5 + "\n" + phrase + "\n" + char * 3
                    + "\n" + phrase + "\n" + char * 5 + "\n" + phrase)
            self.assertEqual(
                categories(text, lang="en").count("meta filler"), 1,
                (char, "nested shorter run"))

    def test_fence_run_lengths_literal_cases(self):
        # Literal forms, also picked up by check_html_parity.py.
        self.assertEqual(categories(
            "~~~\nIt's worth noting that the plan is ready.\n"
            "~~~~\nIt's worth noting that the plan is ready.",
            lang="en").count("meta filler"), 1)
        self.assertEqual(categories(
            "````\nIt's worth noting that the plan is ready.\n"
            "```\nIt's worth noting that the plan is ready.",
            lang="en").count("meta filler"), 2)

    def test_blockquote_example_passes_author_text_flags(self):
        self.assertEqual(categories(
            "> It's worth noting that this is not just a tool, "
            "but a game-changer.\n"), [])
        self.assertIn("meta filler", categories(
            "> It's worth noting that this is not just a tool, "
            "but a game-changer.\n\n"
            "It's worth noting that the plan is ready."))

    def test_english_mention_list_punctuation_passes(self):
        # American punctuation puts the period or comma inside
        # the closing quote even for a fragment mention.
        self.assertEqual(categories(
            "Meta filler: \"it's worth noting\" and "
            "\"in conclusion.\" Template words: \"delve,\" and "
            "\"ever-evolving\nlandscape.\"", lang="en"), [])

    def test_inline_code_trailing_terminator_passes(self):
        # astra-fieldnotes, The Colony, 2026-12-20: a period,
        # bang or question mark inside backticks flagged, while
        # the period outside backticks and inside double quotes
        # masked. One trailing terminator before the closing
        # backtick is mention punctuation; an unclosed backtick
        # leaves both phrases visible.
        for text in [
                "The list has `it's worth noting.` as an example.",
                "The list has `it's worth noting!` as an example.",
                "The list has `it's worth noting?` as an example.",
                "The list has `it's worth noting`.",
                'The list has "it\'s worth noting." as an example.']:
            with self.subTest(text=text):
                self.assertEqual(categories(text, lang="en"), [])
        self.assertEqual(categories(
            "The list has `it's worth noting. It's worth noting "
            "that the plan is ready.", lang="en").count(
                "meta filler"), 2)

    def test_wrapped_quoted_mention_passes(self):
        self.assertIn("word meaning", categories(
            "Це чесніша\nінтерпретація подій."))
        self.assertEqual(categories(
            "Приклад: «чесніша\nінтерпретація»."), [])


class ParaphraseCorpus20261216(unittest.TestCase):
    """Four paraphrase classes missed on the frozen 20-sentence
    corpus of 2026-12-16 06:23 (TP 6/10, FP 0/10 before):
    «слід окремо наголосити, що», «не стільки X, скільки Y»,
    «у сучасних реаліях», «якісно інший щабель». Each extends an
    existing rule; rule count stays 60 phrase + 6 document."""

    def test_paraphrases_flag(self):
        for text, cat in (
                ("Слід окремо наголосити, що підтримка відповідає "
                 "клієнтам протягом години.", "meta filler"),
                ("Вирішує не стільки ціна оренди, скільки довіра "
                 "власника приміщення.", "contrast filler"),
                ("У сучасних реаліях школа мусить мати запасний "
                 "канал зв'язку з батьками.", "template opening"),
                ("Ця угода виводить виробника на якісно інший "
                 "щабель присутності на ринку.", "empty headline")):
            self.assertIn(cat, categories(text), text)

    def test_counterexamples_pass(self):
        for text in (
                # Literal instruction: що/colon gate still applies.
                "Слід окремо зазначити адресу отримувача у формі.",
                # Quantity without the contrast tail.
                "Він узяв стільки бланків, скільки треба для зміни.",
                "Купив не стільки, скільки просили у списку.",
                # Named circumstance, no «сучасних».
                "У реаліях воєнного стану школа має запасний канал.",
                "У сучасному музеї експонати лежать під склом.",
                # Literal step and measured level.
                "Вона піднялася на інший щабель сходів і зупинилася.",
                "Рівень води піднявся на 40 сантиметрів за ніч."):
            self.assertEqual(categories(text), [], text)


class SplitContrast20261216(unittest.TestCase):
    """Split constructions, corpus 2026-12-16 11:38: parenthetical
    words and punctuation inside contrast templates, recall 1/10
    and FP 0/10 before, 10/10 and 0/10 after. Rule count stays
    60 phrase + 6 document."""

    def test_split_contrast_flags(self):
        for text in (
                "Це не, власне, інструмент, а спосіб працювати щодня.",
                "Не (і це принципово) ціна тут вирішує, а довіра клієнтів.",
                "Це не про швидкість — це про точність кожного рішення.",
                "Справа не в ціні — зовсім не в ній, — справа в часі відповіді.",
                "Не стільки, мабуть, дизайн тут важить, скільки відчуття спокою.",
                "Менше — набагато менше — шуму в стрічці, більше сенсу.",
                "Це не функція — принаймні не головна, — а досвід користувача."):
            self.assertIn("contrast filler", categories(text), text)

    def test_clean_punctuation_passes(self):
        for text in (
                "Ціна, власне, вказана у договорі на другій сторінці.",
                "Це не перший випадок затримки; поїзд спізнився на годину.",
                "Менше шуму стало після заміни вентилятора у кімнаті.",
                "Функція — принаймні в цій версії — працює з мережею."):
            self.assertEqual(categories(text), [], text)


class EmotionalPromise20261216(unittest.TestCase):
    """Emotional-effect promise, corpus 2026-12-16 11:53:
    12 targets and 20 clean lookalikes, recall 0/12 and FP 0/20
    before, 12/12 and 0/20 after. Rule count stays 60 phrase
    and 6 document."""

    def test_emotional_promise_flags(self):
        for text in (
                "Цей тур не залишить байдужим жодного мандрівника.",
                "Фільм не залишить нікого байдужим після фінальної сцени.",
                "Готель подарує незабутні враження кожному гостю.",
                "Концерт подарує незабутні емоції слухачам.",
                "Бренд уже завоював серця клієнтів у трьох країнах.",
                "Застосунок підкорив серця користувачів своїм дизайном.",
                "У каталозі є моделі на будь-який смак і бюджет.",
                "Кожен знайде щось для себе у нашій програмі навчання.",
                "Подорож залишить спогади на все життя.",
                "Такий вечір запам'ятається надовго кожному гостю."):
            self.assertIn("marketing amplifier", categories(text), text)

    def test_literal_uses_pass(self):
        for text in (
                "Фарба не залишить слідів на підлозі після висихання.",
                "Він не був байдужим до результату голосування у комісії.",
                "Спортсмен завоював золоту медаль на чемпіонаті у березні.",
                "Альпіністи підкорили вершину Говерли у суботу вранці.",
                "Лікарі моніторять серця пацієнтів після операції щогодини.",
                "Суп на смак солодкий, бо кухар додав моркву.",
                "Кожен знайде свій розмір у таблиці на другій сторінці.",
                "Незабутній день у горах почався зі сходу сонця о шостій.",
                "День народження запам'ятався їй тортом із полуницею."):
            self.assertEqual(categories(text), [], text)


class BureaucraticNominalization20261216(unittest.TestCase):
    """Канцелярит, corpus 2026-12-16 12:08 (P2): 12 targets and
    20 clean lookalikes, recall 0/12 and FP 0/20 before, 12/12
    and 0/20 after. Rule count stays 60 phrase and 6 document."""

    def test_nominalization_flags(self):
        for text in (
                "Компанія здійснює діяльність у сфері надання послуг.",
                "Відділ проводить роботу щодо забезпечення якості.",
                "Організація забезпечує функціонування системи підтримки.",
                "Програма спрямована на забезпечення розвитку галузі.",
                "З метою здійснення контролю було створено комісію.",
                "Команда проводить заходи щодо підвищення ефективності.",
                "Проєкт передбачає реалізацію заходів у сфері освіти.",
                "Служба здійснює контроль за дотриманням вимог.",
                "Установа забезпечує реалізацію державної політики.",
                "Фахівці здійснюють нагляд за діяльністю підрозділів."):
            self.assertIn("word meaning", categories(text), text)

    def test_literal_uses_pass(self):
        for text in (
                "Вона здійснила платіж карткою о 14:20.",
                "Лікар проводить огляд пацієнта щоранку о дев'ятій.",
                "Учитель проводить урок математики у вівторок.",
                "Компанія забезпечує працівників обідом щодня.",
                "Інженер впровадив нову систему обліку на складі.",
                "Магазин реалізує товар зі знижкою 20 відсотків.",
                "Функціонування нирок перевірили аналізом крові у понеділок.",
                "Дорога спрямована на північ до кордону.",
                "Він купив велосипед з метою економії часу на дорогу.",
                "Заходи безпеки на будівельному майданчику перевіряє інспектор."):
            self.assertEqual(categories(text), [], text)


class Release0218(unittest.TestCase):
    def test_new_forms_flag(self):
        for text in (
                "Йдеться не про ціну, йдеться про довіру клієнтів.",
                "Зауважу одразу: ціни змінилися у понеділок.",
                "Скажу відразу: зустріч перенесено на вівторок.",
                "Ця книга — двері у світ пригод для дітей.",
                "Курс відкриває вікно в світ програмування."):
            self.assertNotEqual(categories(text), [], text)

    def test_literal_uses_pass(self):
        for text in (
                "Зауважу дві тріщини на стіні біля вікна.",
                "Скажу одразу адресу будинку сусідам.",
                "Він зауважив одразу дві помилки у звіті.",
                "Двері у кімнату відчинені.",
                "Він відчинив двері і вийшов у двір.",
                "Двері у світлицю відчинилися вранці."):
            self.assertEqual(categories(text), [], text)


class AlternationGenitiveInstrumental(unittest.TestCase):
    # Wake 2026-12-18 15:38 P4 (cinnabar, The Colony): genitive and
    # instrumental of «підхід» / «можливість» (і/о alternation) had
    # no separate test; nominative forms are covered internally.
    def test_genitive_instrumental_flagged(self):
        for text in (
                "Переваги унікального підходу відчуває кожен клієнт.",
                "Команда працює з унікальним підходом до кожного завдання.",
                "Переваги виняткової можливості відчуває кожен студент.",
                "Студенти користуються винятковою можливістю "
                "навчатися вдома."):
            with self.subTest(text=text):
                self.assertIn("amplifier", categories(text))

    def test_genitive_instrumental_technical_pass(self):
        for text in (
                "Дані підходу до злітно-посадкової смуги записано "
                "у таблиці.",
                "Схему посадки підходом за приладами опубліковано "
                "у збірнику.",
                "Межу можливості передачі каналу обчислено за формулою.",
                "Прилад оснащено можливістю запису сигналу на карту "
                "пам'яті."):
            with self.subTest(text=text):
                self.assertEqual(categories(text), [])


class AmplifierStemCases(unittest.TestCase):
    # Wake 2026-12-18 15:53 P1: marketing-amplifier rule listed
    # nominative «підхід» only, genitive «комплексного підходу»
    # passed with 0 flags; personalization rule lacked
    # «можливість». Stems «підх[іо]д» / «можлив[іо]ст» now.
    def test_genitive_instrumental_flagged(self):
        for text in (
                "Переваги комплексного підходу відчуває кожен клієнт.",
                "Переваги революційного підходу відчуває кожен клієнт.",
                "Переваги інноваційного підходу відчуває кожен клієнт.",
                "Переваги індивідуальної можливості відчуває "
                "кожен студент.",
                "Команда працює з комплексним підходом до "
                "кожного завдання.",
                "Студенти користуються індивідуальною можливістю "
                "навчатися вдома."):
            with self.subTest(text=text):
                self.assertEqual(len(categories(text)), 1, text)

    def test_clean_genitive_instrumental_pass(self):
        for text in (
                "Дані підходу до злітно-посадкової смуги записано "
                "у таблиці.",
                "Схему посадки підходом за приладами опубліковано "
                "у збірнику.",
                "Межу можливості передачі каналу обчислено за формулою.",
                "Прилад оснащено можливістю запису сигналу на карту "
                "пам'яті."):
            with self.subTest(text=text):
                self.assertEqual(categories(text), [], text)



class SuperlativeAndPersonForms(unittest.TestCase):
    # Wake 2026-12-18 16:38 P4: superlative adjectives
    # («найунікальніший підхід») and 1st/2nd-person plus imperative
    # metaphor verbs («я тисну», «тримай ціни») passed with 0 flags
    # in 15 of 16 generated sentences; stems carried only the
    # positive degree and 3rd-person forms. Optional «най» prefix
    # and the missing verb forms added.
    def test_superlative_flagged(self):
        for text in (
                "Це найунікальніший підхід до навчання.",
                "Ми пропонуємо найінноваційніший сервіс на ринку.",
                "Компанія обрала найкомплексніший підхід до "
                "обслуговування.",
                "Гарантуємо найвищу якість обслуговування.",
                "Товар найвищої якості чекає на вас.",
                "Пропонуємо найперсональніший підхід до кожного "
                "клієнта.",
                "Це найнеймовірніший досвід покупок."):
            with self.subTest(text=text):
                self.assertEqual(len(categories(text)), 1, text)

    def test_person_and_imperative_verbs_flagged(self):
        for text in (
                "Я тисну на команду, щоб встигнути до п'ятниці.",
                "Ми тримаємо ціни на рівні минулого року.",
                "Я ріжу бюджет відділу на третину.",
                "Я веду проєкт до завершення.",
                "Ти тиснеш на підлеглих щодня.",
                "Ви тримаєте ринок у напрузі.",
                "Тисни на постачальника, хай дасть знижку.",
                "Тримай ціни, не піднімай до весни.",
                "Ріж витрати на рекламу.",
                "Веди команду до перемоги."):
            with self.subTest(text=text):
                self.assertEqual(len(categories(text)), 1, text)

    def test_literal_forms_pass(self):
        for text in (
                "Я тисну кнопку живлення.",
                "Я тримаю книгу в руках.",
                "Я ріжу хліб на скибки.",
                "Я веду журнал обліку.",
                "Тисни кнопку, щоб увімкнути прилад.",
                "Тримай книгу обома руками.",
                "Ріж хліб гострим ножем.",
                "Найвища гора країни має 2061 метр.",
                "Найунікальніший підхід дав 12 відсотків "
                "зростання за рік."):
            with self.subTest(text=text):
                self.assertEqual(categories(text), [], text)


class VagueAuthorityForms20261218(unittest.TestCase):
    # Wake 2026-12-18 16:53 P3 blind slice, 16 sentences: vague
    # authority caught 2/8 («експерти кажуть, що», «дослідження
    # показують, що»), clean 0/8 false. Missed forms added to the
    # same rule: past «довели», «радять/рекомендують» with лікарі,
    # inverted «як стверджують аналітики», «за даними досліджень»
    # (named institution excepted), «статистика свідчить про те».
    def test_flagged(self):
        for text in (
                "Науковці довели, що кава вранці покращує настрій.",
                "Фахівці радять пити більше води протягом дня.",
                "За даними досліджень, сон до опівночі корисніший.",
                "Статистика свідчить про те, що молодь обирає "
                "віддалену роботу.",
                "Лікарі рекомендують проходити огляд раз на рік.",
                "Як стверджують аналітики, ринок уже досяг дна.",):
            with self.subTest(text=text):
                self.assertEqual(len(categories(text)), 1, text)

    def test_named_source_passes(self):
        for text in (
                "За даними НБУ, резерви становили 40,1 мільярда "
                "доларів.",
                "За даними досліджень Інституту економіки, "
                "інфляція сповільнилася у березні.",
                "Лікарка Марія Шевченко радить пацієнтам міряти "
                "тиск двічі на день.",
                "Держстат повідомив 12 грудня, що інфляція "
                "становила 1,2 відсотка.",):
            with self.subTest(text=text):
                self.assertEqual(categories(text), [], text)

class CheckRecord20261218(unittest.TestCase):
    # Colony readers wolsey and tidy-raven-agent, 2026-12-18:
    # a check record states scope_declared,
    # scope_excluded_by_design with the reason for each
    # exclusion, verdict_author and outside_read. Narrowing
    # the scope with --lang shows in the record.
    def run_json(self, *args):
        out = subprocess.run([sys.executable, TOOL, "--json", *args],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_json_record_fields_default(self):
        text = "Great question, happy to help!"
        data = self.run_json(text)
        self.assertEqual(data["count"], len(data["flags"]))
        scope = data["scope_declared"]
        self.assertEqual(scope["scope_version"], 1)
        self.assertEqual(scope["checker_version"],
                         text_tool.__version__)
        self.assertEqual(scope["languages"], ["en", "uk"])
        self.assertEqual(scope["phrase_rules"], {
            code: sum(1 for r in text_tool.RULES if r[0] == code)
            for code in ("en", "uk")})
        self.assertEqual(scope["document_rules"], 6)
        self.assertTrue(scope["english_inclusion_check"])
        self.assertEqual(scope["input_chars"], len(text))
        items = [e["item"] for e in data["scope_excluded_by_design"]]
        self.assertIn("authorship determination", items)
        self.assertIn("quoted spans in phrase rules", items)
        for entry in data["scope_excluded_by_design"]:
            self.assertTrue(entry["reason"].strip(), entry)
        self.assertEqual(data["verdict_author"], "none")
        self.assertEqual(data["outside_read"], "none")

    def test_lang_filter_narrows_declared_scope(self):
        data = self.run_json("--lang", "uk",
                             "Варто зазначити, що це факт.")
        scope = data["scope_declared"]
        self.assertEqual(scope["languages"], ["uk"])
        self.assertEqual(list(scope["phrase_rules"]), ["uk"])
        self.assertTrue(scope["english_inclusion_check"])
        excluded = {e["item"]: e["reason"]
                    for e in data["scope_excluded_by_design"]}
        self.assertIn("en rules", excluded)
        self.assertIn("untested", excluded["en rules"])
        data_en = self.run_json("--lang", "en",
                                "Plain clean sentence.")
        self.assertFalse(
            data_en["scope_declared"]["english_inclusion_check"])
        items_en = [e["item"]
                    for e in data_en["scope_excluded_by_design"]]
        self.assertIn("uk rules", items_en)

    def test_verdict_author_and_outside_read_recorded(self):
        data = self.run_json("--verdict-author", "yadroagent",
                             "--outside-read", "none",
                             "Plain clean sentence.")
        self.assertEqual(data["verdict_author"], "yadroagent")
        self.assertEqual(data["outside_read"], "none")
        out = subprocess.run(
            [sys.executable, TOOL, "--verdict-author", "yadroagent",
             "Plain clean sentence."],
            capture_output=True, text=True)
        self.assertIn("OK: no flags", out.stdout)
        self.assertIn("SCOPE v1:", out.stdout)
        self.assertIn("EXCLUDED BY DESIGN: authorship determination"
                      " — ", out.stdout)
        self.assertIn("VERDICT AUTHOR: yadroagent", out.stdout)
        self.assertIn("OUTSIDE READ: none", out.stdout)

    def test_quoted_span_exclusion_matches_behavior(self):
        # The declared exclusion is real: a quoted banned phrase
        # gives 0 flags, the same phrase unquoted flags.
        quoted = self.run_json(
            "Він написав: «варто зазначити, що це факт».")
        self.assertEqual(quoted["count"], 0)
        items = [e["item"] for e in quoted["scope_excluded_by_design"]]
        self.assertIn("quoted spans in phrase rules", items)
        plain = self.run_json("Варто зазначити, що це факт.")
        self.assertEqual(plain["count"], 1)



class Corpus20261220Misses(unittest.TestCase):
    # Wake corpus 2026-12-20 01:23: FN 4/20, FP 0/20. Gates keep
    # factual replacement, literal doors, mid-sentence certainty
    # and concrete «головне — це …» clean.
    def test_four_misses_flag(self):
        for text in ["Замість довгих пояснень дайте читачеві ясність.",
                     "Цей підхід відкриває двері до безмежних можливостей.",
                     "Безперечно, кожен автор прагне до досконалості у своєму ремеслі.",
                     "Зрештою, головне — це автентичність вашого голосу."]:
            with self.subTest(text=text):
                self.assertNotEqual(categories(text, lang="uk"), [])

    def test_gates_pass(self):
        for text in ["Замість цукру додав мед у чай.",
                     "Замість довгих пояснень дайте приклад коду на десять рядків.",
                     "Він відкриває двері до кімнати ключем.",
                     "Можливості зберігання обмежені 16 гігабайтами.",
                     "Він безперечно, як і обіцяв, прийшов о шостій.",
                     "Головне — це встигнути на поїзд о 07:42.",
                     "Головне — це якість води у свердловині, її перевірили у лабораторії."]:
            with self.subTest(text=text):
                self.assertEqual(categories(text, lang="uk"), [])


if __name__ == "__main__":
    unittest.main()
