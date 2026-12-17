#!/usr/bin/env python3
"""Parity check: plaintext-checker.html engine vs text_tool.py.

Extracts the checker engine from the single-file HTML, runs it under
Node on a case set, and compares full flag lists with Python.

Cases: every string literal from tests/test_text_tool.py, the files
in examples/, generated cases for each of the 108 English-inclusion
list entries (lowercase and capitalized at sentence start) plus
exceptions, and excerpts from a Ukrainian prose corpus when present.

Usage:
  python3 tests/check_html_parity.py [--corpus DIR] [--show N]

Default corpus: ../../corpus-fp-2026-12-12 relative to free-release/.
Exit 0 when every case matches, 1 on any mismatch, 2 when Node or
the HTML file is missing.
"""
import argparse
import ast
import json
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
import text_tool  # noqa: E402


def test_strings():
    tree = ast.parse((HERE / "test_text_tool.py").read_text(encoding="utf-8"))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            s = node.value
            if len(s) >= 12 and " " in s:
                out.append(s)
    return out


def example_texts():
    out = []
    for path in sorted((ROOT / "examples").iterdir()):
        if path.is_file():
            out.append(path.read_text(encoding="utf-8"))
    return out


def generated_cases():
    cases = []
    for word in sorted(text_tool.ENGLISH_TEMPLATE_WORDS):
        cases.append(f"Команда знову згадала {word} у розмові про строки.")
        cases.append(f"{word.capitalize()} команди триває тиждень і коштує дорого.")
    for phrase in sorted(text_tool.ENGLISH_TEMPLATE_PHRASES):
        cases.append(f"Команда знову згадала {phrase} у розмові про строки.")
        cases.append(f"{phrase.capitalize()} команди триває тиждень і коштує дорого.")
    cases += [
        # Capitalized-entry exceptions: heading, colon label,
        # document name, year, standalone line, quote.
        "## Roadmap\n\nТекст далі йде тут.",
        "Roadmap: план на квартал",
        "Ми затвердили Roadmap.",
        "Impact Report опубліковано.",
        "Roadmap 2026 затверджено радою.",
        "Roadmap\n\nПлан на квартал уже готовий.",
        "Він сказав: «Roadmap команди готовий».",
        "Onboarding нового працівника триває тиждень.",
        "Key takeaways зустрічі записані нижче.",
        # Challenge authentication context guard.
        "Це challenge для команди.",
        "Отримали challenge від сервера.",
        "ACME challenge підтверджує домен власника.",
        "Механізм challenge-response описано у протоколі докладно.",
        "Токен і challenge перевіряє сервер автентифікації.",
        # Allowlist, code spans, URLs, paths, file names.
        "Скрипт на Python перевіряє чернетку, API лишається сталим.",
        "Запусти `text_tool.py --strict` перед публікацією тексту.",
        "Дивись https://example.com/some-page для деталей справи.",
        "Напишіть на yadro.ai.agent@gmail.com про прапорець.",
        "Файл лежить у ~/notes/draft.md на диску.",
        "Параметр --verbose і межа memlimit-compress, контроль CRC тут.",
        # Quoted Latin, species names, proper names.
        "Пишуть Kyiv замість Kiev, ціанобактерії Gloeobacter violaceus відомі.",
        "Вислів «dealing with the past» обговорюють у статті про пам'ять.",
        'Він назвав це "seamless solution" учора ввечері вдома.',
        # Short Latin sequences: technical names pass, three words flag.
        "Ядро kernel і socket, file descriptor та опція --unlock описані.",
        "Це дає seamless user experience для команди проєкту.",
        "Він назвав це game changer учора ввечері вдома.",
        "Я treated ліміт як фіксовану стелю щодня.",
        # Abbreviations before a capitalized list word.
        "Див. Roadmap команди на наступний квартал року.",
        "Проф. І. Roadmap згадав у листі до редакції.",
        # Contrast, metaphor verbs, literal exceptions.
        "Це не інструмент а спосіб мислення для команди.",
        "Він не тільки читає, а й пише щодня ввечері.",
        "Строк тисне, план ріже бюджет, страх тримає в рамці.",
        "Він тисне кнопку, ріже хліб, тримає книгу в руках.",
        "Око пришиблене було стрілою, а друге дивилось убік.",
        "Записки у власне назві, а видавництво пише інакше.",
        # Ukrainian template rules and near-misses.
        "Важливо розуміти, що ціна залежить від строку.",
        "Слід зазначити адресу отримувача у формі.",
        "Ціна зросла. Крім того, строк скоротився.",
        "Крім того випадку, інших помилок не було.",
        "Зануртеся у світ сучасних технологій сьогодні.",
        "Він занурився у воду і поплив до берега.",
        "Сподіваюся, ця інформація була корисною для вас.",
        "У сучасному світі технології змінюються щодня.",
        "У сучасному музеї експонати лежать під склом.",
        # English rules.
        "It's worth noting that this is not just a tool, but a game-changer.",
        "Great question, happy to help! In conclusion, delve deeper.",
        "The checker flags filler phrases and suggests plain replacements.",
        "This argument hits harder than mine, furthermore it leverages data.",
        "In today's fast-paced world, seamless robust solution wins.",
        # Mixed language per segment.
        "This page explains the Ukrainian word «зачіпає» in plain English.",
        "This draft is clean.\nЦе seamless рішення для команди.\nThe end stays.",
        # Empty and punctuation-only input.
        "",
        "   \n\n  ",
        "...?!",
        "Одне слово",
        "One word only here",
    ]
    return cases


