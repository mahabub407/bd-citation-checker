"""Use the checker from Python, for example on the answer an AI model just wrote."""
from bdcite import check_text

answer = """Under section 302 of the Penal Code, 1860 murder is punishable with death.
See also section 999 of the Penal Code and Karim v. State 85 DLR (AD) 12."""

report = check_text(answer)          # check_text(answer, online=True) asks bdlaws.minlaw.gov.bd too
for f in report.findings:
    print(f"{f.level:8} line {f.line}: {f.citation}: {f.message}")

if not report.ok:
    print("Don't use this answer as it is: it cites something that doesn't exist.")
