"""Turn a Report into text for a terminal, Markdown for a document, or JSON for other programs."""
from __future__ import annotations

import json

from .checker import ERROR, MANUAL, OK, UNCHECKED, WARNING, Report

_TAG = {ERROR: "ERROR", WARNING: "WARN ", MANUAL: "CHECK", UNCHECKED: "SKIP ", OK: "OK   "}
_HEAD = {
    ERROR: "Errors: these citations are wrong",
    WARNING: "Warnings: check these before filing",
    MANUAL: "Cases to look up by hand",
    UNCHECKED: "Not checked",
    OK: "Verified",
}


def summary_line(r: Report) -> str:
    parts = [f"{r.count(ERROR)} error(s)", f"{r.count(WARNING)} warning(s)", f"{r.count(MANUAL)} case(s) to look up",
             f"{r.count(OK)} verified"]
    if r.count(UNCHECKED):
        parts.append(f"{r.count(UNCHECKED)} not checked")
    return ", ".join(parts)


def _source(r: Report) -> str:
    src = "live bdlaws.minlaw.gov.bd" if r.online else f"{r.index_source} index"
    if r.index_snapshot and not r.online:
        src += f" ({r.index_snapshot})"
    return src


def _loose(r: Report) -> list:
    """Section numbers with no law named near them: listed together, not one by one."""
    return [f for f in r.findings if f.level == UNCHECKED and f.law is None]


def _loose_line(r: Report) -> str:
    loose = _loose(r)
    if not loose:
        return ""
    where = ", ".join(sorted({str(f.line) for f in loose}, key=int)[:15])
    more = "…" if len({f.line for f in loose}) > 15 else ""
    return (f"{len(loose)} section or article number(s) with no law named next to them were not checked "
            f"(lines {where}{more}).")


def to_text(r: Report, show_ok: bool = True) -> str:
    lines = [f"Bangladesh citation check: {summary_line(r)}", f"Checked against: {_source(r)}", ""]
    loose = {id(f) for f in _loose(r)}
    for f in r.findings:
        if (f.level == OK and not show_ok) or id(f) in loose:
            continue
        lines.append(f"[{_TAG[f.level]}] line {f.line}: {f.citation}")
        lines.append(f"         {f.message}")
    if loose:
        lines.append(_loose_line(r))
    for n in r.notes:
        lines.append(f"Note: {n}")
    if not r.findings:
        lines.append("No citations found.")
    lines.append("")
    lines.append("This tool checks that cited laws and sections exist and that case citations are well formed. "
                 "It does not read judgments. A lawyer must still confirm every authority.")
    return "\n".join(lines)


def to_markdown(r: Report, show_ok: bool = True) -> str:
    out = ["# Citation check", "", f"**{summary_line(r)}**. Checked against {_source(r)}.", ""]
    loose = {id(f) for f in _loose(r)}
    for level in (ERROR, WARNING, MANUAL, UNCHECKED, OK):
        items = [f for f in r.findings if f.level == level and id(f) not in loose]
        if not items or (level == OK and not show_ok):
            continue
        out += [f"## {_HEAD[level]} ({len(items)})", ""]
        for f in items:
            cite = f.citation.replace("|", "\\|")
            out.append(f"- **Line {f.line}:** {cite}. {f.message}")
        out.append("")
    if loose:
        out += [_loose_line(r), ""]
    for n in r.notes:
        out.append(f"> {n}")
    out += ["", "_This report checks that cited laws and sections exist and that case citations are well formed. "
            "It does not read judgments. A lawyer must still confirm every authority._", ""]
    return "\n".join(out)


def to_json(r: Report) -> str:
    return json.dumps(r.to_dict(), ensure_ascii=False, indent=2)
