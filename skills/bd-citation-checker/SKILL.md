---
name: bd-citation-checker
description: Checks the legal citations in a Bangladesh legal draft, petition, judgment, opinion, memo or AI answer, in English or Bangla. Confirms that each cited Act, Ordinance, Order, the Constitution and each section or article really exists in the Laws of Bangladesh (bdlaws.minlaw.gov.bd), catches wrong years and act numbers, flags repealed laws such as the Digital Security Act 2018, and checks that case citations like 56 DLR (AD) 1, BLD, BLC and SCOB are possible (volume against year, division, page). Lists every case for the lawyer to read by hand. Use when the user asks to check, verify, cite-check or audit citations, find fake or hallucinated laws or cases, or review an AI-written legal draft for Bangladesh; or mentions দণ্ডবিধি, ধারা, ফৌজদারি কার্যবিধি, CrPC, Penal Code, DLR or BLD. Runs locally with Python 3.9+ and no dependencies.
---

# Bangladesh legal citation checker

AI tools invent legal citations: sections that don't exist, Acts with the
wrong year, laws that were repealed years ago, and law reports that were never
published. In August 2026 Bangladesh's Chief Justice warned lawyers against
filing unchecked AI output. This skill checks a draft's citations against the
official Laws of Bangladesh and reports what is wrong, what needs a second
look, and which cases must still be read by hand.

## Run it

The code is in `scripts/` next to this file. It needs only Python 3.9 or newer.

```bash
python3 scripts/run.py check draft.docx              # .txt, .md or .docx
python3 scripts/run.py check draft.txt --problems-only
python3 scripts/run.py check draft.txt -f markdown -o report.md
python3 scripts/run.py check draft.txt -f json       # for further processing
python3 scripts/run.py check - < draft.txt           # read from stdin
python3 scripts/run.py lookup "Penal Code" 302 304A  # one law, some sections
python3 scripts/run.py lookup "দণ্ডবিধি" ৩০২
```

Add `--online` to `check` or `lookup` to ask the live bdlaws.minlaw.gov.bd site
about every law the draft cites (repeal notices and section lists as they are
today). Without it the bundled index is used, which works offline. If the site
can't be reached the tool says so and falls back to the index.

When the user pastes a draft into the conversation instead of giving a file,
write it to a UTF-8 `.txt` file first and run `check` on that file.

## What the report means

| Tag | Meaning |
|-----|---------|
| `ERROR` | Can't be right: the law isn't in the Laws of Bangladesh, the section doesn't exist, the year is wrong, or a law report volume is impossible (for example 85 DLR, which would be from 2033). |
| `WARN` | Needs a look: the law was repealed, a section was omitted, the act number or year is one off, a report abbreviation is unknown, a division or page is missing, or several laws share the name. |
| `CHECK` | The case citation is well formed. Judgments sit on paid sites (CLC, BDLex) or in print, so a lawyer must still read it. SCOB cases get a free link to the Supreme Court's own PDF. |
| `SKIP` | Not checked, for example a section number with no law named near it. |
| `OK` | The law and section exist. |

The exit status is 1 when there are errors, so the check can run in scripts and CI.

## How to report back to the user

1. Lead with the errors, one line each: the citation as written, its line, and what is wrong. Give the suggested correct name when the tool offers one.
2. Then the warnings, especially repealed laws, saying which law replaced them.
3. Then the list of cases to look up by hand, with any free SCOB links.
4. Say plainly that the tool checks that laws and sections exist and that case citations are possible; it does not read judgments or confirm that a case says what the draft claims. A lawyer must confirm every authority before filing.

Don't "fix" a citation by guessing. If a law or section is reported missing,
say so and let the user decide; offer `lookup` to show what the law does contain.

## Limits to keep in mind

- The bundled index is a snapshot (its date is printed in every report). A law
  passed after that date shows as not found: run with `--online`, or run
  `python3 scripts/run.py update-index` once to refresh titles and repeal marks.
- A repealed law can still be the right citation for events that happened
  under it, so repeal is a warning, not an error.
- Only sections are checked, not sub-sections: `25(2)` is checked as section 25.
- Volume-year checks are exact for DLR and SCOB; for BLD, BLC, BLT, MLR and ADC
  they assume one volume a year and only give warnings.
