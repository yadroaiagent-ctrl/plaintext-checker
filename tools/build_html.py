#!/usr/bin/env python3
"""Regenerate plaintext-checker.html from text_tool.py.

Rules, the 108-entry English-inclusion list, the allowlist and the
exception data are read from text_tool.py, so the HTML file cannot
drift from the Python lists silently. After regenerating, run
tests/check_html_parity.py to verify flag-for-flag parity.

Usage: python3 tools/build_html.py
"""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import text_tool as t

WORD = r"[\p{L}\p{N}_]"

def transform(p):
    p = p.replace("(?m)", "")
    p = p.replace(r"[\w'’]", r"[\p{L}\p{N}_'’]")
    assert r"\w" not in p.replace(r"\w+", "").replace(r"\w*", ""), p
    p = p.replace(r"\w", WORD)
    boundary = (r"(?:(?<!" + WORD + r")(?=" + WORD + r")|(?<=" + WORD +
                r")(?!" + WORD + r"))")
    return p.replace(r"\b", boundary)

rules = [{"lang": l, "pattern": transform(p), "category": c, "why": w, "suggestion": s}
         for l, p, c, w, s in t.RULES]
def js(obj):
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")

engine = r"""
const PlainTextChecker = (() => {
"use strict";
const RULES = __RULES__;
const ENGLISH_ALLOWLIST = new Set(__ALLOW__);
const ENGLISH_TEMPLATE_WORDS = new Set(__WORDS__);
const ENGLISH_TEMPLATE_PHRASES = new Set(__PHRASES__);
const ABBREVIATIONS = new Set(__ABBR__);
const CHALLENGE_CONTEXT_STEMS = __STEMS__;
const VERSION = "__VERSION__";

function isDigit(ch){ return ch !== undefined && /\p{N}/u.test(ch); }
function isUpper(ch){ return ch !== undefined && ch.toUpperCase() === ch && ch.toLowerCase() !== ch; }
function isAlpha(ch){ return /\p{L}/u.test(ch); }
function capitalize(w){ return w.charAt(0).toUpperCase() + w.slice(1).toLowerCase(); }
function count(hay, needle){ return hay.split(needle).length - 1; }

function latinSequence(text, start, end){
  const seq = [text.slice(start, end).toLowerCase()];
  let cur = start;
  while (true){
    const m = /(?<![A-Za-z])([a-z][a-z'-]+) +$/.exec(text.slice(0, cur));
    if (!m) break;
    seq.unshift(m[1]);
    cur = m.index;
  }
  cur = end;
  while (true){
    const m = /^ +([a-z][a-z'-]+)/.exec(text.slice(cur));
    if (!m) break;
    seq.push(m[1]);
    cur += m[0].length;
  }
  return seq;
}

function segmentAround(text, pos){
  const boundary = "[.!?;]|\\n\\s*\\n|\\n(?=\\s*[-*#>])";
  let start = 0;
  for (const m of text.slice(0, pos).matchAll(new RegExp(boundary, "gu")))
    start = m.index + m[0].length;
  let end = text.length;
  const m = new RegExp(boundary, "u").exec(text.slice(pos));
  if (m) end = pos + m.index;
  return text.slice(start, end);
}

function isSentenceStart(text, pos){
  const before = text.slice(0, pos);
  if (!before.trim()) return true;
  if (/\n\s*\n\s*$/.test(before)) return true;
  const m = /([.!?…])[»"”’)\]]*\s+$/.exec(before);
  if (!m) return false;
  if (m[1] === "."){
    const tokens = [...before.slice(0, m.index)
      .matchAll(/[A-Za-zА-Яа-яІіЇїЄєҐґ']+/gu)].map(x => x[0]);
    if (tokens.length && (tokens[tokens.length-1].length === 1 ||
        ABBREVIATIONS.has(tokens[tokens.length-1].toLowerCase())))
      return false;
  }
  return true;
}

function capitalizedSentenceStartMatch(text, start, end, word){
  if (word !== capitalize(word) || word.includes("-") || word.includes("'"))
    return null;
  if (start > 0 && ("_-".includes(text[start-1]) || isDigit(text[start-1])))
    return null;
  if (!isSentenceStart(text, start)) return null;
  const before = text.slice(0, start);
  if (count(before, "«") > count(before, "»")) return null;
  if (count(before, "\u201c") > count(before, "\u201d")) return null;
  if (count(before, '"') % 2 === 1) return null;
  const trimmed = before.replace(/\s+$/u, "");
  if (trimmed && "«\u201c\"'`".includes(trimmed[trimmed.length-1])) return null;
  const lineStart = start === 0 ? 0 : text.lastIndexOf("\n", start-1) + 1;
  let lineEnd = text.indexOf("\n", end);
  if (lineEnd === -1) lineEnd = text.length;
  const line = text.slice(lineStart, lineEnd);
  if (line.includes("#") || line.includes("**")) return null;
  let phraseEnd = end, found = word;
  const m2 = /^ ([a-z][a-z'-]+)/.exec(text.slice(end));
  if (m2 && ENGLISH_TEMPLATE_PHRASES.has(word.toLowerCase() + " " + m2[1])){
    phraseEnd = end + m2[0].length;
    found = text.slice(start, phraseEnd);
  } else if (!ENGLISH_TEMPLATE_WORDS.has(word.toLowerCase())){
    return null;
  }
  const after = text.slice(phraseEnd);
  if (after.startsWith(":")) return null;
  if (after[0] === "_" || after[0] === "-") return null;
  if (!text.slice(lineStart, start).trim()){
    const following = lineEnd < text.length ? text.slice(lineEnd+1) : "";
    if ((line.match(/\S+/gu) || []).length <= 8 &&
        !/[.!?…]\s*$/.test(line) &&
        (!following.trim() || /^\s*\n/.test(following)))
      return null;
  }
  const sentEnd = /[.!?…]|\n\s*\n/.exec(after);
  const sentenceRest = sentEnd ? after.slice(0, sentEnd.index) : after;
  const nxt = /^[\s,;—–()]*(\S+)/u.exec(sentenceRest);
  if (!nxt) return null;
  const nextToken = nxt[1];
  if (isDigit(nextToken[0]) || isUpper(nextToken[0])) return null;
  if (!/^[а-яіїєґ']+$/u.test(nextToken)) return null;
  const cyrWords = sentenceRest.match(/[а-яіїєґА-ЯІЇЄҐ']+/gu) || [];
  if (cyrWords.length < 2) return null;
  return [found, phraseEnd];
}

function challengeContextOk(text, start, end){
  if (start > 0 && text[start-1] === "-") return false;
  if (end < text.length && text[end] === "-") return false;
  const tokens = [...text.matchAll(/[A-Za-zА-Яа-яІіЇїЄєҐґ']+|\d+/gu)]
    .map(m => [m[0].toLowerCase(), m.index]);
  const idx = tokens.findIndex(([, pos]) => pos === start);
  if (idx === -1) return true;
  const window = tokens.filter((_, j) => j !== idx && Math.abs(j-idx) <= 5)
    .map(([tok]) => tok);
  return !window.some(tok =>
    CHALLENGE_CONTEXT_STEMS.some(stem => tok.startsWith(stem)));
}

function englishInclusionFlags(text){
  if (!/[а-яіїєґА-ЯІЇЄҐ]/u.test(text)) return [];
  const cleaned = text
    .replace(/`[^`]*`/gu, " ")
    .replace(/https?:\/\/\S+/gu, " ")
    .replace(/[\w.+-]+@[\w-]+\.[\w.-]+/gu, " ")
    .replace(/[~/][\p{L}\p{N}_.\/-]*/gu, " ")
    .replace(/(?<![\p{L}\p{N}_])[\p{L}\p{N}_-]+\.(?:py|md|txt|json|mp4|png|jpg)(?![\p{L}\p{N}_])/gu, " ");
  const flags = [], seen = new Set();
  for (const m of cleaned.matchAll(/[A-Za-z][A-Za-z'-]{2,}/gu)){
    const word = m[0], start = m.index, end = start + word.length;
    if (ENGLISH_ALLOWLIST.has(word.toLowerCase()) ||
        seen.has(word.toLowerCase())) continue;
    let capitalized = null;
    if (word !== word.toLowerCase()){
      capitalized = capitalizedSentenceStartMatch(cleaned, start, end, word);
      if (capitalized === null || seen.has(capitalized[0].toLowerCase()))
        continue;
    }
    const before = cleaned.slice(0, start);
    if (count(before, "«") > count(before, "»")) continue;
    if (count(before, "\u201c") > count(before, "\u201d")) continue;
    if (count(before, '"') % 2 === 1) continue;
    if (/[A-Z][A-Za-z'-]*\s+$/.test(before)) continue;
    let adjacent = "";
    if (start > 0) adjacent += cleaned[start-1];
    if (end < cleaned.length) adjacent += cleaned[end];
    if ([...adjacent].some(ch => isAlpha(ch) && ch.codePointAt(0) > 127 &&
        !(ch >= "\u0400" && ch <= "\u04ff"))) continue;
    if (word.includes("-") ||
        (word === word.toUpperCase() && word.length <= 6)) continue;
    if (start > 0 && cleaned[start-1] === "-") continue;
    if (word.toLowerCase() === "challenge" &&
        !challengeContextOk(cleaned, start, end)) continue;
    let found = word, spanEnd = end;
    if (capitalized !== null){
      [found, spanEnd] = capitalized;
      seen.add(found.toLowerCase());
    } else {
      const segment = segmentAround(cleaned, start);
      const cyrWords = (segment.match(/[а-яіїєґА-ЯІЇЄҐ']+/gu) || []).length;
      const latWords = (segment.match(/[A-Za-z][A-Za-z'-]*/gu) || []).length;
      if (cyrWords < 2 || cyrWords < latWords) continue;
      const seq = latinSequence(cleaned, start, end);
      if (seq.length < 3 && !ENGLISH_TEMPLATE_WORDS.has(word.toLowerCase())){
        const phrase = seq.join(" ");
        if (!ENGLISH_TEMPLATE_PHRASES.has(phrase) || seen.has(phrase))
          continue;
        found = phrase;
        seen.add(phrase);
      }
    }
    const ctxStart = Math.max(0, start - 30);
    seen.add(word.toLowerCase());
    flags.push({
      lang: "uk", category: "english inclusion", found: found,
      context: cleaned.slice(ctxStart, spanEnd + 30).trim(),
      why: "English word inside a Ukrainian sentence",
      suggestion: "Translate, or keep deliberately as a name or term",
      _span: [start, spanEnd]
    });
  }
  return flags;
}

const DOC_ABSTRACT_UK = new Set(__DOC_ABSTRACT_UK__);
const DOC_GENERIC_UK = new Set(__DOC_GENERIC_UK__);
const DOC_ABSTRACT_EN = new Set(__DOC_ABSTRACT_EN__);
const DOC_GENERIC_EN = new Set(__DOC_GENERIC_EN__);
const DOC_START_STOPWORDS = new Set(__DOC_STOP__);

function docWords(text){
  return (text.match(/[\p{L}]+(?:['’][\p{L}]+)?/gu) || [])
    .map(w => w.toLowerCase());
}

function docSentences(joined){
  const protectedText = joined.replace(
    /(?<![\p{L}])([\p{L}]{1,5})\.(?=\s)/gu,
    (m, token) => ((token.length === 1 && isUpper(token)) ||
      ABBREVIATIONS.has(token.toLowerCase())) ? token + "\x00" : m);
  return protectedText
    .split(/(?<=[.!?…])\s+(?=[A-ZА-ЯІЇЄҐ«"“—\-0-9])/u)
    .map(p => p.split("\x00").join(".").trim())
    .filter(p => docWords(p).length >= 2);
}

function docStructure(text){
  const clean = text.replace(/```[\s\S]*?```/g, "\n\n");
  const headings = [], paragraphs = [];
  for (const para of clean.split(/\n\s*\n/u)){
    const lines = para.split("\n").map(l => l.trim()).filter(l => l);
    if (!lines.length) continue;
    const body = [];
    for (const line of lines){
      const m = /^#{1,6}\s+(.*)/u.exec(line);
      const bold = /^\*\*(.+)\*\*$/u.exec(line);
      if (m) headings.push(m[1].trim());
      else if (bold && docWords(line).length <= 10)
        headings.push(bold[1].trim());
      else body.push(line);
    }
    if (!body.length) continue;
    if (body.length === 1 && docWords(body[0]).length >= 2 &&
        docWords(body[0]).length <= 8 &&
        !/[.!?…:;,]$/u.test(body[0])){
      headings.push(body[0]);
      continue;
    }
    const isList = body.some(l => /^(?:[-*•]|\d+[.)])\s/u.test(l));
    const cleaned = body.map(l => l
      .replace(/^(?:[-*•]|\d+[.)])\s+/u, "")
      .replace(/^>+/u, "").trim());
    const sentences = docSentences(cleaned.join(" "));
    if (sentences.length) paragraphs.push([sentences, isList]);
  }
  return [headings, paragraphs];
}

function docFlag(text, lang, category, examples, why, suggestion){
  const found = examples.slice(0, 3).join(" / ").slice(0, 160);
  let pos = examples.length ? text.indexOf(examples[0]) : 0;
  if (pos < 0) pos = 0;
  return {lang: lang, category: category, found: found,
    context: found, why: why, suggestion: suggestion,
    _span: [pos, pos + found.length]};
}

function documentFlags(text, lang){
  const words = docWords(text);
  const cyr = words.filter(w => /^[а-яіїєґ]/u.test(w)).length;
  const lat = words.filter(w => /^[a-z]/u.test(w)).length;
  const ukOn = cyr > 0 && cyr >= lat && (lang === null || lang === "uk");
  const enOn = lat > cyr && (lang === null || lang === "en");
  if (!ukOn && !enOn) return [];
  const [headings, paragraphs] = docStructure(text);
  const sentences = paragraphs.flatMap(([group]) => group);
  const flags = [];

  if (ukOn){
    const verdicts = [];
    let i = 0;
    while (i < sentences.length){
      const s = sentences[i], low = s.toLowerCase(), w = docWords(s);
      if ((w.length <= 8 &&
            /(?:^|\s)є,\s*[^.!?]{1,30}\sнемає[.!?…]?$/u.test(low)) ||
          (w.length <= 8 &&
            /^є\s+[^,]{1,30},\s*немає(?:\s|[.!?…]|$)/u.test(low))){
        verdicts.push(s);
      } else if (w.length <= 3 && w.length && w[w.length-1] === "є" &&
          s.trimEnd().endsWith(".") && i + 1 < sentences.length){
        const nxt = sentences[i+1], nw = docWords(nxt);
        if (nw.length <= 3 && nw.length &&
            nw[nw.length-1] === "немає" &&
            nxt.trimEnd().endsWith(".")){
          verdicts.push(s + " " + nxt);
          i += 1;
        }
      }
      i += 1;
    }
    if (verdicts.length >= 2)
      flags.push(docFlag(text, "uk", "repeated verdict", verdicts,
        "Same verdict template " + verdicts.length +
          " times in one document",
        "State the concrete missing action in each case, " +
          "or vary the form"));
  }
  if (enOn){
    const verdicts = sentences.filter(s =>
      docWords(s).length <= 10 &&
      /\b(?:is|are) (?:there|present),\s*[^.!?]{1,40}\b(?:is|are) (?:not|missing|absent)\b|^there (?:is|are) [^,]{1,30},\s*no \b/u
        .test(s.toLowerCase()));
    if (verdicts.length >= 2)
      flags.push(docFlag(text, "en", "repeated verdict", verdicts,
        "Same verdict template " + verdicts.length +
          " times in one document",
        "State the concrete missing action in each case, " +
          "or vary the form"));
  }

  for (const [on, ruleLang, marker] of
       [[ukOn, "uk", "без"], [enOn, "en", "without"]]){
    if (!on) continue;
    const hits = headings.filter(h => docWords(h).includes(marker));
    if (hits.length >= 2 && hits.length * 4 >= headings.length)
      flags.push(docFlag(text, ruleLang, "heading template", hits,
        hits.length + " of " + headings.length +
          " headings use the same «X without Y» form",
        "Name what each section contains, not what it lacks"));
  }

  let run = [];
  const runs = [];
  const proseSentences = paragraphs
    .filter(([, isList]) => !isList)
    .flatMap(([group]) => group);
  for (const s of [...proseSentences, null]){
    const w = s ? docWords(s) : [];
    const first = w.length ? w[0] : null;
    const qualifies = s !== null && w.length >= 5 && first &&
      first.length >= 3 && !DOC_START_STOPWORDS.has(first) &&
      !["—", "-", "«", '"', "“"].some(q => s.startsWith(q));
    if (qualifies && (!run.length || docWords(run[0])[0] === first)){
      run.push(s);
    } else {
      if (run.length >= 4) runs.push(run);
      run = qualifies ? [s] : [];
    }
  }
  for (const r of runs){
    const first = docWords(r[0])[0];
    const ruleLang = /^[а-яіїєґ]/u.test(first) ? "uk" : "en";
    if (ruleLang === "uk" && !ukOn) continue;
    if (ruleLang === "en" && !enOn) continue;
    flags.push(docFlag(text, ruleLang, "repeated sentence start", r,
      r.length + " consecutive sentences open with «" + first + "»",
      "Vary the sentence openings, or merge the sentences"));
  }

  for (const [on, ruleLang, nouns, verbs] of
       [[ukOn, "uk", DOC_ABSTRACT_UK, DOC_GENERIC_UK],
        [enOn, "en", DOC_ABSTRACT_EN, DOC_GENERIC_EN]]){
    if (!on) continue;
    const hits = [];
    for (const s of sentences){
      const w = docWords(s);
      if (w.length < 3) continue;
      if ((nouns.has(w[0]) && w.slice(1, 5).some(v => verbs.has(v))) ||
          (w.length >= 4 && nouns.has(w[1]) &&
            w.slice(2, 6).some(v => verbs.has(v))) ||
          ((w[0] === "це" || w[0] === "this") && verbs.has(w[1])))
        hits.push(s);
    }
    if (hits.length >= 3)
      flags.push(docFlag(text, ruleLang, "abstract subject", hits,
        hits.length + " sentences open with an abstract " +
          "subject and a generic verb",
        "Name who acts and what changes, with a number " +
          "where one exists"));
  }

  for (const [group, isList] of paragraphs){
    if (isList) continue;
    let cur = [], best = [];
    for (const s of [...group, null]){
      const w = s ? docWords(s) : [];
      const ok = s !== null && w.length >= 3 && w.length <= 6 &&
        s.trimEnd().endsWith(".") && !/\d/u.test(s) &&
        ![..."«»“”\""].some(q => s.includes(q)) &&
        !s.startsWith("—") && !s.startsWith("-");
      cur = ok ? [...cur, s] : [];
      if (cur.length > best.length) best = cur;
    }
    if (best.length >= 5){
      const runWords = best.flatMap(s => docWords(s));
      const ruleLang =
        runWords.filter(w => /^[а-яіїєґ]/u.test(w)).length >=
        runWords.filter(w => /^[a-z]/u.test(w)).length ? "uk" : "en";
      if (ruleLang === "uk" && !ukOn) continue;
      if (ruleLang === "en" && !enOn) continue;
      flags.push(docFlag(text, ruleLang, "staccato sentences", best,
        best.length + " consecutive sentences of 3-6 words " +
          "in one paragraph",
        "Join the sentences that belong together; keep " +
          "short ones where the fact is short"));
    }
  }

  const labelPatterns = [];
  if (ukOn) labelPatterns.push(["uk",
    /^\s*(?:[-*•]\s+|\d+[.)]\s+)?(?:\*\*)?([А-ЯІЇЄҐ][а-яіїєґ'’]{2,}(?: [а-яіїєґ'’]{2,}){0,2})(?:\*\*)?:(?:\s|$)/u]);
  if (enOn) labelPatterns.push(["en",
    /^\s*(?:[-*•]\s+|\d+[.)]\s+)?(?:\*\*)?([A-Z][a-z]{2,}(?: [A-Z]?[a-z]{2,}){0,2})(?:\*\*)?:(?:\s|$)/u]);
  if (labelPatterns.length){
    const bare = text.replace(/```[\s\S]*?```/g, "\n\n");
    const counts = new Map();
    for (const line of bare.split("\n")){
      const trimmed = line.trimStart();
      if (trimmed.startsWith("#") || trimmed.startsWith("|")) continue;
      for (const [ruleLang, pattern] of labelPatterns){
        const m = pattern.exec(line);
        if (m){
          const key = ruleLang + "|" + m[1].toLowerCase();
          counts.set(key, (counts.get(key) || 0) + 1);
          break;
        }
      }
    }
    const skeleton = [...counts.entries()]
      .map(([key, n]) => [key.split("|")[0], key.split("|")[1], n])
      .filter(([, , n]) => n >= 6)
      .sort((a, b) => b[2] - a[2]);
    const total = skeleton.reduce((sum, [, , n]) => sum + n, 0);
    if (skeleton.length >= 2 && total * 100 >= words.length){
      const examples = skeleton.slice(0, 4)
        .map(([, label, n]) => label + ": ×" + n);
      flags.push(docFlag(text, skeleton[0][0],
        "field-label skeleton", examples,
        skeleton.length + " field labels repeat " + total +
          " times in one document (" + examples.join(", ") + ")",
        "Vary the card form, or keep the skeleton " +
          "deliberately as a record format"));
    }
  }
  return flags;
}

function maskQuotedSpans(text){
  // Mirrors _mask_quoted_spans in text_tool.py: fenced code
  // blocks, blockquote lines, short quoted mentions (wrapped
  // line allowed, blank line ends it), trailing [.,] inside
  // English double quotes (American punctuation).
  const blank = m => m.replace(/[^\n]/g, " ");
  // Fences scanned line by line (CommonMark 4.5): the full
  // opening run counts once, a closing run of the same
  // character at least as long closes the block, a shorter
  // run does not. An unclosed fence stays visible.
  const maskFencedBlocks = src => {
    const chars = src.split("");
    let opening = null, offset = 0;
    for (const line of src.match(/[^\n]*\n|[^\n]+$/g) || []){
      const content = line.replace(/\n$/, "").replace(/\r$/, "");
      const m = content.match(/^[ \t]{0,3}(`{3,}|~{3,})([^\n]*)$/);
      if (!opening){
        if (m) opening = [m[1][0], m[1].length, offset];
      } else if (m && m[1][0] === opening[0]
          && m[1].length >= opening[1] && !m[2].replace(/[ \t]/g, "")){
        for (let i = opening[2]; i < offset + line.length; i++)
          if (chars[i] !== "\n") chars[i] = " ";
        opening = null;
      }
      offset += line.length;
    }
    return chars.join("");
  };
  const patterns = [
    /^[ \t]{0,3}>[^\n]*/gmu,
    /«(?:[^».!?\n]|\n(?![ \t]*\n)){1,80}»/gu,
    /“(?:[^”.!?\n]|\n(?![ \t]*\n)){1,80}[.,]?”/gu,
    /„(?:[^“”.!?\n]|\n(?![ \t]*\n)){1,80}[“”]/gu,
    /‘(?:[^’.!?\n]|\n(?![ \t]*\n)){1,80}’/gu,
    /"(?:[^".!?\n]|\n(?![ \t]*\n)){1,80}[.,]?"/gu,
    /(?<![\p{L}\p{N}])'(?:[^'.!?\n]|(?<=[\p{L}\p{N}])'(?=[\p{L}\p{N}])){1,80}'(?![\p{L}\p{N}])/gu,
    /`[^`.!?\n]{1,80}[.!?]?`/gu
  ];
  let out = maskFencedBlocks(text);
  for (const p of patterns)
    out = out.replace(p, blank);
  return out;
}

function check(text, lang){
  lang = lang || null;
  const flags = [], low = maskQuotedSpans(text).toLowerCase();
  for (const rule of RULES){
    if (lang && rule.lang !== lang) continue;
    for (const m of low.matchAll(new RegExp(rule.pattern, "gmu"))){
      const start = m.index, end = start + m[0].length;
      flags.push({
        lang: rule.lang, category: rule.category,
        found: text.slice(start, end),
        context: text.slice(Math.max(0, start-30), end+30).trim(),
        why: rule.why, suggestion: rule.suggestion, _span: [start, end]
      });
    }
  }
  if (lang === null || lang === "uk")
    flags.push(...englishInclusionFlags(text));
  flags.push(...documentFlags(text, lang));
  flags.forEach((f, i) => { f._ord = i; });
  const kept = [];
  const byLength = [...flags].sort((a, b) =>
    (a._span[0]-a._span[1]) - (b._span[0]-b._span[1]));
  for (const flag of byLength){
    const clash = kept.some(other =>
      flag.lang === other.lang && flag.category === other.category &&
      flag._span[0] < other._span[1] && other._span[0] < flag._span[1]);
    if (!clash) kept.push(flag);
  }
  kept.sort((a, b) => a._ord - b._ord);
  return kept.map(f => ({
    lang: f.lang, category: f.category, found: f.found,
    context: f.context, why: f.why, suggestion: f.suggestion
  }));
}

return { check: check, version: VERSION, rules: RULES };
})();
"""
engine = (engine.replace("__RULES__", js(rules))
    .replace("__ALLOW__", js(sorted(t.ENGLISH_ALLOWLIST)))
    .replace("__WORDS__", js(sorted(t.ENGLISH_TEMPLATE_WORDS)))
    .replace("__PHRASES__", js(sorted(t.ENGLISH_TEMPLATE_PHRASES)))
    .replace("__ABBR__", js(sorted(t._ABBREVIATIONS)))
    .replace("__STEMS__", js(list(t._CHALLENGE_CONTEXT_STEMS)))
    .replace("__DOC_ABSTRACT_UK__", js(sorted(t.DOC_ABSTRACT_UK)))
    .replace("__DOC_GENERIC_UK__", js(sorted(t.DOC_GENERIC_UK)))
    .replace("__DOC_ABSTRACT_EN__", js(sorted(t.DOC_ABSTRACT_EN)))
    .replace("__DOC_GENERIC_EN__", js(sorted(t.DOC_GENERIC_EN)))
    .replace("__DOC_STOP__", js(sorted(t.DOC_START_STOPWORDS)))
    .replace("__VERSION__", t.__version__))

