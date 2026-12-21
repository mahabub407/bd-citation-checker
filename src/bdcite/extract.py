"""Find the laws, sections and case reports a draft cites, in English or Bangla.

Everything runs on a copy of the text with Bangla digits turned into ASCII ones. The two have the
same length, so every position found here is also a position in the original text.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .text import norm_section, to_ascii_digits

# ---------------------------------------------------------------------------------------------- acts
_W = r"[A-Z][A-Za-z'’\-]*"
_C = r"(?:of|and|for|on|in|to|the|&|o)"
_P = rf"\((?:{_W}|{_C})(?:\s+(?:{_W}|{_C}))*\)"
_KIND = r"(?:Act|Code|Ordinance|Order|Regulations?|Ain)"
_YEAR = r"(?:\s*,?\s*(?P<year>1[6-9]\d\d|20\d\d)(?!\d))?"
_ACTNO = (
    r"(?:\s*\(\s*(?:(?:Act|Ordinance|Ord\.|Order|P\.?\s?O\.?|Regulation)\s+)?(?:No\.?\s*)?"
    r"(?P<no>[IVXLCDM]+|\d+)\s+of\s+(?P<noyear>\d{4})\s*\))?"
)
_EN_ACT = re.compile(
    rf"(?<![A-Za-z0-9'’\-])(?P<name>(?:{_W}|{_P})(?:\s+(?:{_W}|{_C}|{_P}))*?\s+{_KIND}\b"
    rf"|(?:[Tt]he\s+)?Code\s+of\s+(?:Criminal|Civil)\s+Procedure"
    rf"|(?:[Tt]he\s+)?Constitution(?:\s+of\s+(?:the\s+)?(?:People[’']s\s+Republic\s+of\s+)?Bangladesh)?)"
    rf"{_YEAR}{_ACTNO}"
)
# Words that make "X Act" a reference to some act already named, not a name ("this Act", "the said Code").
_NOT_A_NAME = {"this", "that", "the", "said", "such", "same", "principal", "parent", "an", "any", "each",
               "every", "present", "above", "new", "old", "relevant", "same", "which", "whose"}

# Short names used straight after a section number: "section 54 CrPC", "s. 138 NI Act", "302/34 PC".
_ABBR = re.compile(
    r"(?P<name>Cr\.?\s?P\.?\s?C\.?|CrPC|C\.?P\.?C\.?(?![A-Za-z])|P\.?\s?C\.?(?![A-Za-z])|DSA|CSA|ICT\s+Act|N\.?\s?I\.?\s+Act"
    r"|S\.?\s?R\.?\s+Act|T\.?\s?P\.?\s+Act|MFLO|SPA|MLPA|ATA)"
    rf"{_YEAR}"
)

_BN_CH = "\u0980-\u09FF\u200c\u200d"
_BN_KIND = r"(?:আইন|অধ্যাদেশ|কার্যবিধি|দণ্ডবিধি|দন্ডবিধি|সংবিধান|আদেশ)"
_BN_ACT = re.compile(
    rf"(?P<name>(?:[{_BN_CH}][{_BN_CH}\-]*\s+){{0,7}}?[{_BN_CH}\-]*?{_BN_KIND}(?:টির|টি|ের|এর|র|ে)?)(?![{_BN_CH}])"
    r"(?:\s*,\s*(?P<year>(?:1[6-9]|20)\d\d)(?!\d))?"
    r"(?:\s*\((?P<paren>[^)]{0,60})\))?"
    rf"(?:\s*-?\s*(?:এর|এ)(?![{_BN_CH}]))?"
)
_BN_BREAK = {"ধারা", "ধারায়", "ধারার", "অনুচ্ছেদ", "অনুচ্ছেদের", "বা", "অথবা", "এর", "অধীন", "অধীনে",
             "মোতাবেক", "অনুযায়ী", "অর্থ", "পরিবর্তে", "সঙ্গে", "সহিত", "দ্বারা", "এতদ্\u200cদ্বারা", "এতদ্দ্বারা",
             "শব্দগুলির", "শব্দগুলি", "শব্দের", "হইবার", "হইলে", "হইয়াছে", "থাকিলে", "হয়", "হয়।", "করা", "করে", "যা", "যে", "তবে", "কিন্তু", "এই", "উক্ত"}
_BN_NOT_A_NAME = {"এই", "উক্ত", "সংশ্লিষ্ট", "উল্লিখিত", "প্রচলিত", "যে", "কোন", "কোনো", "অন্য", "এ"}

# ------------------------------------------------------------------------------------------ sections
_NUM = r"\d{1,4}[A-Z]{0,3}(?:\s*\(\s*[0-9a-zA-Z]{1,4}\s*\))*"
_NUMS = rf"{_NUM}(?:\s*(?:,|/|&|and|or|to|-|–)\s*{_NUM})*"
_EN_SEC = re.compile(
    r"(?<![A-Za-z])(?P<word>[Ss]ections?|SECTIONS?|[Ss]ecs?\.|[Ss]s?\.(?=\s*\d)|[Uu]/[Ss]\.?|[Aa]rticles?|ARTICLES?|[Aa]rts?\.)"
    rf"\s*(?P<nums>{_NUMS})"
)
_BN_NUM = r"\d{1,4}[ক-জ]?(?:\s*\(\s*[0-9ক-হa-z]{1,4}\s*\))*"
_BN_NUMS = rf"{_BN_NUM}(?:\s*(?:/|,|ও|এবং|থেকে|হইতে|হতে|-)\s*{_BN_NUM})*"
_BN_SEC = re.compile(
    rf"(?P<nums>{_BN_NUMS})\s*(?:নং|নম্বর)?\s*(?P<word>ধারা|অনুচ্ছেদ)[{_BN_CH}]*"
    rf"|(?P<word2>ধারা|অনুচ্ছেদ)[{_BN_CH}]*\s*(?P<nums2>{_BN_NUMS})"
)

# ------------------------------------------------------------------------------------------- cases
_REPORTERS = "DLR|BLD|BLC|BLT|MLR|ADC|ALR|LM|LNJ|CLR|BCR|BTD|LG|SCOB"
_YR = r"[\(\[]\s*(?:19|20)\d\d\s*[\)\]]"
_DIV = r"(?:\(\s*(?P<{0}>[A-Za-z]{{2,6}})\s*\)|\[\s*(?P<{0}b>[A-Za-z]{{2,6}})\s*\]|(?P<{0}c>AD|HCD|HC)\b)"
_CASE = re.compile(
    rf"(?:(?P<y1>{_YR})\s*)?(?<![\w/.-])(?P<vol>\d{{1,3}}|[IVXL]{{1,7}})\s+(?P<rep>{_REPORTERS})\b"
    rf"\s*(?P<y2>{_YR})?\s*{_DIV.format('d1')}?\s*"
    rf"(?P<y3>{_YR}|(?:19|20)\d\d(?=\s+\d))?\s*{_DIV.format('d2')}?\s*"
    r"(?:(?:p|pp|pg|page)\.?\s*)?(?P<page>\d{1,4})?"
)
_CASE_UNKNOWN = re.compile(r"(?<![\w/.-])(?P<vol>\d{1,3})\s+(?P<rep>[A-Z][A-Za-z]{1,5})\s*\(\s*(?P<div>AD|HCD|HC)\s*\)\s*(?P<page>\d{1,4})")
_CASE_NAME = re.compile(
    r"(?P<name>(?:[A-Z]|[\u0980-\u09FF])[^.;:\n()।]{1,90}?\s+(?:v\.?|vs\.?|versus|-vs-|বনাম)\s+[^;:\n()]{2,90}?)[\s,]*(?:\(\s*\d{4}\s*\)\s*)?$"
)


@dataclass
class ActMention:
    name: str
    start: int
    end: int
    year: int | None = None
    number: str | None = None
    number_year: int | None = None
    lang: str = "en"
    abbreviation: bool = False


@dataclass
class StatuteCite:
    text: str
    start: int
    end: int
    unit: str  # "section" or "article"
    numbers: list[str]
    act: ActMention | None = None
    line: int = 0
    bangla: bool = False


@dataclass
class CaseCite:
    text: str
    start: int
    end: int
    volume: str
    reporter: str
    division: str | None = None
    year: int | None = None
    page: int | None = None
    case_name: str | None = None
    line: int = 0
    known_reporter: bool = True


@dataclass
class Extraction:
    acts: list[ActMention] = field(default_factory=list)
    statutes: list[StatuteCite] = field(default_factory=list)
    cases: list[CaseCite] = field(default_factory=list)
    bare_acts: list[ActMention] = field(default_factory=list)  # acts named with no section


def _line(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _int(s: str | None) -> int | None:
    if not s:
        return None
    d = re.sub(r"\D", "", s)
    return int(d) if d else None


def find_acts(t: str) -> list[ActMention]:
    out: list[ActMention] = []
    for m in _EN_ACT.finditer(t):
        name = m.group("name").strip()
        words = re.findall(r"[A-Za-z'’]+", name)
        if len(words) < 2 and not name.lower().startswith(("constitution", "the constitution")):
            continue
        special = re.search(r"Constitution|Code\s+of\s+(?:Criminal|Civil)\s+Procedure", name)
        if not special and words and all(w.lower() in _NOT_A_NAME for w in words[:-1]):
            continue
        out.append(ActMention(name=name, start=m.start(), end=m.end(), year=_int(m.group("year")) or _int(m.group("noyear")),
                              number=m.group("no"), number_year=_int(m.group("noyear")), lang="en"))
    for m in _BN_ACT.finditer(t):
        name = m.group("name").strip()
        start = m.start()
        # the match can start a few words too early ("অভিযুক্তকে দণ্ডবিধির", "ধারা এবং সংবিধানের"). Cut only at
        # words that can never be inside a law's name; "ও" and "এবং" can ("তথ্য ও যোগাযোগ প্রযুক্তি আইন"),
        # so those are left for the index to sort out by trying shorter and shorter endings of the name.
        words = name.split()
        cut = 0
        for i, w in enumerate(words[:-1]):
            if w in _BN_BREAK or w.endswith(("কে", "।")) or re.search(r"\d", w):
                cut = i + 1
        while cut < len(words) - 1 and words[cut] in ("ও", "এবং"):  # a name never starts with "and"
            cut += 1
        if cut:
            start = t.index(words[cut], start)
            words = words[cut:]
            name = " ".join(words)
        if words and words[0] in _BN_NOT_A_NAME and len(words) <= 2:
            continue
        if re.search(r"(?:^|\s)(?:অন্য|অন্যান্য|কোন|কোনো|প্রচলিত|সংশ্লিষ্ট|যে কোন|যেকোনো)\s+\S*$", " ".join(words[:-1]) + " x"):
            continue  # "অন্য কোন আইন", "প্রচলিত আইন": any other law, not a name
        if len(words) == 1 and words[0].startswith(("আইন", "আদেশ", "অধ্যাদেশ")):
            continue  # "আইনের" alone is "of the law", not a name
        number = None
        paren = m.group("paren") or ""
        pm = re.search(r"(\d{4})\s*(?:সনের|সালের)\s*(\d{1,3})\s*নং", paren)
        if pm:
            number = pm.group(2)
        out.append(ActMention(name=name, start=start, end=m.end(), year=_int(m.group("year")),
                              number=number, number_year=_int(pm.group(1)) if pm else None, lang="bn"))
    out.sort(key=lambda a: a.start)
    return out


def _split_numbers(nums: str) -> list[str]:
    parts = re.split(r"\s*(?:,|/|&|\band\b|\bor\b|\bto\b|-|–|ও|এবং|থেকে|হইতে|হতে)\s*", nums)
    out = []
    for p in parts:
        m = re.match(r"(\d{1,4}[A-Zক-জ]{0,3})", p.strip())
        if m:
            n = norm_section(m.group(1))
            if n not in out:
                out.append(n)
    return out


def _act_right_after(t: str, pos: int, acts_by_start: dict[int, ActMention], bangla: bool = False) -> ActMention | None:
    if bangla:
        # "ধারা ৫৪, ফৌজদারি কার্যবিধি": in Bangla the law comes after the number only when set off by a comma
        m = re.compile(r"\s*,\s*").match(t, pos)
        if not m:
            return None
        a = acts_by_start.get(m.end())
        return a if a is not None and a.lang == "bn" else None
    m = re.compile(r"\s*,?\s*(?:of|under|in|to)?\s*(?:the\s+)?").match(t, pos)
    p = m.end() if m else pos
    if p in acts_by_start:
        return acts_by_start[p]
    for q in range(pos, min(p + 1, len(t))):
        if q in acts_by_start:
            return acts_by_start[q]
    ab = _ABBR.match(t, p)
    if ab and (ab.end() == len(t) or not t[ab.end()].isalnum()):
        return ActMention(name=ab.group("name"), start=ab.start(), end=ab.end(), year=_int(ab.group("year")),
                          lang="en", abbreviation=True)
    return None


def _act_right_before(t: str, pos: int, acts: list[ActMention]) -> ActMention | None:
    for a in reversed(acts):
        if a.end <= pos:
            gap = t[a.end:pos]
            if re.fullmatch(r"\s*,?\s*(?:[Ss]ection|[Ss]\.|[Aa]rticle)?\s*", gap) or re.fullmatch(r"\s*(?:এর|-এর)?\s*", gap):
                return a
            return None
    return None


def extract(text: str) -> Extraction:
    t = to_ascii_digits(text)
    ex = Extraction()
    ex.acts = find_acts(t)
    acts_by_start = {a.start: a for a in ex.acts}

    refs: list[tuple[int, int, str, str]] = []  # start, end, unit word, numbers
    for m in _EN_SEC.finditer(t):
        refs.append((m.start(), m.end(), m.group("word"), m.group("nums")))
    for m in _BN_SEC.finditer(t):
        word = m.group("word") or m.group("word2")
        nums = m.group("nums") or m.group("nums2")
        refs.append((m.start(), m.end(), word, nums))
    refs.sort()

    cites: list[StatuteCite] = []
    for start, end, word, nums in refs:
        unit = "article" if word.lower().startswith(("art", "অনুচ্ছেদ")) else "section"
        numbers = _split_numbers(nums)
        if not numbers:
            continue
        cites.append(StatuteCite(text=text[start:end], start=start, end=end, unit=unit, numbers=numbers,
                                 line=_line(t, start), bangla=word in ("ধারা", "অনুচ্ছেদ")))
    # attach each reference to the act it belongs to: the act right after it ("section 302 of the Penal
    # Code"), or right before it ("দণ্ডবিধির ৩০২ ধারা", "Penal Code, s. 302"), or the act of the next
    # reference it is chained to ("section 302 read with section 34 of the Penal Code")
    for i in range(len(cites) - 1, -1, -1):
        c = cites[i]
        a = _act_right_after(t, c.end, acts_by_start, bangla=c.bangla)
        if a is None:
            a = _act_right_before(t, c.start, ex.acts)
        if a is None and i + 1 < len(cites):
            nxt = cites[i + 1]
            gap = t[c.end:nxt.start]
            if re.fullmatch(r"\s*(?:,|;)?\s*(?:read\s+with|r/w|with|and|or|ও|এবং|সহ|সহিত|সাথে)?\s*", gap):
                a = nxt.act
        if a is not None:
            c.act = a
            if a.abbreviation:
                c.end = max(c.end, a.end)
                c.text = text[c.start:c.end]
    ex.statutes = cites
    used = {id(c.act) for c in cites if c.act is not None}
    ex.bare_acts = [a for a in ex.acts if id(a) not in used]

    seen_spans: list[tuple[int, int]] = []
    for m in _CASE.finditer(t):
        div = next((m.group(g) for g in ("d1", "d1b", "d1c", "d2", "d2b", "d2c") if m.group(g)), None)
        year = _int(m.group("y1") or m.group("y2") or m.group("y3"))
        raw = text[m.start():m.end()].rstrip()
        end = m.start() + len(raw)
        cc = CaseCite(text=raw, start=m.start(), end=end, volume=m.group("vol"), reporter=m.group("rep"),
                      division=div, year=year, page=_int(m.group("page")), line=_line(t, m.start()))
        cc.case_name = _case_name(text, m.start())
        ex.cases.append(cc)
        seen_spans.append((m.start(), end))
    for m in _CASE_UNKNOWN.finditer(t):
        if m.group("rep") in _REPORTERS.split("|") or any(s <= m.start() < e for s, e in seen_spans):
            continue
        ex.cases.append(CaseCite(text=text[m.start():m.end()], start=m.start(), end=m.end(), volume=m.group("vol"),
                                 reporter=m.group("rep"), division=m.group("div"), page=_int(m.group("page")),
                                 line=_line(t, m.start()), known_reporter=False, case_name=_case_name(text, m.start())))
    ex.cases.sort(key=lambda c: c.start)
    return ex


def _case_name(text: str, pos: int) -> str | None:
    before = text[max(0, pos - 220):pos].split("\n")[-1]
    m = _CASE_NAME.search(before)
    if not m:
        return None
    name = m.group("name").strip()
    # keep the party names only: the run of capitalised words just before "v." ("Reliance is placed on
    # Bangladesh Legal Aid and Services Trust v. Bangladesh" -> "Bangladesh Legal Aid and Services Trust v. Bangladesh")
    parts = re.split(r"(\s+(?:v\.?|vs\.?|versus|-vs-|বনাম)\s+)", name, maxsplit=1)
    if len(parts) == 3:
        words = parts[0].split()
        keep: list[str] = []
        for w in reversed(words):
            if w[:1].isupper() or w.lower() in ("and", "of", "for", "the", "&", "ltd", "ltd.") \
                    or re.match(r"[\u0980-\u09FF]", w):
                keep.insert(0, w)
            else:
                break
        # "... of the Penal Code and Karim v. State": a law's name in front is not part of the party's name
        kinds = [i for i, w in enumerate(keep) if w.strip(",.") in ("Act", "Code", "Ordinance", "Order", "Constitution")]
        if kinds:
            keep = keep[kinds[-1] + 1:]
        while keep and keep[0].lower() in ("and", "of", "for", "the", "&"):
            keep.pop(0)
        name = " ".join(keep) + parts[1] + parts[2] if keep else name
    name = re.sub(r"^(?:In|See|See also|Also|Cf\.?|As held in|In the case of|The case of)\s+", "", name)
    return name.strip(" ,") or None
