"""Small text helpers shared by the checker: digits, Roman numerals, title keys, .docx reading."""
from __future__ import annotations

import re
import unicodedata
import zipfile
from pathlib import Path

BN_DIGITS = "০১২৩৪৫৬৭৮৯"
_TO_ASCII = str.maketrans(BN_DIGITS, "0123456789")
_TO_BN = str.maketrans("0123456789", BN_DIGITS)

# Bangla letters used as section suffixes ("৩০২ক") and their usual English equivalents ("302A").
BN_SUFFIX = {"ক": "A", "খ": "B", "গ": "C", "ঘ": "D", "ঙ": "E", "চ": "F", "ছ": "G", "জ": "H"}

_ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
_ROMAN_RE = re.compile(r"^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$")


def to_ascii_digits(s: str) -> str:
    """Turn Bangla digits into ASCII digits ("৩০২" -> "302")."""
    return s.translate(_TO_ASCII)


def to_bn_digits(s: str) -> str:
    return s.translate(_TO_BN)


def normalize_space(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\u200c", "").replace("\u200d", "")).strip()


def roman_to_int(s: str) -> int | None:
    """Convert a Roman numeral ("XLV") or a plain number ("45", "৪৫") to an int; None if it is neither."""
    s = to_ascii_digits(s.strip().upper())
    if s.isdigit():
        return int(s)
    if not s or not _ROMAN_RE.match(s):
        return None
    total = 0
    for a, b in zip(s, s[1:] + " "):
        v = _ROMAN[a]
        total += -v if _ROMAN.get(b, 0) > v else v
    return total


def norm_section(s: str) -> str:
    """Normalise a section or article number: "৩০২ক" -> "302A", " 54 " -> "54", "302a" -> "302A"."""
    s = to_ascii_digits(normalize_space(s))
    s = "".join(BN_SUFFIX.get(ch, ch) for ch in s)
    s = re.sub(r"\(.*$", "", s)  # "54(1)(a)" -> "54": the sub-section is not checked
    s = re.sub(r"[\s.]", "", s)
    return s.upper()


_STOP = {"the", "of", "and", "a", "an", "in", "for", "on", "to", "&"}

# Spelling variants that differ between drafts and the official titles: long/short vowels,
# ণ্ড/ন্ড, and the two ways of writing য় in Unicode. Folding them keeps "দন্ডবিধি" and
# "দণ্ডবিধি", or "ফৌজদারী" and "ফৌজদারি", on the same key.
_BN_FOLD = str.maketrans({"ী": "ি", "ূ": "ু", "ণ": "ন"})
# Case endings Bangla adds to the last word of a name ("আইনের", "দণ্ডবিধির", "অধ্যাদেশের").
_BN_CASE = re.compile(r"(?<=[\u0980-\u09FF])(?:টির|টি|গুলোর|ের|এর|র|ে)$")
_BN_KIND = ("আইন", "অধ্যাদেশ", "বিধি", "সংবিধান", "আদেশ", "বিধিমালা", "রেগুলেশন")


def bn_strip_case(word: str) -> str:
    """"আইনের" -> "আইন", "দণ্ডবিধির" -> "দণ্ডবিধি"; leaves words that are not names of laws alone."""
    stem = _BN_CASE.sub("", word)
    if stem != word and any(stem.endswith(k) for k in _BN_KIND):
        return stem
    return word


def _strip_punct(t: str) -> str:
    return "".join(" " if unicodedata.category(ch)[0] in "PS" and ch != "'" else ch for ch in t)


def title_key(title: str) -> str:
    """A matching key for an act title: lower case, no year, no punctuation, no filler words.

    "The Penal Code, 1860" and "penal code" both give "penal code";
    "দন্ডবিধির" and "দণ্ডবিধি" both give the same Bangla key.
    """
    t = unicodedata.normalize("NFC", normalize_space(title))
    t = to_ascii_digits(t)
    t = re.sub(r"^\d{1,3}\s+(?=\D)", "", t)  # footnote digit some titles carry ("1 The Penal Code")
    t = re.sub(r"\((?:act|ordinance|order|p\.?\s*o\.?|regulation)?\s*(?:no\.?)?\s*[ivxlcdm\d]+\s+of\s+\d{4}\)", " ", t, flags=re.I)
    t = re.sub(r"\(\s*\d{4}\s*(?:সনের|সালের)[^)]*\)", " ", t)
    t = re.sub(r"\((?:east bengal|east pakistan|bengal|president's|acting president's|a\.?p\.?o\.?|p\.?o\.?)[^)]*\)", " ", t, flags=re.I)
    t = re.sub(r"\b(1[6-9]\d\d|20\d\d)\b", " ", t)
    t = t.lower().replace("’", "'").replace("‘", "'")
    t = _strip_punct(t)
    t = t.replace("'s", "s").replace("'", "")
    t = t.translate(_BN_FOLD)
    # singular and plural forms match ("Trust"/"Trusts", "Guardian"/"Guardians", "Book"/"Books")
    words = [w[:-1] if len(w) > 3 and w.isascii() and w.endswith("s") and not w.endswith("ss") else w
             for w in t.split() if w not in _STOP]
    if words:
        words[-1] = bn_strip_case(words[-1])
    return " ".join(words)


def year_of(title: str) -> int | None:
    m = re.search(r"\b(1[6-9]\d\d|20\d\d)\b", to_ascii_digits(title))
    return int(m.group(1)) if m else None


def read_document(path: str | Path) -> str:
    """Read a draft from .txt/.md (UTF-8) or .docx (paragraph text only, no extra packages)."""
    p = Path(path)
    if p.suffix.lower() == ".docx":
        with zipfile.ZipFile(p) as z:
            xml = z.read("word/document.xml").decode("utf-8", "ignore")
        xml = re.sub(r"</w:p>", "\n", xml)
        xml = re.sub(r"<w:tab/>", "\t", xml)
        text = re.sub(r"<[^>]+>", "", xml)
        for a, b in (("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&apos;", "'")):
            text = text.replace(a, b)
        return text
    return p.read_text(encoding="utf-8", errors="replace")
