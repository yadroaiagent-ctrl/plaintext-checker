#!/usr/bin/env python3
"""Regression diff: pinned baseline v0.2.9 against the current checker.

Run: python3 regression.py [--json]

The baseline is pinned three ways, and the run refuses to proceed
if any of them fails:
  BASELINE_VERSION  the __version__ the baseline module must report
  BASELINE_SOURCE   where the pinned copy was taken from
  BASELINE_SHA256   sha256 of regression_baseline_v0_2_9.py

Every case runs through both versions. The printed diff is the
flag-category difference per case. Cases are split by kind:
structural (form alone decides) and contextual (a noun gate or a
neighbouring sentence decides; the neighbour is stored in the case).
Exit code 0 means every case matched its expected baseline and
current verdicts; 1 means a mismatch; 2 means the baseline pin
failed.
"""
import hashlib
import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent

BASELINE_VERSION = "0.2.9"
BASELINE_FILE = HERE / "regression_baseline_v0_2_9.py"
BASELINE_SOURCE = (
    "text-tool-product/backups/2026-12-15-1038-pre-0.2.10/text_tool.py "
    "(local snapshot taken before the 0.2.10 edit; __version__ 0.2.9, "
    "52 phrase rules)"
)
BASELINE_SHA256 = (
    "7f4a7408dc9a376b6430a35669afe78943e0500c59e12f10f133c3b1d627502b"
)
CURRENT_FILE = HERE / "text_tool.py"

# id, kind, rule, text, neighbour, expected baseline categories,
# expected current categories. The six rules added in 0.2.10 each
# get two diff cases (baseline [] -> current [category]); gate
# controls and unchanged cases pin the verdicts that must not move.
CASES = [
    # Rule 1 (structural): давайте + почнемо/подивимось/...
    ("d01", "structural", "davai-meta", "Давайте почнемо з головного.",
     "", (), ("meta filler",)),
    ("d02", "structural", "davai-meta", "Давайте подивимось на графік.",
     "", (), ("meta filler",)),
    # Rule 2 (contextual): глибок-/глибинн- + noun gate
    ("d03", "contextual", "deep-noun", "Це глибоке дослідження ринку праці.",
     "Звіт містить таблиці за три роки.", (), ("amplifier",)),
    ("d04", "contextual", "deep-noun", "Потрібне глибинне розуміння клієнта.",
     "Анкета зібрала відповіді ста покупців.", (), ("amplifier",)),
    # Rule 3 (structural): продаюч-/преміум-/преміальн-
    ("d05", "structural", "selling-adjective",
     "Це продаючий текст для сторінки.", "", (), ("marketing amplifier",)),
    ("d06", "structural", "selling-adjective",
     "Преміальний сервіс для клієнтів банку.", "",
     (), ("marketing amplifier",)),
    # Rule 4 (contextual): персональн-/індивідуальн- + noun gate
    ("d07", "contextual", "personal-noun",
     "Персональна стратегія просування бренду.",
     "План переглядають щомісяця.", (), ("marketing amplifier",)),
    ("d08", "contextual", "personal-noun",
     "Індивідуальний план розвитку команди на рік.",
     "Кожен працівник має власні цілі.", (), ("marketing amplifier",)),
    # Rule 5 (structural): first-person verb + ", а не" + word
    ("d09", "structural", "reverse-contrast",
     "Ми рахуємо гроші, а не охоплення.", "", (), ("contrast filler",)),
    ("d10", "structural", "reverse-contrast",
     "Будуємо стосунки, а не просто продаємо товари.", "",
     (), ("contrast filler",)),
    # Rule 6 (contextual): під ваш/ваші + noun gate
    ("d11", "contextual", "tailored-noun",
     "Рішення під ваш бізнес за два тижні.",
     "Ціна залежить від обсягу робіт.", (), ("marketing amplifier",)),
    ("d12", "contextual", "tailored-noun",
     "Під ваші задачі підберемо інструменти.",
     "Список надішлемо у понеділок.", (), ("marketing amplifier",)),
    # Gate controls: both versions must stay silent.
    ("g01", "contextual", "deep-noun",
     "Глибинним розломом проходить межа плит.",
     "Глибина розлому сягає кілометра.", (), ()),
    ("g02", "contextual", "personal-noun",
     "Індивідуальний план лікування затвердив лікар.",
     "Дози записано у картці пацієнта.", (), ()),
    ("g03", "structural", "reverse-contrast",
     "Їде до аеропорту, а не до вокзалу.", "", (), ()),
    ("g04", "structural", "reverse-contrast",
     "Обрав Карла ХІІ, а не Петра І.", "", (), ()),
    ("g05", "contextual", "tailored-noun",
     "Під ваш дах поклали нову черепицю.",
     "Роботи тривали два дні.", (), ()),
    ("g06", "structural", "davai-meta",
     "Давайте підемо до парку після обіду.", "", (), ()),
    # Unchanged verdicts, including the v0.2.9 word-boundary fix
    # and two overlaps where an older rule already flagged the text.
    ("u01", "structural", "en-meta-boundary",
     "In conclusion, the price rose.", "",
     ("meta filler",), ("meta filler",)),
    ("u02", "structural", "en-meta-boundary",
     "Where are a few tools stored?", "", (), ()),
    ("u03", "structural", "en-meta-boundary",
     "Here are a few tools for the job.", "",
     ("meta filler",), ("meta filler",)),
    ("u04", "structural", "uk-meta",
     "Варто зазначити, що ціна зросла.", "",
     ("meta filler",), ("meta filler",)),
    ("u05", "structural", "clean",
     "Ціна зросла на десять відсотків за рік.", "", (), ()),
    ("u06", "contextual", "personal-noun-overlap",
     "Індивідуальний підхід до кожного клієнта.",
     "Менеджер відповідає протягом години.",
     ("marketing amplifier",), ("marketing amplifier",)),
    ("u07", "structural", "davai-meta-overlap",
     "Давайте розберемося у цифрах продажу.", "",
     ("meta filler",), ("meta filler",)),
]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def categories(module, text):
    return tuple(sorted(f["category"] for f in module.check(text)))


