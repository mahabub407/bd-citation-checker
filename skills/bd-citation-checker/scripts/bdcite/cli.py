"""Command line: `bdcite check draft.docx`, `bdcite lookup "Penal Code" 302`, `bdcite update-index`."""
from __future__ import annotations

import argparse
import sys

from . import __version__
from .checker import ERROR, WARNING, Checker
from .index import ActIndex
from .report import to_json, to_markdown, to_text
from .text import norm_section, read_document


def _reconfigure_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # Bangla on Windows consoles
        except (AttributeError, ValueError):
            pass


def cmd_check(args: argparse.Namespace) -> int:
    if args.file == "-":
        text = sys.stdin.read()
    else:
        try:
            text = read_document(args.file)
        except (OSError, KeyError) as e:
            print(f"bdcite: can't read {args.file}: {e}", file=sys.stderr)
            return 2
    client = None
    if args.online:
        from .online import BdLaws

        client = BdLaws(use_cache=not args.no_cache)
    report = Checker(index=ActIndex.load(), online=client).check(text)
    if args.format == "json":
        out = to_json(report)
    elif args.format == "markdown":
        out = to_markdown(report, show_ok=not args.problems_only)
    else:
        out = to_text(report, show_ok=not args.problems_only)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(out + "\n")
    else:
        print(out)
    if args.fail_on == "never":
        return 0
    if report.count(ERROR) or (args.fail_on == "warning" and report.count(WARNING)):
        return 1
    return 0


def cmd_lookup(args: argparse.Namespace) -> int:
    index = ActIndex.load()
    m = index.find(args.name, args.year)
    if m.act is None:
        print(f"No law called “{args.name}” in the index.")
        if m.suggestions:
            print("Did you mean: " + "; ".join(m.suggestions))
        return 1
    act = m.act
    if args.online:
        from .online import BdLaws

        try:
            live = BdLaws().act(act.id)
            act.repealed = live.repealed
            act.repealed_by = live.repeal_note or act.repealed_by
            if live.sections:
                act.sections, act.omitted = live.sections, live.omitted
        except ConnectionError as e:
            print(f"(couldn't reach bdlaws: {e}; showing the bundled index)")
    print(index.display(act))
    print(f"  bdlaws: {act.url}")
    if act.number:
        print(f"  Act number: {act.number} of {act.year}")
    print(f"  Status: {'repealed' + (' by ' + act.repealed_by if act.repealed_by else '') if act.repealed else 'in force (as far as the index shows)'}")
    if act.sections:
        print(f"  {act.unit.capitalize()}s: {len(act.sections)} ({act.section_range()})")
    if m.year_mismatch and args.year:
        print(f"  Note: this law is from {act.year}, not {args.year}.")
    for s in args.sections or []:
        n = norm_section(s)
        has = act.has_section(n)
        state = "unknown (no section list)" if has is None else ("exists" if has else "DOES NOT EXIST")
        if has and n in act.omitted:
            state = "omitted or repealed"
        print(f"  {act.unit} {n}: {state}")
    return 0


def cmd_update(args: argparse.Namespace) -> int:
    from .online import BdLaws

    def progress(v: int, n: int) -> None:
        print(f"  volume {v}: {n} acts", file=sys.stderr)

    try:
        data = BdLaws(use_cache=False).update_index(progress=progress)
    except ConnectionError as e:
        print(f"bdcite: {e}", file=sys.stderr)
        return 2
    print(f"Saved {len(data['acts'])} acts from bdlaws.minlaw.gov.bd ({data['fetched']}).")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="bdcite",
        description="Check the Bangladesh laws, sections and case reports cited in a legal draft (English or Bangla).",
    )
    p.add_argument("--version", action="version", version=f"bdcite {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("check", help="check every citation in a draft (.txt, .md or .docx; '-' reads stdin)")
    c.add_argument("file")
    c.add_argument("--online", action="store_true", help="also ask the live bdlaws.minlaw.gov.bd site about each law")
    c.add_argument("--no-cache", action="store_true", help="with --online, don't reuse pages fetched in the last week")
    c.add_argument("-f", "--format", choices=("text", "markdown", "json"), default="text")
    c.add_argument("-o", "--output", help="write the report to this file")
    c.add_argument("--problems-only", action="store_true", help="leave verified citations out of the report")
    c.add_argument("--fail-on", choices=("error", "warning", "never"), default="error",
                   help="exit with status 1 on errors (default), on warnings too, or never")
    c.set_defaults(func=cmd_check)

    lk = sub.add_parser("lookup", help="look up one law, and optionally some section numbers")
    lk.add_argument("name", help='e.g. "Penal Code", "CrPC", "দণ্ডবিধি", "Digital Security Act"')
    lk.add_argument("sections", nargs="*", help="section or article numbers to check")
    lk.add_argument("--year", type=int)
    lk.add_argument("--online", action="store_true")
    lk.set_defaults(func=cmd_lookup)

    up = sub.add_parser("update-index", help="refresh law titles and repeal marks from bdlaws.minlaw.gov.bd")
    up.set_defaults(func=cmd_update)
    return p


def main(argv: list[str] | None = None) -> int:
    _reconfigure_stdout()
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
