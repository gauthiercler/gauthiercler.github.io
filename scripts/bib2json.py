#!/usr/bin/env python3
"""Convert the BibTeX files in bibliography/ into JSON files Hugo can read.

    bibliography/publications.bib -> data/publications.json   (publications page)
    bibliography/<name>.bib       -> data/bibliography/<name>.json (per-post references)

No third-party dependencies. Run it after editing any .bib file:

    python3 scripts/bib2json.py

Extra (non-standard) fields understood on entries: html, pdf, slides, code,
poster, video, selected. They are shown as buttons on the publications page
and stripped from the BibTeX snippet that visitors can copy.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIB_DIR = ROOT / "bibliography"
DATA_DIR = ROOT / "data"

LINK_FIELDS = ["html", "pdf", "slides", "code", "poster", "video"]
HIDDEN_FIELDS = set(LINK_FIELDS) | {
    "abstract", "abstractnote", "keywords", "hal_id", "hal_version",
    "selected", "preview", "bibtex_show", "language",
}
MONTHS = {m: i + 1 for i, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split())}

ACCENTS = {"'": "\u0301", "`": "\u0300", "^": "\u0302", '"': "\u0308",
           "~": "\u0303", "=": "\u0304", ".": "\u0307", "c": "\u0327",
           "u": "\u0306", "v": "\u030c", "H": "\u030b", "k": "\u0328"}
SPECIAL = {r"\ss": "ß", r"\o": "ø", r"\O": "Ø", r"\ae": "æ", r"\AE": "Æ",
           r"\aa": "å", r"\AA": "Å", r"\l": "ł", r"\L": "Ł", r"\i": "ı"}


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------
def read_braced(s, i):
    """s[i] == '{' ; return (content, index after the closing brace)."""
    depth, start = 0, i
    while i < len(s):
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                return s[start + 1:i], i + 1
        i += 1
    raise ValueError("unbalanced braces")


def read_quoted(s, i):
    """s[i] == '"' ; braces may contain quotes."""
    depth, j = 0, i + 1
    while j < len(s):
        c = s[j]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif c == '"' and depth == 0:
            return s[i + 1:j], j + 1
        j += 1
    raise ValueError("unterminated string")


def parse_fields(body):
    fields, i, n = {}, 0, len(body)
    while i < n:
        m = re.compile(r"\s*,?\s*([A-Za-z_][\w\-:]*)\s*=\s*").match(body, i)
        if not m:
            break
        name, i = m.group(1).lower(), m.end()
        parts = []
        while i < n:
            if body[i] == "{":
                val, i = read_braced(body, i)
            elif body[i] == '"':
                val, i = read_quoted(body, i)
            else:
                m2 = re.compile(r"[^,#\s}]+").match(body, i)
                val, i = (m2.group(0), m2.end()) if m2 else ("", i + 1)
                if val.lower()[:3] in MONTHS and not val.isdigit():
                    val = val.capitalize()
            parts.append(val)
            m3 = re.compile(r"\s*#\s*").match(body, i)
            if m3:
                i = m3.end()
                continue
            break
        fields[name] = "".join(parts)
        m4 = re.compile(r"\s*,?").match(body, i)
        i = m4.end()
    return fields


def parse_bib(text):
    entries, i = [], 0
    while True:
        at = text.find("@", i)
        if at < 0:
            break
        m = re.compile(r"@\s*(\w+)\s*\{").match(text, at)
        if not m:
            i = at + 1
            continue
        etype = m.group(1).lower()
        try:
            content, i = read_braced(text, m.end() - 1)
        except ValueError:
            break
        if etype in ("comment", "string", "preamble"):
            continue
        key, _, body = content.partition(",")
        entries.append({"type": etype, "key": key.strip(), "fields": parse_fields(body)})
    return entries


# --------------------------------------------------------------------------
# LaTeX -> text
# --------------------------------------------------------------------------
def delatex(s):
    if not s:
        return ""
    def accent(m):
        cmd, letter = m.group(1), m.group(2) or m.group(3)
        if letter in ("i", "\\i"):
            letter = "i"
        return unicodedata.normalize("NFC", letter + ACCENTS[cmd])
    s = re.sub(r"\\([`'^\"~=.])\s*(?:\{\s*(\\?\w)\s*\}|(\\?\w))", accent, s)
    s = re.sub(r"\\([cuvHk])\s*(?:\{\s*(\\?\w)\s*\}|\s(\w))", accent, s)
    for k, v in SPECIAL.items():
        s = re.sub(re.escape(k) + r"(?![A-Za-z])\s*", v, s)
    s = s.replace(r"\&", "&").replace(r"\%", "%").replace(r"\_", "_")
    s = s.replace("---", "\u2014").replace("--", "\u2013").replace("~", "\u00a0")
    s = s.replace("``", "\u201c").replace("''", "\u201d")
    s = re.sub(r"\\(?:emph|textit|textbf|text|mathrm)\{([^{}]*)\}", r"\1", s)
    s = s.replace("{", "").replace("}", "")
    return re.sub(r"\s+", " ", s).strip()


def split_authors(s):
    out = []
    for name in re.split(r"\s+and\s+", s.strip(), flags=re.I):
        name = delatex(name)
        if not name:
            continue
        if "," in name:
            last, first = [p.strip() for p in name.split(",", 1)]
        else:
            parts = name.split()
            last, first = parts[-1], " ".join(parts[:-1])
        out.append({"first": first, "last": last})
    return out


def venue_of(etype, f):
    if etype == "phdthesis":
        return "PhD thesis, " + delatex(f.get("school", ""))
    if etype == "mastersthesis":
        return "Master's thesis, " + delatex(f.get("school", ""))
    for k in ("booktitle", "journal", "howpublished", "publisher", "school"):
        if f.get(k):
            return delatex(f[k])
    return ""


def to_bibtex(e):
    lines = [f"@{e['type']}{{{e['key']},"]
    items = [(k, v) for k, v in e["fields"].items() if k not in HIDDEN_FIELDS]
    width = max((len(k) for k, _ in items), default=0)
    for k, v in items:
        v = re.sub(r"\s+", " ", v).strip()
        lines.append(f"  {k.ljust(width)} = {{{v}}},")
    if len(lines) > 1:
        lines[-1] = lines[-1].rstrip(",")
    lines.append("}")
    return "\n".join(lines)


def convert(e):
    f = e["fields"]
    url = f.get("url") or f.get("html") or (
        "https://doi.org/" + f["doi"] if f.get("doi") else "")
    if not url and f.get("eprint") and f.get("archiveprefix", "").lower() == "arxiv":
        url = "https://arxiv.org/abs/" + f["eprint"]
    venue = venue_of(e["type"], f)
    if f.get("archiveprefix", "").lower() == "arxiv" and f.get("eprint") and not venue:
        venue = "arXiv:" + f["eprint"]
    month = f.get("month", "")
    month_num = MONTHS.get(month.lower()[:3], int(month) if month.isdigit() else 0)
    return {
        "key": e["key"],
        "type": e["type"],
        "title": delatex(f.get("title", "")),
        "authors": split_authors(f.get("author", "")),
        "year": delatex(f.get("year", "")),
        "month": month_num,
        "venue": venue,
        "pages": delatex(f.get("pages", "")),
        "url": url,
        "doi": f.get("doi", ""),
        "abstract": delatex(f.get("abstract") or f.get("abstractnote", "")),
        "links": {k: f[k] for k in LINK_FIELDS if f.get(k)},
        "selected": f.get("selected", "").lower() in ("true", "yes"),
        "bibtex": to_bibtex(e),
    }


def main():
    (DATA_DIR / "bibliography").mkdir(parents=True, exist_ok=True)
    for bib in sorted(BIB_DIR.glob("*.bib")):
        entries = [convert(e) for e in parse_bib(bib.read_text(encoding="utf-8"))]
        if bib.stem == "publications":
            entries.sort(key=lambda x: (x["year"], x["month"]), reverse=True)
            out = DATA_DIR / "publications.json"
            payload = entries
        else:
            out = DATA_DIR / "bibliography" / f"{bib.stem}.json"
            payload = {x["key"]: x for x in entries}
        out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{bib.relative_to(ROOT)} -> {out.relative_to(ROOT)} ({len(entries)} entries)")


if __name__ == "__main__":
    sys.exit(main())
