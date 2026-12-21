"""Build the bundled offline index (src/bdcite/data/acts.json.gz) from a laws.sqlite snapshot.

The snapshot comes from the lawsofbangladesh/laws project (Apache-2.0), which mirrors
bdlaws.minlaw.gov.bd. Only facts are kept: the bdlaws act id, title, year, act number,
language, the list of section numbers, and the repeal note that bdlaws prints at the top
of a repealed act. The dataset's own "status" field is NOT used: it marks many acts in
force (the Penal Code, the Contract Act) as repealed.

usage: python tools/build_index.py path/to/laws.sqlite [out.json.gz]
"""
from __future__ import annotations

import gzip
import json
import re
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bdcite.text import normalize_space, norm_section, to_ascii_digits  # noqa: E402

_FOOT = re.compile(r"<sup>.*?</sup>", re.S)
_EN_NUM = re.compile(r"^\[?\s*(\d{1,4}[A-Z]{0,3})\s*\\?\.(?:\s*-\s*(\d{1,4}[A-Z]{0,3})\s*\\?\.)?")
_BN_NUM = re.compile(r"^\[?\s*([০-৯]{1,4}[ক-জ]?)\s*[।৷]")
_OMITTED = re.compile(r"^\s*\[?\s*(?:omitted|repealed|বিলুপ্ত|রহিত)", re.I)

_BANNER_BN = re.compile(
    r"এই\s*(?:আইন|আইনটি|অধ্যাদেশ|অধ্যাদেশটি|অর্ডিন্যান্স|আদেশ|আদেশটি|রেগুলেশন|Act|Ordinance|Order)\S*\s+"
    r"(.{3,220}?)\s*দ্বারা\s*রহিত\s*(?:করা\s*)?হই\S*ছে"
)
_BANNER_EN = re.compile(
    r"(?:This|The said)\s+(?:Act|Ordinance|Order|Regulation)\s+(?:has\s+been|was|is)\s+repealed\s+by\s+(.{3,220}?)[.;]", re.I
)
_PREAMBLE = re.compile(r"যেহেতু|WHEREAS|Preamble|প্রস্তাবনা|\b1\\?\.|১[।৷]")


def title_year(t: str) -> int | None:
    years = re.findall(r",\s*((?:1[6-9]|20)\d\d)\b", to_ascii_digits(t))  # "Title, 1950 (East Bengal Act)"
    return int(years[-1]) if years else None


def clean_title(t: str) -> str:
    t = normalize_space(t).replace("\u200c", "")
    t = re.sub(r"^\d{1,3}\s+(?=\D)", "", t)  # leading footnote digit
    return t.strip()


def kind_of(title: str, act_no_text: str) -> str:
    # the title decides; the act-number line ("Ordinance NO. XXXVI OF 1984", "P.O. No. 9 of 1972") only
    # helps when the title is silent. The text after it (repeal note, preamble) is not used.
    s = f"{title} {act_no_text[:30]}".lower()
    if "ordinance" in s or "অধ্যাদেশ" in s or "অর্ডিন্যান্স" in s:
        return "ordinance"
    if "p.o." in s or "president's order" in s or "রাষ্ট্রপতির আদেশ" in s or re.search(r"\border\b", s):
        return "order"
    if "regulation" in s or "রেগুলেশন" in s:
        return "regulation"
    return "act"


def section_numbers(bodies: list[str]) -> tuple[list[str], list[str]]:
    seen: list[str] = []
    omitted: list[str] = []
    for body in bodies:
        b = _FOOT.sub("", body or "").strip()
        m = _EN_NUM.match(b)
        nums: list[str] = []
        if m:
            nums = [m.group(1)] + ([m.group(2)] if m.group(2) else [])
        else:
            m = _BN_NUM.match(b)
            if m:
                nums = [m.group(1)]
        for n in nums:
            n = norm_section(n)
            if n not in seen:
                seen.append(n)
            rest = b[m.end():] if m else ""
            if _OMITTED.match(rest) and n not in omitted:
                omitted.append(n)
    return seen, omitted


def complete(secs: list[str]) -> bool:
    """Trust a section list only if it starts at 1 and has most numbers up to its highest one."""
    nums = {int(m.group(1)) for s in secs if (m := re.match(r"(\d+)", s))}
    return bool(nums) and 1 in nums and len(nums) >= 0.6 * max(nums)


def build(db: Path) -> dict:
    c = sqlite3.connect(db)
    synced = dict(c.execute("select key, value from meta")).get("last_synced_at")
    acts = []
    for aid, slug, title, year, act_number, lang, raw in c.execute(
        "select id, slug, title, year, act_number, language, raw_text from acts order by id"
    ):
        m = re.match(r"act-(\d+)$", slug or "")
        if not m:
            continue
        bdlaws_id = int(m.group(1))
        raw = raw or ""
        mno = re.search(r"Act No:\s*", raw)
        head = raw[mno.end():][:700] if mno else raw[:700]
        act_no_text = re.split(r"\s(?:এই|This|The said|WHEREAS|যেহেতু)\s", head, maxsplit=1)[0][:60]
        rep = None
        mb = _BANNER_BN.search(head) or _BANNER_EN.search(head)
        if mb:
            pre = _PREAMBLE.search(head)
            if not (pre and pre.start() < mb.start()):
                rep = normalize_space(mb.group(1)).strip(" ,:")
        bodies = [r[0] for r in c.execute("select body from sections where act_id = ? order by ordinal", (aid,))]
        secs, omitted = section_numbers(bodies)
        if not complete(secs):
            secs, omitted = [], []  # a partial list would make real sections look made up
        t = clean_title(title)
        entry = {
            "id": bdlaws_id,
            "t": t,
            "y": title_year(t) or year,  # the dataset's year can be the act-number year (SAT Act: 1950, No. XXVIII of 1951)
            "no": to_ascii_digits(act_number or "").strip() or None,
            "k": kind_of(t, act_no_text),
            "l": lang,
            "s": secs,
        }
        if omitted:
            entry["om"] = omitted
        if rep:
            entry["rep"] = rep
        acts.append(entry)
    return {
        "source": "bdlaws.minlaw.gov.bd via the lawsofbangladesh/laws snapshot (Apache-2.0)",
        "snapshot": time.strftime("%Y-%m-%d", time.gmtime(int(synced))) if synced else None,
        "acts": acts,
    }


def main() -> None:
    db = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parents[1] / "src/bdcite/data/acts.json.gz"
    data = build(db)
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with gzip.GzipFile(out, "wb", mtime=0) as fh:  # mtime=0 keeps the file byte-identical between builds
        fh.write(raw)
    n_rep = sum(1 for a in data["acts"] if "rep" in a)
    n_sec = sum(1 for a in data["acts"] if a["s"])
    print(f"{len(data['acts'])} acts, {n_sec} with sections, {n_rep} repealed, snapshot {data['snapshot']} -> {out}")


if __name__ == "__main__":
    main()
