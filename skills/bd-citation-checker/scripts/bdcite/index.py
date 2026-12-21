"""The index of Bangladesh laws: find an act by name (English or Bangla, full or short), check years and sections."""
from __future__ import annotations

import difflib
import gzip
import json
import os
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

from .text import roman_to_int, title_key, year_of

BDLAWS = "http://bdlaws.minlaw.gov.bd"


def cache_dir() -> Path:
    base = os.environ.get("BDCITE_CACHE") or os.path.join(
        os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache"), "bdcite"
    )
    return Path(base)


@dataclass
class Act:
    id: int
    title: str
    year: int | None
    number: str | None = None
    kind: str = "act"
    lang: str = "en"
    sections: list[str] = field(default_factory=list)
    omitted: list[str] = field(default_factory=list)
    repealed_by: str | None = None
    repealed: bool = False

    @property
    def url(self) -> str:
        return f"{BDLAWS}/act-{self.id}.html"

    @property
    def unit(self) -> str:
        return "article" if self.id == 367 else "section"

    def has_section(self, num: str) -> bool | None:
        """True/False when the index lists this act's sections, None when it does not."""
        if not self.sections:
            return None
        return num in set(self.sections)

    def section_range(self) -> str:
        nums = [s for s in self.sections if s.isdigit()]
        if not nums:
            return ""
        return f"{min(int(n) for n in nums)} to {max(int(n) for n in nums)}"


@dataclass
class Match:
    act: Act | None
    how: str  # "title", "alias", "suffix", "none"
    year_mismatch: int | None = None  # the year the act really has, when the draft gave another
    number_mismatch: str | None = None
    suggestions: list[str] = field(default_factory=list)
    other_years: list[int] = field(default_factory=list)
    dropped: str = ""  # words in front of the name that were not part of the law's name


def _load_json_resource(name: str) -> dict:
    path = resources.files("bdcite") / "data" / name
    raw = path.read_bytes()
    if name.endswith(".gz"):
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8"))


