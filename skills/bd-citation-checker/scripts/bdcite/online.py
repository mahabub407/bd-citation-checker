"""Live checks against the official Laws of Bangladesh site (bdlaws.minlaw.gov.bd).

Only Python's standard library is used. Pages are cached for a week in the cache folder
(~/.cache/bdcite, or $BDCITE_CACHE) and the site is asked at most once every 1.5 seconds.
If the site cannot be reached or its layout changes, the caller falls back to the bundled index.
"""
from __future__ import annotations

import html
import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .index import cache_dir
from .text import norm_section, normalize_space, year_of

HOSTS = ("https://bdlaws.minlaw.gov.bd", "http://bdlaws.minlaw.gov.bd")
USER_AGENT = "bdcite/0.1 (Bangladesh legal citation checker)"
CACHE_DAYS = 7


@dataclass
class LiveAct:
    id: int
    title: str = ""
    repealed: bool = False
    repeal_note: str = ""
    sections: list[str] | None = None  # None when the page's list could not be read
    omitted: list[str] = field(default_factory=list)


def _strip(h: str) -> str:
    return normalize_space(html.unescape(re.sub(r"<[^>]+>", " ", h)))


def parse_act_page(page: str, act_id: int) -> LiveAct:
    """Read an act page (act-N.html): title, repeal notice, and the section numbers in its contents list."""
    live = LiveAct(id=act_id)
    m = re.search(r'class="[^"]*\bbg-act-section\b[^"]*"[^>]*>.*?<h3[^>]*>(.*?)</h3>', page, re.S)
    if m:
        title = _strip(m.group(1))
        live.title = re.sub(r"^\d{1,3}\s*\[?\s*(?=\D)", "", title).replace("[", "").replace("]", "").strip()
    m = re.search(r'<section[^>]*class="[^"]*\bbt-act-repealed\b[^"]*"[^>]*>(.*?)</section>', page, re.S)
    if m:
        live.repealed = True
        live.repeal_note = _strip(m.group(1))
    entries = re.findall(r'<p[^>]*class="[^"]*\bact-section-name\b[^"]*"[^>]*>(.*?)</p>', page, re.S)
    nums: list[str] = []
    numbered = 0
    for e in entries:
        text = _strip(e)
        mm = re.match(r"^\[?\s*(\d{1,4}[A-Z]{0,3}|[০-৯]{1,4}[ক-জ]?)\s*[.।৷]", text)
        if not mm:
            continue
        numbered += 1
        n = norm_section(mm.group(1))
        if n not in nums:
            nums.append(n)
        if re.search(r"\[(?:Omitted|Repealed)\b|বিলুপ্ত|রহিত", text, re.I):
            live.omitted.append(n)
    # chapter and part headings have no number; if almost nothing has one, the layout is not what we expect
    if numbered >= 1 and numbered >= len(entries) // 3:
        live.sections = nums
    return live


def parse_volume_page(page: str) -> list[dict]:
    """Read a volume list (volume-N.html): every act's id, title and whether the site marks it repealed."""
    rows = []
    for m in re.finditer(r'<a([^>]*)href="/act-(?:details-)?(\d+)\.html"[^>]*>(.*?)</a>', page, re.S):
        attrs, aid, label = m.group(1), int(m.group(2)), _strip(m.group(3))
        if not label:
            continue
        rows.append({"id": aid, "title": label, "year": year_of(label), "repealed": "text-style-repealed" in attrs})
    return rows


class BdLaws:
    """A polite client for bdlaws.minlaw.gov.bd with an on-disk cache."""

    def __init__(self, cache: Path | None = None, delay: float = 1.5, timeout: float = 30.0, use_cache: bool = True):
        self.cache = (cache or cache_dir()) / "pages"
        self.delay = delay
        self.timeout = timeout
        self.use_cache = use_cache
        self._last = 0.0

    def _get(self, path: str) -> str:
        cfile = self.cache / (re.sub(r"[^\w.-]", "_", path.strip("/")) or "index")
        if self.use_cache and cfile.exists() and time.time() - cfile.stat().st_mtime < CACHE_DAYS * 86400:
            return cfile.read_text(encoding="utf-8")
        err: Exception | None = None
        for host in HOSTS:
            wait = self.delay - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.time()
            try:
                req = urllib.request.Request(host + path, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    raw = r.read()
                text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8", "replace")
                self.cache.mkdir(parents=True, exist_ok=True)
                cfile.write_text(text, encoding="utf-8")
                return text
            except (urllib.error.URLError, OSError, ValueError) as e:  # try the next host
                err = e
        raise ConnectionError(f"could not reach bdlaws.minlaw.gov.bd ({err})")

    def act(self, act_id: int) -> LiveAct:
        return parse_act_page(self._get(f"/act-{act_id}.html"), act_id)

    def update_index(self, max_volume: int = 80, progress=None) -> dict:
        """Fetch every volume list and save titles and repeal marks to the cache, for `bdcite update-index`."""
        acts: dict[int, dict] = {}
        empty = 0
        for v in range(1, max_volume + 1):
            try:
                rows = parse_volume_page(self._get(f"/volume-{v}.html"))
            except ConnectionError:
                rows = []
            if progress:
                progress(v, len(rows))
            if not rows:
                empty += 1
                if empty >= 3 and v > 50:
                    break
                continue
            empty = 0
            for r in rows:
                acts[r["id"]] = r
        if not acts:
            raise ConnectionError("no acts found on bdlaws volume pages")
        data = {"fetched": time.strftime("%Y-%m-%d"), "acts": sorted(acts.values(), key=lambda r: r["id"])}
        out = cache_dir() / "index.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return data
