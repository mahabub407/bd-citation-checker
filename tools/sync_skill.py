#!/usr/bin/env python3
"""Copy the library into the skill folder and, optionally, build the skill zip.

The skill ships its own copy of ``bdcite`` (code and data) so it works when uploaded
on its own. Run this after changing anything in ``src/bdcite``:

    python tools/sync_skill.py          # refresh the copy
    python tools/sync_skill.py --zip    # also write dist/bd-citation-checker-skill.zip

A test fails if the copy and the source drift apart.
"""

import argparse
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "src" / "bdcite"
SKILL = ROOT / "skills" / "bd-citation-checker"
COPY = SKILL / "scripts" / "bdcite"


def files(base: Path) -> list[Path]:
    return sorted(p.relative_to(base) for p in base.rglob("*")
                  if p.is_file() and "__pycache__" not in p.parts and p.suffix in (".py", ".json", ".gz"))


def sync() -> None:
    if COPY.exists():
        shutil.rmtree(COPY)
    for rel in files(SOURCE):
        (COPY / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SOURCE / rel, COPY / rel)


def build_zip() -> Path:
    out = ROOT / "dist" / "bd-citation-checker-skill.zip"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(SKILL.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                archive.write(path, Path(SKILL.name) / path.relative_to(SKILL))
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--zip", action="store_true", help="also build the skill zip")
    args = parser.parse_args()
    sync()
    print(f"copied {SOURCE.relative_to(ROOT)} -> {COPY.relative_to(ROOT)}")
    if args.zip:
        print(f"wrote {build_zip().relative_to(ROOT)}")
