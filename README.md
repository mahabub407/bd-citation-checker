# bd-citation-checker

**Catch fake and wrong legal citations in Bangladesh legal drafts, in English or Bangla, before they reach a court.**

AI tools write convincing legal drafts and invent the authorities in them: a section
that doesn't exist, an Act with the wrong year, a law that was repealed years ago, a
law report volume that was never printed. In August 2026 Bangladesh's Chief Justice
[warned lawyers against filing unverified AI output](https://www.dhakatribune.com/bangladesh/court/418574/chief-justice-warns-against-use-of-ai-in-court),
and courts have [no easy way to check citations](https://completeaitraining.com/news/bangladesh-needs-a-courtroom-ai-policy-as-fake-citations/).
Tools exist for [India](https://github.com/nirbhay4596-code/CiteCheck) and the
[United States](https://github.com/john-walkoe/courtlistener_citations_mcp). This is one for Bangladesh.

`bdcite` reads a draft (.txt, .md or .docx), finds every law, section, article and
case report it cites, and checks them against the official
[Laws of Bangladesh](http://bdlaws.minlaw.gov.bd) published by the Legislative and
Parliamentary Affairs Division.

- Works offline with a bundled index of **1,668 Bangladesh laws** and their section numbers.
- Optional `--online` mode asks bdlaws.minlaw.gov.bd about each law as it stands today.
- Understands English and Bangla citations: `section 302/34 of the Penal Code`, `s. 497 CrPC`,
  `দণ্ডবিধির ৩০২/৩৪ ধারা`, `ডিজিটাল নিরাপত্তা আইন, ২০১৮ এর ২৫ ধারা`, `সংবিধানের ১০২ অনুচ্ছেদ`.
- Pure Python 3.9+, no dependencies. Also ships as a **Claude skill**.

## What it finds

```text
$ bdcite check examples/ai_draft.txt --problems-only
Bangladesh citation check: 2 error(s), 2 warning(s), 2 case(s) to look up, 4 verified
Checked against: bundled index (2026-07-17)

[WARN ] line 9: section 25 of the Digital Security Act, 2018
         Digital Security Act, 2018 (ডিজিটাল নিরাপত্তা আইন, ২০১৮) has been repealed by সাইবার নিরাপত্তা আইন, ২০২৩ (২০২৩ সনের ৩৯ নং আইন). Cite it only if the matter falls under the old law.
[WARN ] line 10: section 12 of the Bangladesh Artificial Intelligence Act, 2024
         No law called “Bangladesh Artificial Intelligence Act, 2024” is in the Laws of Bangladesh index (index from 2026-07-17). Laws made since 1987 are published in Bangla, so it may be a real law under a Bangla title, or it may be made up. Find it on bdlaws.minlaw.gov.bd before relying on it.
[ERROR] line 12: section 515 of the Penal Code
         Section 515 does not exist in The Penal Code, 1860 (it has sections 1 to 511).
[CHECK] line 14: Bangladesh Legal Aid and Services Trust v. Bangladesh, (2003) 55 DLR (HCD) 363
         Format looks right. Look up the judgment by hand (CLC, BDLex or the printed report) and check it says what the draft claims.
[ERROR] line 15: Abdul Karim v. State, 79 DLR (AD) 112
         Volume 79 of Dhaka Law Reports would be from 2027, so it doesn't exist yet.
[CHECK] line 15: Rahim v. Bangladesh, 16 SCOB [2022] AD 45
         Format looks right. A free copy is in the Supreme Court Online Bulletin: https://www.supremecourt.gov.bd/resources/bulletin/16_SCOB_2022.pdf
```

The same draft in Bangla:

```text
$ bdcite check examples/ai_draft_bn.txt --problems-only
Bangladesh citation check: 1 error(s), 1 warning(s), 1 case(s) to look up, 3 verified
Checked against: bundled index (2026-07-17)

[ERROR] line 5: সাক্ষ্য আইনের ১৯০ ধারা
         Section 190 does not exist in The Evidence Act, 1872 (it has sections 1 to 167).
[WARN ] line 5: ডিজিটাল নিরাপত্তা আইন, ২০১৮ এর ২৫ ধারা
         Digital Security Act, 2018 (ডিজিটাল নিরাপত্তা আইন, ২০১৮) has been repealed by সাইবার নিরাপত্তা আইন, ২০২৩ (২০২৩ সনের ৩৯ নং আইন). Cite it only if the matter falls under the old law.
[CHECK] line 6: ৫৬ DLR (AD) ১
         Format looks right. Look up the judgment by hand (CLC, BDLex or the printed report) and check it says what the draft claims.
```

### Checks

| Citation | What is checked | Result when wrong |
|---|---|---|
| Law name | The Act, Ordinance, Order or the Constitution is in the Laws of Bangladesh, by full name, short name (`CrPC`, `NI Act`, `DSA`), English name of a Bangla-titled law, or Bangla name (`দণ্ডবিধি`, `ফৌজদারি কার্যবিধি`). Spelling variants are matched (`দন্ডবিধি`/`দণ্ডবিধি`, `ফৌজদারী`/`ফৌজদারি`, `Trust`/`Trusts`). | **Error**, with "Did you mean" suggestions. A warning instead for an English name of a law made since 1987 (those laws are published in Bangla, so a real one may simply be unknown by that name) and for amending laws, which the site often doesn't list on their own |
| Year and act number | `Penal Code, 1862` or `(Act No. XL of 1860)` against the real year and number | **Error** (year), warning (number, or a name that has belonged to laws of several years) |
| Section or article | The number exists in that law today (`section 999 of the Penal Code`, or ICT Act section 57, repealed in 2018) | **Error**, with the law's real range |
| Omitted section | The section was omitted or repealed from the law | Warning |
| Repealed law | The whole law was repealed, and by what (from the notice bdlaws prints on the law's page) | Warning: an old law can still be the right citation for old events |
| Same name, several laws | `Copyright Act` with no year (2000 and 2023 both exist) | Warning: add the year |
| Law report | DLR, BLD, BLC, BLT, MLR, ADC, BCR, BTD, SCOB and others; unknown abbreviations | Warning |
| Volume and year | `85 DLR` would be from 2033; `(1990) 56 DLR` should be 2004; SCOB volumes against the Supreme Court's own list | **Error** for DLR and SCOB, warning for others |
| Division | `(AD)` or `(HCD)` present and valid; no `(AD)` report before 1972, when the Appellate Division was created | **Error** / warning |
| Every case | Added to a "look up by hand" list, with a free official link for SCOB cases | Check |

Exit status is `1` when there are errors, so it can guard a document pipeline or CI job.

## Install

```bash
pip install git+https://github.com/mahabub407/bd-citation-checker
```

Or clone the repo and `pip install .`. No other packages are needed.

## Use

```bash
bdcite check petition.docx                      # .txt, .md or .docx
bdcite check petition.docx --problems-only      # hide verified citations
bdcite check petition.docx -f markdown -o report.md
bdcite check petition.docx -f json              # for other programs
bdcite check petition.docx --online             # also ask bdlaws.minlaw.gov.bd today
bdcite check petition.docx --fail-on warning    # exit 1 on warnings too
cat answer.txt | bdcite check -                 # read from stdin

bdcite lookup "Penal Code" 302 304A 999         # one law and some sections
bdcite lookup "দণ্ডবিধি" ৩০২
bdcite lookup "Digital Security Act" --online

bdcite update-index                             # refresh law titles and repeal marks from bdlaws
```

`lookup` output:

```text
The Penal Code, 1860
  bdlaws: http://bdlaws.minlaw.gov.bd/act-11.html
  Act number: XLV of 1860
  Status: in force (as far as the index shows)
  Sections: 554 (1 to 511)
  section 302: exists
  section 304A: exists
  section 999: DOES NOT EXIST
```

### From Python

Check what an AI model wrote before you show it to anyone:

```python
from bdcite import check_text

report = check_text(answer)            # check_text(answer, online=True) asks bdlaws too
for f in report.findings:
    print(f.level, f.line, f.citation, f.message)
if not report.ok:
    ...  # the answer cites a law, section or report that can't be right
```

`report.to_dict()` gives the same data as `-f json`. See [examples/check_in_python.py](examples/check_in_python.py).

### As a Claude skill

[skills/bd-citation-checker](skills/bd-citation-checker) is a ready-made Claude skill. It carries
its own copy of the code and data, so it works with nothing installed. Zip the folder (or run
`python tools/sync_skill.py --zip`) and upload it where Claude lets you add skills, or copy the
folder into your skills folder for Claude Code. Then ask Claude things like
"check the citations in this bail petition" or "এই খসড়ার আইনি উদ্ধৃতিগুলো যাচাই করো".

## How it works

1. **Find citations.** Regular expressions find law names (English names ending in Act, Code,
   Ordinance, Order or Regulation; Bangla names ending in আইন, অধ্যাদেশ, দণ্ডবিধি, কার্যবিধি,
   সংবিধান), section and article references, and case reports. Bangla digits are read as numbers.
   Each section is joined to its law: `section 302 of the Penal Code`, `দণ্ডবিধির ৩০২ ধারা`,
   `section 302 read with section 34 of the Penal Code`, `s. 497 CrPC`.
2. **Find the law.** Names are compared after folding case, punctuation, years and common Bangla
   spelling variants. [aliases.json](src/bdcite/data/aliases.json) adds abbreviations and English
   names for laws whose official title is Bangla.
3. **Check it.** Against the bundled index, or the live site with `--online`.

### Where the data comes from

- **Laws:** [src/bdcite/data/acts.json.gz](src/bdcite/data/acts.json.gz) holds each law's bdlaws id,
  title, year, act number, section numbers and repeal notice. It was built with
  [tools/build_index.py](tools/build_index.py) from the July 2026 snapshot of
  [lawsofbangladesh/laws](https://github.com/lawsofbangladesh/laws) (Apache-2.0), a mirror of
  bdlaws.minlaw.gov.bd. Only facts are kept, no law text. That project's "status" field is not
  used because it marks laws in force, such as the Penal Code, as repealed; repeal comes from the
  notice bdlaws itself prints on a repealed law's page. Section lists that look incomplete are
  dropped, and those laws are reported as "not checked" rather than risk a false error. See [NOTICE](NOTICE).
- **Live checks** (`--online`, `update-index`) read the law's page and the volume lists on
  bdlaws.minlaw.gov.bd, once every 1.5 seconds at most, and cache pages for a week in
  `~/.cache/bdcite` (or `$BDCITE_CACHE`).
- **Law reports:** [reporters.json](src/bdcite/data/reporters.json). DLR began in 1949 with one
  volume a year (volumes 1 to 61 cover 1949 to 2009, per [CLC's list of Bangladesh law
  journals](https://clcbd.org/directory/category/74.html) and
  [Banglapedia](https://en.banglapedia.org/index.php/Dhaka_Law_Reports)). SCOB volume years come
  from the [Supreme Court's bulletin files](https://www.supremecourt.gov.bd/resources/bulletin/1_SCOB_2015.pdf).
  The start years of BLD (1981), BLC (1996), BLT (1993), MLR (1996) and ADC (2004) come from CLC's
  list; "one volume a year" for them is an assumption, so they only produce warnings.

## Limits

- **It does not read judgments.** Case law sits on paid services (CLC, BDLex) or in print. The tool
  can prove a case citation impossible, never that a case exists or says what the draft claims.
  A lawyer must read every authority before filing.
- **The index has a date.** A law passed after the snapshot shows as "not found". Use `--online`,
  or run `bdcite update-index`, which adds new titles and repeal marks from bdlaws.
- **A repealed law is a warning, not an error**, because it is still the right law for events that
  happened while it was in force.
- **Sub-sections are not checked.** `section 25(2)` is checked as section 25.
- **Rules and regulations made under Acts** (বিধিমালা, SROs) are not in the index.
- Names are found by pattern. Unusual wording can be missed, and a section number with no law
  nearby is reported as "not checked".

## Develop

```bash
pip install -e ".[test]"
pytest
python tools/sync_skill.py                     # after changing src/bdcite, refresh the skill copy
python tools/build_index.py path/to/laws.sqlite  # rebuild the bundled index from a new snapshot
```

Contributions are welcome, especially more aliases (abbreviations and English names for Bangla
laws) and confirmed law report volume years.

**Claude Code users:** `.claude/` folders are blocked by `.gitignore` and a CI check fails if one is
committed. Keep your Claude settings local.

## License

MIT for the code ([LICENSE](LICENSE)). The bundled law index is derived from Apache-2.0 data; see [NOTICE](NOTICE).

This tool helps you check citations. It is not legal advice and does not replace reading the law.
