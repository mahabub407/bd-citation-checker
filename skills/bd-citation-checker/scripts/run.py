#!/usr/bin/env python3
"""Run the Bangladesh citation checker from the skill folder, with no install needed.

    python3 scripts/run.py check draft.docx
    python3 scripts/run.py check draft.txt --format markdown --problems-only
    python3 scripts/run.py lookup "Penal Code" 302 304A
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bdcite.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
