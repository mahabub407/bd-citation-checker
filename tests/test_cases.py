from bdcite.cases import check_case, free_link, implied_years
from bdcite.extract import extract


def _check(s, year=2026):
    c = extract(s).cases[0]
    return c, [(p.level, p.message) for p in check_case(c, this_year=year)]


def test_good_dlr():
    _, probs = _check("(2004) 56 DLR (AD) 1")
    assert probs == []


def test_dlr_volume_from_the_future():
    _, probs = _check("85 DLR (AD) 12")
    assert probs[0][0] == "error" and "2033" in probs[0][1]


def test_dlr_volume_year_mismatch():
    _, probs = _check("(1990) 56 DLR (AD) 1")
    assert probs[0][0] == "error" and "2004" in probs[0][1]
    _, probs = _check("(2003) 56 DLR (AD) 1")
    assert probs[0][0] == "warning"  # one year off is common (decision year vs volume year)


def test_appellate_division_before_1972():
    _, probs = _check("12 DLR (AD) 5")
    assert any(lv == "error" and "1972" in msg for lv, msg in probs)
    _, probs = _check("12 DLR (SC) 5")
    assert probs == []


def test_unconfirmed_reporters_only_warn():
    _, probs = _check("90 BLD (AD) 5")
    assert probs and all(lv == "warning" for lv, _ in probs)


def test_scob_table_and_free_link():
    c, probs = _check("16 SCOB [2022] AD 45")
    assert probs == []
    assert free_link(c) == "https://www.supremecourt.gov.bd/resources/bulletin/16_SCOB_2022.pdf"
    _, probs = _check("16 SCOB [2019] AD 45")
    assert probs[0][0] == "error"
    assert implied_years("SCOB", 6) == [2015, 2016]


def test_unknown_reporter_and_missing_parts():
    _, probs = _check("12 XYZ (AD) 34")
    assert probs[0][0] == "warning" and "XYZ" in probs[0][1]
    _, probs = _check("56 DLR 1")
    assert any("division" in msg for _, msg in probs)
    _, probs = _check("56 DLR (AD)")
    assert any("page" in msg for _, msg in probs)


def test_bad_division_label():
    _, probs = _check("56 DLR (XX) 1")
    assert any("division" in msg for _, msg in probs)


def test_year_before_report_started():
    _, probs = _check("(1975) 1 BLD (AD) 1")
    assert any("started in 1981" in msg for _, msg in probs)
