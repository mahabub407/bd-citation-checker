"""Checks that the Claude skill in skills/bd-citation-checker is valid and current."""

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "bd-citation-checker"


def frontmatter():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    assert match, "SKILL.md must start with YAML frontmatter"
    fields = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields


def test_skill_frontmatter_is_valid():
    fields = frontmatter()
    assert re.fullmatch(r"[a-z0-9-]{1,64}", fields["name"])
    assert fields["name"] == SKILL.name
    assert 0 < len(fields["description"]) <= 1024
    assert "<" not in fields["description"] and ">" not in fields["description"]


def test_skill_copy_matches_library():
    source = ROOT / "src" / "bdcite"
    copy = SKILL / "scripts" / "bdcite"

    def listing(base):
        return sorted(str(p.relative_to(base)) for p in base.rglob("*")
                      if p.is_file() and "__pycache__" not in p.parts)

    assert listing(source) == listing(copy), "run tools/sync_skill.py"
    for name in listing(source):
        assert (source / name).read_bytes() == (copy / name).read_bytes(), f"{name} differs; run tools/sync_skill.py"


def test_skill_script_runs_without_install(tmp_path):
    sample = tmp_path / "draft.txt"
    sample.write_text("দণ্ডবিধির ৩০২ ধারা এবং section 999 of the Penal Code", encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-I", str(SKILL / "scripts" / "run.py"), "check", str(sample), "-f", "json"],
        capture_output=True, text=True, encoding="utf-8", cwd=tmp_path, env={**os.environ, "BDCITE_CACHE": str(tmp_path / "c")},
    )
    assert done.returncode == 1, done.stderr
    assert '"error": 1' in done.stdout and '"ok": 1' in done.stdout


def test_no_claude_folder_anywhere():
    assert not any(p.name == ".claude" for p in ROOT.rglob(".claude"))
