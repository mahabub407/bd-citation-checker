from bdcite.checker import Checker
from bdcite.online import parse_act_page


def _levels(report):
    return [(f.level, f.citation) for f in report.findings]


def test_english_draft(index, fixture_text):
    r = Checker(index=index, this_year=2026).check(fixture_text("draft_en.txt"))
    msgs = {(f.level, f.message) for f in r.findings}
    text = "\n".join(f"{f.level} {f.citation} {f.message}" for f in r.findings)
    assert "error section 999 of the Penal Code Section 999 does not exist in The Penal Code, 1860 (it has sections 1 to 511)." in text
    # an English name the index doesn't know, from after 1987 (when laws went Bangla): a warning, not an error
    assert any(lv == "warning" and "Bangladesh Artificial Intelligence Act, 2024" in m and "Bangla title" in m for lv, m in msgs)
    assert any(lv == "error" and "the index has no Evidence Act, 1873. The law of that name is from 1872: The Evidence Act, 1872." in m for lv, m in msgs)
    assert any(lv == "warning" and "has been repealed by সাইবার নিরাপত্তা আইন, ২০২৩" in m for lv, m in msgs)
    assert any(lv == "error" and "2033" in m for lv, m in msgs)  # 85 DLR
    assert any(lv == "ok" and m.startswith("Articles 31, 32 and 35 exist") for lv, m in msgs)
    assert any(lv == "ok" and "Section 497 exists in The Code of Criminal Procedure" in m for lv, m in msgs)
    assert r.count("manual") >= 2  # real-looking case citations still go on the look-up list
    assert not r.ok


def test_bangla_draft(index, fixture_text):
    r = Checker(index=index, this_year=2026).check(fixture_text("draft_bn.txt"))
    by_level = {}
    for f in r.findings:
        by_level.setdefault(f.level, []).append(f.message)
    assert any("Sections 302 and 34 exist in The Penal Code" in m for m in by_level["ok"])
    assert any("Section 54 exists in The Code of Criminal Procedure" in m for m in by_level["ok"])
    assert any("Article 35 exists in The Constitution" in m for m in by_level["ok"])
    assert any("Section 999 does not exist in The Evidence Act" in m for m in by_level["error"])
    assert any("repealed" in m for m in by_level["warning"])
    assert by_level["manual"]


def test_clean_draft_passes(index):
    r = Checker(index=index).check("Bail is sought under section 497 of the Code of Criminal Procedure, 1898.")
    assert r.ok and r.count("ok") == 1 and r.count("warning") == 0


def test_this_act_is_not_reported(index):
    r = Checker(index=index).check("Section 5 of this Act applies.")
    assert r.findings == []


def test_ambiguous_name_asks_for_the_year(index):
    r = Checker(index=index).check("section 3 of the Copyright Act")
    assert any("More than one law has this name" in f.message for f in r.findings)


def test_made_up_name_close_to_a_real_one(index):
    r = Checker(index=index).check("section 25 of the Digital Securty Act, 2018")
    f = [f for f in r.findings if f.level == "error"][0]
    assert "Did you mean" in f.message and "Digital Security Act" in f.message


def test_bare_unknown_act_needs_a_year_to_be_reported(index):
    assert Checker(index=index).check("The Moon Landing Act applies.").findings == []
    r = Checker(index=index).check("The Moon Landing Act, 1950 applies.")
    assert r.count("error") == 1
    r = Checker(index=index).check("The Moon Landing Act, 2021 applies.")
    assert r.count("warning") == 1


def test_amending_laws_are_only_warnings(index):
    r = Checker(index=index).check("section 2 of the Muslim Family Laws (Amendment) Ordinance, 1982")
    assert [f.level for f in r.findings] == ["warning"]
    assert "Amending" in r.findings[0].message


def test_bangla_names_with_and_inside(index):
    r = Checker(index=index).check("তথ্য ও যোগাযোগ প্রযুক্তি আইন, ২০০৬ এর ৫৭ ধারা এবং নারী ও শিশু নির্যাতন দমন আইন, ২০০০ এর ৯ ধারা")
    laws = [f.law for f in r.findings]
    assert any(l and "তথ্য ও যোগাযোগ প্রযুক্তি আইন" in l for l in laws)
    assert any(l and "নারী ও শিশু নির্যাতন দমন আইন" in l for l in laws)
    assert any("Section 57 is not in the current text" in f.message for f in r.findings)  # repealed in 2018


def test_schedule_entries_are_not_checked(index):
    r = Checker(index=index).check("article 183 of the First Schedule to the Limitation Act, 1908")
    assert r.count("error") == 0 and r.count("unchecked") == 1


class FakeOnline:
    def __init__(self, pages=None, fail=False):
        self.pages = pages or {}
        self.fail = fail
        self.calls = []

    def act(self, act_id):
        self.calls.append(act_id)
        if self.fail:
            raise ConnectionError("offline")
        return parse_act_page(self.pages[act_id], act_id)


def test_online_overrides_sections_and_repeal(index, fixture_text):
    online = FakeOnline({11: fixture_text("act-11.html"), 1261: fixture_text("act-1261.html")})
    r = Checker(index=index, online=online).check(
        "section 302 and section 303 of the Penal Code; ডিজিটাল নিরাপত্তা আইন, ২০১৮ এর ২৫ ধারা"
    )
    assert online.calls.count(11) == 1  # each act is fetched once
    msgs = [(f.level, f.message) for f in r.findings]
    # the fixture page only lists a few sections, so 303 is reported missing: the live list wins
    assert any(lv == "error" and "Section 303 is not in the current text of The Penal Code" in m for lv, m in msgs)
    assert any(lv == "warning" and "সাইবার নিরাপত্তা আইন, ২০২৩ (২০২৩ সনের ৩৯ নং আইন)" in m for lv, m in msgs)
    assert r.online


def test_online_failure_falls_back(index):
    r = Checker(index=index, online=FakeOnline(fail=True)).check("section 302 of the Penal Code")
    assert r.count("ok") == 1
    assert r.notes and "bundled index" in r.notes[0]


def test_order_uses_article_and_partial_lists_are_not_trusted(index):
    r = Checker(index=index).check("Article 7 of the Bangladesh Bank Order, 1972")
    assert [f.level for f in r.findings] == ["unchecked"]
    assert "article list" in r.findings[0].message


def test_wrong_year_lists_the_real_years(index):
    r = Checker(index=index).check("section 3 of the Copyright Act, 2010")
    # "Copyright Act" is an English name for Bangla-titled laws, so an unknown year is a warning
    assert "2000, 2023" in r.findings[0].message and r.findings[0].level == "warning"
    r = Checker(index=index).check("section 302 of the Penal Code, 1862")
    assert [f.level for f in r.findings] == ["error"]  # unique English title: the year is simply wrong


def test_plural_and_singular_names_match(index):
    assert index.find("Trust Act", 1882).act is not None
    assert index.find("Guardian and Wards Act", 1890).act.id == 64
    assert index.find("Banker's Books Evidence Act", 1891).act.id == 67
