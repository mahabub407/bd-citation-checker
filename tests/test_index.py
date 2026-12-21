def test_index_size(index):
    assert len(index.acts) > 1500
    assert index.snapshot


def test_find_by_title(index):
    m = index.find("The Penal Code", 1860)
    assert m.act.id == 11 and m.year_mismatch is None


def test_find_by_abbreviation(index):
    assert index.find("CrPC").act.id == 75
    assert index.find("Cr.P.C.").act.id == 75
    assert index.find("CPC").act.id == 86
    assert index.find("NI Act").act.id == 46


def test_find_bangla(index):
    assert index.find("দণ্ডবিধির").act.id == 11
    assert index.find("দন্ডবিধি").act.id == 11
    assert index.find("ফৌজদারী কার্যবিধির").act.id == 75
    assert index.find("ডিজিটাল নিরাপত্তা আইনের").act.id == 1261
    assert index.find("সংবিধানের").act.id == 367


def test_english_name_for_bangla_title(index):
    m = index.find("Digital Security Act", 2018)
    assert m.act.id == 1261
    assert index.display(m.act).startswith("Digital Security Act, 2018")


def test_wrong_year(index):
    m = index.find("Penal Code", 1862)
    assert m.act.id == 11 and m.year_mismatch == 1860


def test_same_name_different_years(index):
    assert index.find("Cyber Security Act", 2023).act.id == 1457
    assert index.find("Copyright Act", 2000).act.id == 846
    assert index.find("Copyright Act", 2023).act.id == 1452
    m = index.find("Copyright Act")
    assert m.act.id == 1452 and 2000 in m.other_years  # prefers the law in force


def test_act_number_mismatch(index):
    assert index.find("Penal Code", 1860, "XLV").number_mismatch is None
    assert index.find("Penal Code", 1860, "XL").number_mismatch == "XLV"


def test_suffix_match(index):
    m = index.find("Rahim under the Penal Code")
    assert m.act.id == 11 and m.how == "suffix"


def test_not_found_with_suggestion(index):
    m = index.find("Digital Securty Act", 2018)
    assert m.act is None
    assert any("Digital Security Act" in s for s in m.suggestions)
    assert index.find("Bangladesh Artificial Intelligence Act", 2024).act is None


def test_sections(index):
    pc = index.get(11)
    assert pc.has_section("302") and pc.has_section("304A")
    assert pc.has_section("999") is False
    assert "18" in pc.omitted
    assert index.get(367).unit == "article"


def test_repealed_marks(index):
    assert index.get(1261).repealed  # Digital Security Act, 2018
    assert index.get(672).repealed  # Income-tax Ordinance, 1984
    assert not index.get(11).repealed  # Penal Code
    assert not index.get(26).repealed  # Contract Act


def test_updated_index_overrides(tmp_path, monkeypatch):
    import json

    from bdcite.index import ActIndex

    monkeypatch.setenv("BDCITE_CACHE", str(tmp_path))
    (tmp_path / "index.json").write_text(json.dumps({"fetched": "2027-01-01", "acts": [
        {"id": 11, "title": "The Penal Code, 1860", "year": 1860, "repealed": False},
        {"id": 99999, "title": "The Example Act, 2027", "year": 2027, "repealed": False},
    ]}), encoding="utf-8")
    ix = ActIndex.load()
    assert ix.source == "bdlaws (updated)" and ix.snapshot == "2027-01-01"
    assert ix.find("Example Act", 2027).act.id == 99999
    assert ix.get(11).has_section("302")  # sections kept from the bundled index
