import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def _isolated_cache(tmp_path, monkeypatch):
    # never read a cached index or pages from the developer's machine during tests
    monkeypatch.setenv("BDCITE_CACHE", str(tmp_path / "cache"))


@pytest.fixture(scope="session")
def index():
    from bdcite.index import ActIndex

    return ActIndex.load(prefer_cache=False)


@pytest.fixture
def fixture_text():
    def read(name):
        return (FIXTURES / name).read_text(encoding="utf-8")

    return read