class ActIndex:
    """All the acts the checker knows, looked up by a forgiving key (see text.title_key)."""

    def __init__(self, acts: list[Act], aliases: list[dict] | None = None, snapshot: str | None = None,
                 source: str = "bundled"):
        self.acts = {a.id: a for a in acts}
        self.snapshot = snapshot
        self.source = source
        self.by_key: dict[str, list[Act]] = {}
        for a in acts:
            self.by_key.setdefault(title_key(a.title), []).append(a)
        # alias key -> list of (act id, year or None)
        self.alias: dict[str, list[tuple[int, int | None]]] = {}
        self.alias_name: dict[int, str] = {}  # an English name for acts whose official title is Bangla
        for entry in aliases or []:
            for name in entry["names"]:
                self.alias.setdefault(title_key(name), []).append((entry["id"], entry.get("year")))
            first = entry["names"][0]
            if first.isascii() and entry["id"] not in self.alias_name:
                self.alias_name[entry["id"]] = first + (f", {entry['year']}" if entry.get("year") else "")
        self._keys = list(self.by_key) + list(self.alias)

    # ------------------------------------------------------------------ loading
    @classmethod
    def load(cls, prefer_cache: bool = True) -> "ActIndex":
        data = _load_json_resource("acts.json.gz")
        acts = [cls._act_from_json(a) for a in data["acts"]]
        snapshot, source = data.get("snapshot"), "bundled"
        cached = cache_dir() / "index.json"
        if prefer_cache and cached.exists():
            try:
                live = json.loads(cached.read_text(encoding="utf-8"))
                acts, snapshot = cls._merge_live(acts, live), live.get("fetched")
                source = "bdlaws (updated)"
            except (ValueError, KeyError, OSError):
                pass
        aliases = _load_json_resource("aliases.json")["aliases"]
        return cls(acts, aliases, snapshot, source)

    @staticmethod
    def _act_from_json(a: dict) -> Act:
        return Act(
            id=a["id"], title=a["t"], year=a.get("y"), number=a.get("no"), kind=a.get("k", "act"),
            lang=a.get("l", "en"), sections=a.get("s", []), omitted=a.get("om", []),
            repealed_by=a.get("rep"), repealed=bool(a.get("rep")) or bool(a.get("repealed")),
        )

    @staticmethod
    def _merge_live(acts: list[Act], live: dict) -> list[Act]:
        """Lay a list fetched from bdlaws (titles, repeal marks) over the bundled acts, keeping known sections."""
        by_id = {a.id: a for a in acts}
        for row in live.get("acts", []):
            aid = int(row["id"])
            a = by_id.get(aid)
            if a is None:
                a = Act(id=aid, title=row["title"], year=row.get("year") or year_of(row["title"]))
                by_id[aid] = a
            else:
                a.title = row["title"] or a.title
            if row.get("repealed"):
                a.repealed = True
        return list(by_id.values())

    # ------------------------------------------------------------------ lookup
    def get(self, act_id: int) -> Act | None:
        return self.acts.get(act_id)

    def display(self, act: Act) -> str:
        """The act's official title, with an English name in brackets when the title is Bangla."""
        en = self.alias_name.get(act.id)
        if act.lang == "bn" and en:
            return f"{en} ({act.title})"
        return act.title

    def _candidates(self, key: str) -> list[tuple[Act, str]]:
        out: list[tuple[Act, str]] = [(a, "title") for a in self.by_key.get(key, [])]
        for aid, _year in self.alias.get(key, []):
            a = self.acts.get(aid)
            if a is not None and all(a is not o for o, _ in out):
                out.append((a, "alias"))
        return out

    def _alias_year_ok(self, key: str, act: Act, year: int | None) -> bool:
        for aid, ay in self.alias.get(key, []):
            if aid == act.id and (ay is None or year is None or ay == year):
                return True
        return False

    def find(self, name: str, year: int | None = None, number: str | None = None) -> Match:
        """Find the act a draft means by `name` (and the year / act number it gives, if any).

        Tries the whole name, then shorter and shorter endings of it ("Rahim's case under the Penal Code"
        ends in "Penal Code"), so a name the extractor caught with extra words in front still matches.
        """
        if year is None:
            year = year_of(name)
        key = title_key(name)
        words = key.split()
        for start in range(len(words)):
            sub = " ".join(words[start:])
            if start and len(words) - start < 2 and not self.alias.get(sub):
                break
            cands = self._candidates(sub)
            if not cands:
                continue
            how = "suffix" if start else None
            # prefer the act whose year matches; aliases with a year only count for that year
            usable = [(a, h) for a, h in cands if h == "title" or self._alias_year_ok(sub, a, year)]
            if not usable:
                usable = cands
            exact = [(a, h) for a, h in usable if year is None or a.year == year]
            if exact:
                best, h = self._prefer(exact)
                m = Match(best, how or h, other_years=self._years(usable, best), dropped=" ".join(words[:start]))
                return self._with_number(m, number)
            # name found, year differs
            if start:
                continue  # only the end of the name matched; a year clash there means it's another law
            best, h = self._prefer(usable)
            m = Match(best, how or h, year_mismatch=best.year, other_years=self._years(usable, best),
                      dropped=" ".join(words[:start]))
            return self._with_number(m, number)
        sugg = difflib.get_close_matches(key, self._keys, n=3, cutoff=0.75)
        titles = []
        for s in sugg:
            for a, _ in self._candidates(s):
                if self.display(a) not in titles:
                    titles.append(self.display(a))
        return Match(None, "none", suggestions=titles[:3])

    @staticmethod
    def _years(cands: list[tuple[Act, str]], best: Act) -> list[int]:
        return sorted({a.year for a, _ in cands if a.year and a is not best})

    @staticmethod
    def _prefer(cands: list[tuple[Act, str]]) -> tuple[Act, str]:
        # an act in force over a repealed one, then the newest
        return sorted(cands, key=lambda c: (c[0].repealed, -(c[0].year or 0)))[0]

    @staticmethod
    def _with_number(m: Match, number: str | None) -> Match:
        if m.act is None or not number or not m.act.number:
            return m
        given, real = roman_to_int(number), roman_to_int(m.act.number)
        if given is not None and real is not None and given != real:
            m.number_mismatch = m.act.number
        return m
