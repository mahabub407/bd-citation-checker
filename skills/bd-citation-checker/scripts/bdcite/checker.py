"""Check every citation in a draft and collect the findings."""
from __future__ import annotations

import datetime as _dt
import re
from dataclasses import asdict, dataclass, field

from .cases import check_case, free_link
from .extract import ActMention, extract
from .index import Act, ActIndex, Match
from .text import title_key

ERROR, WARNING, MANUAL, OK, UNCHECKED = "error", "warning", "manual", "ok", "unchecked"
_ORDER = {ERROR: 0, WARNING: 1, MANUAL: 2, UNCHECKED: 3, OK: 4}
_LEAD = {"in", "under", "see", "also", "per", "as", "by", "read", "with", "and", "or", "of", "the", "section",
         "sections", "article", "articles", "act", "s", "u", "vide", "cf", "where", "whereas", "since", "that"}

_AMENDING = re.compile(r"amend|repeal|adapt|validat|revision|সংশোধন|রহিত|অভিযোজন", re.I)

CASE_LOOKUP = ("Look up the judgment by hand (CLC, BDLex or the printed report) and check it says what the "
               "draft claims.")


@dataclass
class Finding:
    level: str
    kind: str  # "statute", "act" or "case"
    citation: str
    line: int
    message: str
    law: str | None = None
    url: str | None = None
    suggestions: list[str] = field(default_factory=list)


@dataclass
class Report:
    findings: list[Finding]
    index_source: str
    index_snapshot: str | None
    online: bool
    notes: list[str] = field(default_factory=list)

    def count(self, level: str) -> int:
        return sum(1 for f in self.findings if f.level == level)

    @property
    def ok(self) -> bool:
        return self.count(ERROR) == 0

    def to_dict(self) -> dict:
        return {
            "summary": {lv: self.count(lv) for lv in (ERROR, WARNING, MANUAL, UNCHECKED, OK)},
            "index": {"source": self.index_source, "snapshot": self.index_snapshot, "online": self.online},
            "notes": self.notes,
            "findings": [asdict(f) for f in self.findings],
        }