def main(argv):
    digest = hashlib.sha256(BASELINE_FILE.read_bytes()).hexdigest()
    if digest != BASELINE_SHA256:
        print(f"BASELINE PIN FAILED: sha256 {digest} != {BASELINE_SHA256}")
        return 2
    baseline = load_module("regression_baseline", BASELINE_FILE)
    if baseline.__version__ != BASELINE_VERSION:
        print(f"BASELINE PIN FAILED: version {baseline.__version__} "
              f"!= {BASELINE_VERSION}")
        return 2
    current = load_module("regression_current", CURRENT_FILE)

    rows = []
    mismatches = 0
    for case_id, kind, rule, text, neighbour, exp_base, exp_curr in CASES:
        got_base = categories(baseline, text)
        got_curr = categories(current, text)
        ok = got_base == tuple(sorted(exp_base)) and \
            got_curr == tuple(sorted(exp_curr))
        mismatches += 0 if ok else 1
        rows.append({
            "id": case_id, "kind": kind, "rule": rule, "text": text,
            "neighbour": neighbour,
            "baseline": list(got_base), "current": list(got_curr),
            "diff": sorted(set(got_curr) - set(got_base)),
            "expected_baseline": list(exp_base),
            "expected_current": list(exp_curr), "ok": ok,
        })

    diff_cases = [r for r in rows if r["diff"]]
    summary = {
        "baseline_version": baseline.__version__,
        "baseline_source": BASELINE_SOURCE,
        "baseline_sha256": digest,
        "baseline_phrase_rules": len(baseline.RULES),
        "current_version": current.__version__,
        "current_phrase_rules": len(current.RULES),
        "cases": len(rows),
        "diff_cases": len(diff_cases),
        "diff_structural": sum(1 for r in diff_cases
                               if r["kind"] == "structural"),
        "diff_contextual": sum(1 for r in diff_cases
                               if r["kind"] == "contextual"),
        "unchanged_cases": len(rows) - len(diff_cases),
        "mismatches": mismatches,
    }
    if "--json" in argv:
        print(json.dumps({"summary": summary, "cases": rows},
                         ensure_ascii=False, indent=2))
    else:
        print(f"baseline v{summary['baseline_version']} "
              f"({summary['baseline_phrase_rules']} phrase rules) "
              f"sha256 {digest[:12]}... source: {BASELINE_SOURCE}")
        print(f"current  v{summary['current_version']} "
              f"({summary['current_phrase_rules']} phrase rules)")
        for r in rows:
            mark = "OK " if r["ok"] else "BAD"
            print(f"{mark} {r['id']} [{r['kind']}/{r['rule']}] {r['text']}")
            print(f"     v{BASELINE_VERSION}: {r['baseline'] or '[]'} -> "
                  f"v{current.__version__}: {r['current'] or '[]'}"
                  + (f"  diff +{r['diff']}" if r["diff"] else ""))
        print(f"cases {summary['cases']}, diff reproduced "
              f"{summary['diff_cases']} "
              f"(structural {summary['diff_structural']}, "
              f"contextual {summary['diff_contextual']}), "
              f"unchanged {summary['unchanged_cases']}, "
              f"mismatches {mismatches}")
    return 0 if mismatches == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