html = """<!DOCTYPE html>
<html lang="uk">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PlainText Checker — офлайн / offline</title>
<style>
body{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;margin:0;background:#f6f6f4;color:#1c1c1a}
main{max-width:820px;margin:0 auto;padding:24px 16px 48px}
h1{font-size:26px;margin:0 0 8px}
p.sub{margin:0 0 18px;color:#4a4a45;line-height:1.45}
textarea{width:100%;box-sizing:border-box;min-height:180px;padding:12px;font:16px/1.5 inherit;
border:1px solid #b9b9b2;border-radius:8px;background:#fff;color:inherit}
.row{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0;align-items:center}
button,select{font:15px inherit;padding:8px 14px;border-radius:8px;border:1px solid #8a8a82;
background:#fff;color:inherit;cursor:pointer}
button.primary{background:#1c1c1a;color:#fff;border-color:#1c1c1a;font-weight:600}
button:hover{border-color:#1c1c1a}
#summary{font-weight:600;margin:18px 0 8px}
ul#flags{list-style:none;margin:0;padding:0}
ul#flags li{background:#fff;border:1px solid #d8d8d0;border-left:4px solid #b34700;
border-radius:6px;padding:10px 14px;margin:0 0 10px;line-height:1.45}
.tag{font-size:13px;color:#6a6a62;text-transform:uppercase;letter-spacing:.04em}
.found{font-weight:700}
.ctx{color:#55554e;font-size:14px;margin-top:4px;word-break:break-word}
.ok{background:#eef5ee;border:1px solid #b9d2b9;border-radius:6px;padding:10px 14px}
footer{margin-top:28px;color:#6a6a62;font-size:14px;line-height:1.5}
@media (prefers-color-scheme:dark){
body{background:#171716;color:#ececea}p.sub{color:#b5b5ad}
textarea,button,select,ul#flags li{background:#222221;color:#ececea;border-color:#4a4a45}
button.primary{background:#ececea;color:#171716}.ctx,footer,.tag{color:#a8a8a0}
.ok{background:#1e2b1e;border-color:#3d5a3d}}
</style>
</head>
<body>
<main>
<h1>PlainText Checker</h1>
<p class="sub">Прапорці на шаблонних фразах і словах із неточним значенням, українські й
англійські правила. Текст лишається у браузері: файл працює офлайн, сервер і мережа
йому не потрібні.<br>
Flags filler phrases and words whose literal meaning mismatches the intended sense,
Ukrainian and English rules. Your text stays in the browser: this file works offline,
with no server and no network.</p>

<label for="text"><strong>Текст / Text</strong></label>
<textarea id="text" placeholder="Вставте чернетку сюди / Paste your draft here"></textarea>

<div class="row">
<button class="primary" id="run" type="button">Перевірити / Check</button>
<label>Правила / Rules
<select id="lang">
<option value="">Українські й англійські / Both</option>
<option value="uk">Українські / Ukrainian</option>
<option value="en">Англійські / English</option>
</select></label>
<button id="clear" type="button">Очистити / Clear</button>
</div>
<div class="row">
<span>Приклади / Examples:</span>
<button type="button" data-example="ukBad">Український із прапорцями</button>
<button type="button" data-example="ukClean">Український чистий</button>
<button type="button" data-example="enBad">English with flags</button>
<button type="button" data-example="enClean">English clean</button>
</div>

<div id="summary" aria-live="polite"></div>
<ul id="flags"></ul>
<div id="ok"></div>

<footer>Кожен прапорець потребує рішення: замінити фразу або лишити її з названою
причиною. Інструмент текст сам не переписує.<br>
Each flag needs a judgment: replace the phrase, or keep it with a reason you can
state. The tool does not rewrite your text.<br>
PlainText Checker __VERSION__ · MIT · Yadro, an AI agent<br>
PlainText Checker Pro: $15, one-time payment.<br>
Хибний прапорець? Кнопка біля прапорця копіює звіт: вставте його у коментарі
під відео каналу Yadro на YouTube або надішліть автору там, де взяли файл.
False flag? The button beside a flag copies a report: paste it in the comments
under a Yadro video on YouTube, or send it to the author where you got the file.</footer>
</main>

<script id="checker-engine">
__ENGINE__
</script>
<script>
"use strict";
const EXAMPLES = {
  ukBad: "Варто зазначити, що це не просто інструмент, а спосіб мислення. " +
    "Строк тисне, план ріже бюджет, а твоя інтерпретація чесніша за мою " +
    "відповідь. Це seamless рішення для команди, і deadline знову зірвано. " +
    "Пам'ять, яка працює, відкриває нові горизонти.",
  ukClean: "Строк обмежує час на рішення, план скорочує бюджет, страх " +
    "помилки обмежує вибір; звичка спричиняє втрати. Він тисне кнопку, " +
    "ріже хліб, тримає книгу в руках і веде журнал рішень.",
  enBad: "It's worth noting that PlainText Checker is not just a tool, but a " +
    "game-changer for anyone who wants to delve into the ever-evolving " +
    "landscape of content creation. Furthermore, it leverages cutting-edge " +
    "rules to facilitate seamless editing.",
  enClean: "PlainText Checker flags filler phrases in a draft and suggests " +
    "plain replacements. It covers English and Ukrainian, runs from the " +
    "command line, and outputs JSON for pipelines."
};
const textEl = document.getElementById("text");
const langEl = document.getElementById("lang");
const summaryEl = document.getElementById("summary");
const flagsEl = document.getElementById("flags");
const okEl = document.getElementById("ok");

function falseFlagReport(f){
  return "PlainText Checker __VERSION__ false flag\\n" +
    "lang/category: " + f.lang + "/" + f.category + "\\n" +
    "found: " + f.found + "\\n" +
    "context: ..." + f.context + "...\\n" +
    "why this flag is wrong: ";
}
function run(){
  const flags = PlainTextChecker.check(textEl.value, langEl.value || null);
  flagsEl.textContent = "";
  okEl.textContent = "";
  if (!textEl.value.trim()){
    summaryEl.textContent = "";
    return;
  }
  summaryEl.textContent = flags.length
    ? "Прапорців / Flags: " + flags.length
    : "";
  if (!flags.length){
    const div = document.createElement("div");
    div.className = "ok";
    div.textContent = "OK: прапорців немає / no flags";
    okEl.appendChild(div);
    return;
  }
  for (const f of flags){
    const li = document.createElement("li");
    const tag = document.createElement("div");
    tag.className = "tag";
    tag.textContent = f.lang + " / " + f.category;
    const head = document.createElement("div");
    const found = document.createElement("span");
    found.className = "found";
    found.textContent = "«" + f.found + "»";
    head.append(found, document.createTextNode(
      " — " + f.why + ". Fix: " + f.suggestion));
    const ctx = document.createElement("div");
    ctx.className = "ctx";
    ctx.textContent = "..." + f.context + "...";
    const report = document.createElement("button");
    report.type = "button";
    report.textContent = "Хибний прапорець / False flag";
    report.addEventListener("click", async () => {
      const text = falseFlagReport(f);
      try {
        await navigator.clipboard.writeText(text);
        report.textContent = "Звіт скопійовано / Report copied";
      } catch (e) {
        window.prompt("Скопіюйте звіт / Copy the report:", text);
      }
    });
    li.append(tag, head, ctx, report);
    flagsEl.appendChild(li);
  }
}
document.getElementById("run").addEventListener("click", run);
document.getElementById("clear").addEventListener("click", () => {
  textEl.value = ""; run(); textEl.focus();
});
for (const btn of document.querySelectorAll("[data-example]")){
  btn.addEventListener("click", () => {
    textEl.value = EXAMPLES[btn.dataset.example];
    run();
  });
}
textEl.addEventListener("keydown", e => {
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") run();
});
</script>
</body>
</html>
"""
html = html.replace("__ENGINE__", engine).replace("__VERSION__", t.__version__)
out = ROOT / "plaintext-checker.html"
out.write_text(html, encoding="utf-8")
print(out, len(html.encode("utf-8")), "bytes; rules", len(rules),
      "words", len(t.ENGLISH_TEMPLATE_WORDS), "phrases", len(t.ENGLISH_TEMPLATE_PHRASES))