class Checker:
    def __init__(self, index: ActIndex | None = None, online=None, this_year: int | None = None):
        self.index = index or ActIndex.load()
        self.online = online  # an online.BdLaws, or None for offline checks
        self.this_year = this_year or _dt.date.today().year
        self._live: dict[int, object] = {}
        self.notes: list[str] = []

    # ------------------------------------------------------------------ live data
    def _refresh(self, act: Act) -> Act:
        """Overlay what bdlaws says today (repeal notice, sections) on the indexed act."""
        if self.online is None:
            return act
        if act.id not in self._live:
            try:
                self._live[act.id] = self.online.act(act.id)
            except ConnectionError as e:
                self._live[act.id] = None
                msg = f"Couldn't reach bdlaws.minlaw.gov.bd ({e}); used the bundled index instead."
                if msg not in self.notes:
                    self.notes.append(msg)
        live = self._live[act.id]
        if live is None:
            return act
        merged = Act(**{**act.__dict__})
        merged.repealed = live.repealed or (act.repealed and not live.title)
        if live.repealed:
            merged.repealed_by = live.repeal_note or act.repealed_by
        if live.sections:
            merged.sections = list(live.sections)
            merged.omitted = list(live.omitted)
        return merged

    # ------------------------------------------------------------------ helpers
    def _law(self, act: Act) -> str:
        return self.index.display(act)

    def _name_problems(self, mention: ActMention, m: Match, cited: str, line: int, kind: str) -> list[Finding]:
        out: list[Finding] = []
        act = m.act
        assert act is not None
        law = self._law(act)
        if m.how == "suffix" and mention.lang == "en":
            words = [w for w in re.findall(r"[A-Za-z'’\-]+", mention.name) if w.lower() not in ("the", "of", "and", "for", "on", "to")]
            n_drop = len(m.dropped.split())
            before = words[n_drop - 1] if 0 < n_drop <= len(words) else ""
            if before[:1].isupper() and before.lower() not in _LEAD:
                out.append(Finding(WARNING, kind, cited, line,
                                   f"“{mention.name}” is not the name of a Bangladesh law. The nearest real name is "
                                   f"“{law}”; check which law the draft means.", law, act.url))
        if m.year_mismatch and mention.year:
            years = sorted({y for y in m.other_years + [act.year] if y})
            if len(years) > 1:
                msg = (f"Wrong year: no law of this name is from {mention.year}; the index has it from "
                       f"{', '.join(str(y) for y in years)}. I checked {law}.")
            else:
                msg = (f"Wrong year: the index has no {mention.name}, {mention.year}. The law of that name is "
                       f"from {act.year}: {law}.")
            # amending laws share names across years; a name known only as an alias (an English name for a
            # Bangla-titled law) may also have belonged to an older law that the index doesn't list
            level = WARNING if (_AMENDING.search(mention.name) or m.how == "alias") else ERROR
            if m.how == "alias" and len(years) == 1:
                msg = (f"The index has no {mention.name}, {mention.year}; the law of that name it knows is from "
                       f"{act.year}: {law}. If the draft means an older law, check that it is still in force.")
            out.append(Finding(level, kind, cited, line, msg, law, act.url))
        if m.number_mismatch and mention.number:
            out.append(Finding(WARNING, kind, cited, line,
                               f"Act number doesn't match: {law} is No. {act.number} of {act.year}, "
                               f"not {mention.number}.", law, act.url))
        if mention.year is None and m.other_years:
            years = ", ".join(str(y) for y in sorted(set(m.other_years + [act.year or 0])) if y)
            out.append(Finding(WARNING, kind, cited, line,
                               f"More than one law has this name ({years}); I checked {law}. Add the year so the "
                               f"citation is clear.", law, act.url))
        if act.repealed:
            by = f" by {_tidy(act.repealed_by)}" if act.repealed_by else ""
            out.append(Finding(WARNING, kind, cited, line,
                               f"{law} has been repealed{by}. Cite it only if the matter falls under the old law.",
                               law, act.url))
        return out

    def _not_found(self, mention: ActMention, cited: str, line: int, kind: str, m: Match) -> Finding:
        when = f" (index from {self.index.snapshot})" if self.index.snapshot else ""
        name = f"{mention.name}{(', ' + str(mention.year)) if mention.year else ''}"
        level = ERROR
        if _AMENDING.search(mention.name):
            level = WARNING
            msg = (f"“{name}” is not in the Laws of Bangladesh index{when}. Amending, repealing and adapting laws are "
                   f"often not listed there on their own, so check this one by hand.")
        elif mention.lang == "bn" and mention.year and mention.year < 1987 and not m.suggestions:
            level = WARNING
            msg = (f"No law called “{name}” is in the Laws of Bangladesh index{when}. Laws made before 1987 have "
                   f"English titles and the index doesn't know this Bangla name for one; find the law on "
                   f"bdlaws.minlaw.gov.bd before relying on it.")
        elif mention.lang == "en" and (mention.year is None or mention.year >= 1987) and not m.suggestions:
            # since 1987 laws are published in Bangla; the index only knows English names it has been taught
            level = WARNING
            msg = (f"No law called “{name}” is in the Laws of Bangladesh index{when}. Laws made since 1987 are "
                   f"published in Bangla, so it may be a real law under a Bangla title, or it may be made up. "
                   f"Find it on bdlaws.minlaw.gov.bd before relying on it.")
        else:
            msg = (f"No Bangladesh law called “{name}” is in the Laws of Bangladesh index{when}. It may be made up, "
                   f"misnamed, newer than the index, or an old law the site no longer lists.")
        if m.suggestions:
            msg += " Did you mean: " + "; ".join(m.suggestions) + "?"
        return Finding(level, kind, cited, line, msg, suggestions=m.suggestions)

    # ------------------------------------------------------------------ the check
    def check(self, text: str) -> Report:
        ex = extract(text)
        findings: list[Finding] = []

        for c in ex.statutes:
            cited = c.text.rstrip(" .,;")
            if c.act is None:
                before = text[max(0, c.start - 25):c.start].lower()
                after = text[c.end:c.end + 30].lower()
                if (re.search(r"(this|said|that|same)\s+(act|code|ordinance)\W*$|(এই|উক্ত)\s+\S*\s*$", before)
                        or re.match(r"\s*,?\s*(of|under|in)\s+(this|the said|that|the same|the principal)\s+(act|code|ordinance|order)", after)):
                    continue
                findings.append(Finding(UNCHECKED, "statute", cited, c.line,
                                        f"Couldn't tell which law this {c.unit} belongs to, so it wasn't checked."))
                continue
            mention = c.act
            m = self.index.find(mention.name, mention.year, mention.number)
            lo, hi = min(c.start, mention.start), max(c.end, mention.end)
            span = re.sub(r"\s+", " ", text[lo:hi]).strip(" .,;")
            label = span if len(span) <= 120 else f"{cited} of {mention.name}"
            if m.act is None:
                if mention.lang == "bn" and not (mention.year or mention.number):
                    # a Bangla phrase that only ends like a law's name ("অন্য কোন আইনের"); don't guess
                    findings.append(Finding(UNCHECKED, "statute", label, c.line,
                                            f"Couldn't identify the law “{mention.name}”, so this wasn't checked."))
                else:
                    findings.append(self._not_found(mention, label, c.line, "statute", m))
                continue
            act = self._refresh(m.act)
            law = self._law(act)
            problems = self._name_problems(mention, m, label, c.line, "statute")
            if re.search(r"\bSchedule\b|তফসিল", mention.name + text[c.end:mention.start] if mention.start > c.end else mention.name):
                problems.append(Finding(UNCHECKED, "statute", label, c.line,
                                        f"This points into a Schedule of {law}; Schedule entries aren't checked.",
                                        law, act.url))
                findings.extend(problems)
                continue
            unit = c.unit if c.unit != act.unit and act.id != 367 else act.unit  # an Order's "Article 7"
            if m.year_mismatch and mention.year:
                findings.extend(problems)  # not sure which law is meant, so its sections can't be checked
                continue
            missing, omitted, unknown = [], [], False
            for n in c.numbers:
                has = act.has_section(n)
                if has is None:
                    unknown = True
                elif not has:
                    missing.append(n)
                elif n in act.omitted:
                    omitted.append(n)
            if missing:
                rng = act.section_range()
                top = max((int(x) for x in act.sections if x.isdigit()), default=0)
                beyond = [n for n in missing if int(re.match(r"\d+", n).group()) > top]
                inside = [n for n in missing if n not in beyond]
                if beyond:
                    plural = "s" if len(beyond) > 1 else ""
                    problems.append(Finding(ERROR, "statute", label, c.line,
                                            f"{unit.capitalize()}{plural} {', '.join(beyond)} {'do' if plural else 'does'} not exist "
                                            f"in {law}" + (f" (it has {unit}s {rng})." if rng else "."), law, act.url))
                if inside:
                    plural = "s" if len(inside) > 1 else ""
                    problems.append(Finding(ERROR, "statute", label, c.line,
                                            f"{unit.capitalize()}{plural} {', '.join(inside)} {'are' if plural else 'is'} not in the "
                                            f"current text of {law}. It was repealed or never existed; check before citing it.",
                                            law, act.url))
            if omitted:
                problems.append(Finding(WARNING, "statute", label, c.line,
                                        f"{unit.capitalize()} {', '.join(omitted)} of {law} has been omitted or repealed.",
                                        law, act.url))
            if unknown:
                problems.append(Finding(UNCHECKED, "statute", label, c.line,
                                        f"The index has no {unit} list for {law}, so the {unit} number wasn't checked. "
                                        f"Open {act.url} to check it.", law, act.url))
            if not problems:
                if len(c.numbers) == 1:
                    msg = f"{unit.capitalize()} {c.numbers[0]} exists in {law}."
                else:
                    nums = ", ".join(c.numbers[:-1]) + " and " + c.numbers[-1]
                    msg = f"{unit.capitalize()}s {nums} exist in {law}."
                problems.append(Finding(OK, "statute", label, c.line, msg, law, act.url))
            findings.extend(problems)

        seen: set[tuple[str, int | None]] = set()
        for a in ex.bare_acts:
            key = (title_key(a.name), a.year)
            if key in seen:
                continue
            m = self.index.find(a.name, a.year, a.number)
            cited = text[a.start:a.end].strip()
            if m.act is None:
                # only report unknown names that look like a full law name with a year, to avoid noise
                if a.year or a.number:
                    seen.add(key)
                    findings.append(self._not_found(a, cited, _line(text, a.start), "act", m))
                continue
            if m.how == "suffix" and not (a.year or a.number):
                continue  # a phrase that merely ends in a law's name
            seen.add(key)
            act = self._refresh(m.act)
            problems = self._name_problems(a, m, cited, _line(text, a.start), "act")
            if not problems:
                problems.append(Finding(OK, "act", cited, _line(text, a.start), f"{self._law(act)} is a law of Bangladesh.",
                                        self._law(act), act.url))
            findings.extend(problems)

        for c in ex.cases:
            problems = check_case(c, self.this_year)
            name = f"{c.case_name}, " if c.case_name else ""
            cited = f"{name}{c.text}"
            link = free_link(c)
            if problems:
                for p in problems:
                    findings.append(Finding(p.level, "case", cited, c.line, p.message, url=link))
            else:
                msg = "Format looks right. " + (f"A free copy is in the Supreme Court Online Bulletin: {link}" if link else CASE_LOOKUP)
                findings.append(Finding(MANUAL, "case", cited, c.line, msg, url=link))

        findings.sort(key=lambda f: (f.line, _ORDER[f.level]))
        return Report(findings, self.index.source, self.index.snapshot, self.online is not None, self.notes)


def _tidy(s: str) -> str:
    s = re.sub(r"^(?:এই\s+\S+\s+)", "", s.strip())
    s = re.sub(r"\s*দ্বারা\s*রহিত.*$", "", s)
    s = re.sub(r"^.*?\brepealed\s+by\s+", "", s, flags=re.I)
    return re.sub(r"\(\s+", "(", re.sub(r"\s+\)", ")", re.sub(r"\s+", " ", s))).strip(" .।")


def _line(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def check_text(text: str, online: bool = False, index: ActIndex | None = None) -> Report:
    """Check a draft. With online=True the live bdlaws site is asked about every law the draft cites."""
    client = None
    if online:
        from .online import BdLaws

        client = BdLaws()
    return Checker(index=index, online=client).check(text)