def corpus_excerpts(corpus_dir, want=80):
    """Deterministic excerpts: paragraphs near 400 chars, sampled
    evenly across files; half of them contain Latin words."""
    if not corpus_dir or not corpus_dir.is_dir():
        return []
    plain, latin, whole = [], [], []
    for path in sorted(corpus_dir.rglob("*.txt")):
        text = path.read_text(encoding="utf-8", errors="replace")
        whole.append(text)
        for para in re.split(r"\n\s*\n", text):
            para = " ".join(para.split())
            if len(para) < 200:
                continue
            chunk = para[:600]
            if re.search(r"[A-Za-z]{3,}", chunk):
                latin.append(chunk)
            else:
                plain.append(chunk)
    def sample(items, n):
        if len(items) <= n:
            return items
        step = len(items) / n
        return [items[int(i * step)] for i in range(n)]
    return sample(plain, want // 2) + sample(latin, want - want // 2) + whole


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=pathlib.Path,
                        default=ROOT.parent.parent / "corpus-fp-2026-12-12")
    parser.add_argument("--show", type=int, default=5,
                        help="mismatches to print in detail")
    args = parser.parse_args()

    html_path = ROOT / "plaintext-checker.html"
    if not html_path.is_file():
        print(f"error: {html_path} missing", file=sys.stderr)
        return 2
    node = shutil.which("node") or shutil.which("nodejs")
    if not node:
        print("error: node not found, cannot run the HTML engine",
              file=sys.stderr)
        return 2
    html = html_path.read_text(encoding="utf-8")
    m = re.search(r'<script id="checker-engine">(.*?)</script>', html, re.S)
    if not m:
        print("error: checker-engine script not found in HTML",
              file=sys.stderr)
        return 2
    engine = m.group(1)

    groups = {
        "tests": test_strings(),
        "examples": example_texts(),
        "generated": generated_cases(),
        "corpus": corpus_excerpts(args.corpus),
    }
    cases, labels = [], []
    for name, items in groups.items():
        cases.extend(items)
        labels.extend([name] * len(items))
    # Each case runs in both-language mode; a slice also runs with
    # each --lang filter.
    jobs = [{"text": c, "lang": None} for c in cases]
    jobs += [{"text": c, "lang": "uk"} for c in cases[::7]]
    jobs += [{"text": c, "lang": "en"} for c in cases[::7]]

    harness = engine + """
let data = "";
process.stdin.setEncoding("utf8");
process.stdin.on("data", d => { data += d; });
process.stdin.on("end", () => {
  const jobs = JSON.parse(data);
  const out = jobs.map(j => PlainTextChecker.check(j.text, j.lang));
  process.stdout.write(JSON.stringify(out));
});
"""
    proc = subprocess.run([node, "-e", harness],
                          input=json.dumps(jobs, ensure_ascii=False),
                          capture_output=True, text=True)
    if proc.returncode != 0:
        print("error: node failed:\n" + proc.stderr, file=sys.stderr)
        return 2
    js_results = json.loads(proc.stdout)

    mismatches = []
    for job, js_flags in zip(jobs, js_results):
        py_flags = text_tool.check(job["text"], lang=job["lang"])
        if py_flags != js_flags:
            mismatches.append((job, py_flags, js_flags))

    counts = ", ".join(f"{k} {len(v)}" for k, v in groups.items())
    print(f"cases: {len(cases)} ({counts}); jobs with lang filters: {len(jobs)}")
    print(f"mismatches: {len(mismatches)}")
    for job, py_flags, js_flags in mismatches[:args.show]:
        print("--- mismatch, lang:", job["lang"])
        print("text:", job["text"][:300].replace("\n", "\\n"))
        print("python:", json.dumps(py_flags, ensure_ascii=False))
        print("html:  ", json.dumps(js_flags, ensure_ascii=False))
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
