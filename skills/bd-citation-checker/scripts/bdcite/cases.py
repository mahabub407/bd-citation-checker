"""Checks on case citations ("56 DLR (AD) 1"): known report, division, volume against year, page.

Judgments themselves sit on paid sites, so a case that passes these checks still has to be read
by hand. These checks catch citations that cannot be right, which is what fabricated ones often are.
"""
from __future__ import annotations

import datetime as _dt
import json
from dataclasses import dataclass
from importlib import resources

from .extract import CaseCite
from .text import roman_to_int

_DATA = json.loads((resources.files("bdcite") / "data" / "reporters.json").read_text(encoding="utf-8"))
REPORTERS: dict = _DATA["reporters"]
DIVISIONS: dict = _DATA["divisions"]
BD_DIVISIONS_FROM = 1972  # the Appellate and High Court Divisions date from the 1972 Constitution


@dataclass
class CaseProblem:
    level: str  # "error" or "warning"
    message: str


def implied_years(reporter: str, volume: int) -> list[int] | None:
    r = REPORTERS.get(reporter)
    if not r:
        return None
    if r["volume_rule"] == "yearly" and r.get("first_year"):
        return [r["first_year"] + volume - 1]
    if r["volume_rule"] == "table":
        ys = r.get("volume_years", {}).get(str(volume))
        return list(ys) if ys else None
    return None


def free_link(c: CaseCite) -> str | None:
    """A free official copy, where one exists (the Supreme Court Online Bulletin)."""
    r = REPORTERS.get(c.reporter, {})
    vol = roman_to_int(c.volume)
    if not r.get("free_url") or vol is None:
        return None
    years = r.get("volume_years", {}).get(str(vol))
    if not years:
        return None
    year = c.year if c.year in years else years[0]
    return r["free_url"].format(volume=vol, year=year)


def check_case(c: CaseCite, this_year: int | None = None) -> list[CaseProblem]:
    this_year = this_year or _dt.date.today().year
    out: list[CaseProblem] = []
    r = REPORTERS.get(c.reporter)
    if not c.known_reporter or r is None:
        known = ", ".join(sorted(REPORTERS))
        return [CaseProblem("warning", f"“{c.reporter}” is not a Bangladesh law report this checker knows ({known}). Check the abbreviation.")]
    label = r.get("name") or c.reporter
    vol = roman_to_int(c.volume)
    if vol is None or vol == 0:
        out.append(CaseProblem("error", f"“{c.volume}” is not a valid volume number."))
        return out

    # division
    if c.division:
        div = c.division
        allowed = r.get("divisions", [])
        if div not in allowed and div.upper() not in allowed:
            out.append(CaseProblem("warning", f"“({div})” is not a court division {c.reporter} uses (expected {', '.join(allowed[:3])})."))
    elif c.reporter not in ("BCR", "BTD", "ADC"):
        out.append(CaseProblem("warning", "The citation doesn't say which division decided it, (AD) or (HCD)."))

    # volume against year
    years = implied_years(c.reporter, vol)
    confirmed = bool(r.get("confirmed"))
    if years:
        first = min(years)
        if first > this_year:
            level = "error" if confirmed else "warning"
            out.append(CaseProblem(level, f"Volume {vol} of {label} would be from {first}, so it doesn't exist yet."
                                   + ("" if confirmed else " (This assumes one volume a year.)")))
        elif c.year and all(abs(c.year - y) >= 1 for y in years):
            gap = min(abs(c.year - y) for y in years)
            when = " or ".join(str(y) for y in years)
            if gap >= 2:
                level = "error" if confirmed else "warning"
                out.append(CaseProblem(level, f"Volume and year don't match: {vol} {c.reporter} is from {when}, not {c.year}."
                                       + ("" if confirmed else " (This assumes one volume a year.)")))
            elif confirmed:
                out.append(CaseProblem("warning", f"Year is one off: {vol} {c.reporter} is from {when}, not {c.year}."))
        if c.division in ("AD", "HCD") and first < BD_DIVISIONS_FROM:
            out.append(CaseProblem("error", f"{vol} {c.reporter} is from {first}, before the Appellate and High Court "
                                            f"Divisions existed (1972), so it can't be an ({c.division}) report."))
    elif c.reporter == "SCOB" and c.year and c.year < 2024 and vol > 19:
        out.append(CaseProblem("error", f"SCOB had not reached volume {vol} by {c.year}."))

    if r.get("first_year") and c.year and c.year < r["first_year"]:
        out.append(CaseProblem("error", f"{label} started in {r['first_year']}, so it has no {c.year} volume."))
    if c.page is None:
        out.append(CaseProblem("warning", "No page number."))
    return out
