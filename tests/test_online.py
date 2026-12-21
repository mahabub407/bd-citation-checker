import io

import pytest

from bdcite import online
from bdcite.online import BdLaws, parse_act_page, parse_volume_page


def test_parse_english_act_page(fixture_text):
    live = parse_act_page(fixture_text("act-11.html"), 11)
    assert live.title == "The Penal Code, 1860"
    assert not live.repealed
    assert live.sections == ["1", "2", "18", "302", "304A", "511"]
    assert live.omitted == ["18"]


def test_parse_bangla_act_page(fixture_text):
    live = parse_act_page(fixture_text("act-1261.html"), 1261)
    assert live.title == "ডিজিটাল নিরাপত্তা আইন, ২০১৮"
    assert live.repealed and "সাইবার নিরাপত্তা আইন, ২০২৩" in live.repeal_note
    assert live.sections == ["1", "2", "3", "25", "62"]


def test_unreadable_layout_gives_no_sections():
    live = parse_act_page("<html><body>maintenance</body></html>", 5)
    assert live.sections is None and live.title == ""


def test_parse_volume_page(fixture_text):
    rows = parse_volume_page(fixture_text("volume-1.html"))
    assert [(r["id"], r["repealed"], r["year"]) for r in rows] == [(2, False, 1850), (5, True, 1851), (11, False, 1860)]


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_client_caches_and_falls_back_to_http(tmp_path, monkeypatch, fixture_text):
    calls = []

    def fake_urlopen(req, timeout=0):
        calls.append(req.full_url)
        if req.full_url.startswith("https://"):
            raise OSError("tls")
        return _Resp(fixture_text("act-11.html").encode("utf-8"))

    monkeypatch.setattr(online.urllib.request, "urlopen", fake_urlopen)
    client = BdLaws(cache=tmp_path, delay=0)
    assert client.act(11).title == "The Penal Code, 1860"
    assert calls == ["https://bdlaws.minlaw.gov.bd/act-11.html", "http://bdlaws.minlaw.gov.bd/act-11.html"]
    client.act(11)
    assert len(calls) == 2  # second time from the cache


def test_client_reports_connection_error(tmp_path, monkeypatch):
    def down(req, timeout=0):
        raise OSError("down")

    monkeypatch.setattr(online.urllib.request, "urlopen", down)
    with pytest.raises(ConnectionError):
        BdLaws(cache=tmp_path, delay=0).act(11)


def test_update_index(tmp_path, monkeypatch, fixture_text):
    monkeypatch.setenv("BDCITE_CACHE", str(tmp_path))
    page = fixture_text("volume-1.html").encode("utf-8")

    def fake_urlopen(req, timeout=0):
        if req.full_url.endswith("/volume-1.html"):
            return _Resp(page)
        return _Resp(b"<html></html>")

    monkeypatch.setattr(online.urllib.request, "urlopen", fake_urlopen)
    data = BdLaws(cache=tmp_path, delay=0, use_cache=False).update_index(max_volume=55)
    assert len(data["acts"]) == 3 and (tmp_path / "index.json").exists()
