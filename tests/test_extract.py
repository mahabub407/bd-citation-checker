from bdcite.extract import extract


def _statutes(text):
    return [(c.numbers, c.act.name if c.act else None, c.act.year if c.act else None) for c in extract(text).statutes]


def test_section_of_act():
    assert _statutes("charged under section 302 of the Penal Code, 1860.") == [(["302"], "Penal Code", 1860)]


def test_several_sections_and_slash():
    assert _statutes("sections 302/34 of the Penal Code") == [(["302", "34"], "Penal Code", None)]
    assert _statutes("sections 3, 4 and 5A of the Evidence Act, 1872") == [(["3", "4", "5A"], "Evidence Act", 1872)]


def test_read_with_chain():
    got = _statutes("section 302 read with section 34 of the Penal Code")
    assert [g[0] for g in got] == [["302"], ["34"]]
    assert all(g[1] == "Penal Code" for g in got)


def test_abbreviations_after_number():
    assert _statutes("bail under s. 497 CrPC") == [(["497"], "CrPC", None)]
    assert _statutes("u/s 302/34 PC") == [(["302", "34"], "PC", None)]
    assert _statutes("section 138 of the NI Act") == [(["138"], "NI Act", None)]


def test_act_before_section():
    assert _statutes("The Evidence Act, 1872, section 32 applies") == [(["32"], "The Evidence Act", 1872)]


def test_subsection_is_reduced_to_section():
    assert _statutes("sub-section (2) of section 25(2) of the Digital Security Act, 2018")[0][0] == ["25"]


def test_constitution_articles():
    got = _statutes("Articles 31, 32 and 35 of the Constitution")
    assert got[0][0] == ["31", "32", "35"] and "Constitution" in got[0][1]


def test_act_number_in_brackets():
    a = extract("the Penal Code, 1860 (Act No. XLV of 1860)").acts[0]
    assert a.number == "XLV" and a.year == 1860


def test_this_act_is_not_a_name():
    ex = extract("Nothing in this Act shall apply. The said Code applies.")
    assert ex.acts == []


def test_bangla_forms():
    got = _statutes("আসামিকে দণ্ডবিধির ৩০২/৩৪ ধারায় অভিযুক্ত করা হয়।")
    assert got == [(["302", "34"], "দণ্ডবিধির", None)]
    got = _statutes("ডিজিটাল নিরাপত্তা আইন, ২০১৮ এর ২৫ ধারা")
    assert got == [(["25"], "ডিজিটাল নিরাপত্তা আইন", 2018)]
    got = _statutes("সংবিধানের ১০২ অনুচ্ছেদ")
    assert got[0][0] == ["102"]
    got = _statutes("ধারা ৫৪, ফৌজদারি কার্যবিধি")
    assert got == [(["54"], "ফৌজদারি কার্যবিধি", None)]


def test_bangla_name_does_not_swallow_earlier_words():
    acts = extract("দণ্ডবিধির ৩০২ ধারা এবং সংবিধানের ১০২ অনুচ্ছেদ").acts
    assert [a.name for a in acts] == ["দণ্ডবিধির", "সংবিধানের"]


def test_positions_survive_bangla_digits():
    text = "দণ্ডবিধির ৩০২ ধারা"
    c = extract(text).statutes[0]
    assert text[c.start:c.end] == c.text == "৩০২ ধারা"


def test_section_without_law():
    c = extract("as stated in section 5 above").statutes[0]
    assert c.act is None


def test_case_formats():
    ex = extract("(2004) 56 DLR (AD) 1; 16 SCOB [2022] AD 45; 24 BLD (AD) 45; 9 BLC (HCD) 210; II ADC (2005) 1")
    got = [(c.volume, c.reporter, c.division, c.year, c.page) for c in ex.cases]
    assert got == [
        ("56", "DLR", "AD", 2004, 1),
        ("16", "SCOB", "AD", 2022, 45),
        ("24", "BLD", "AD", None, 45),
        ("9", "BLC", "HCD", None, 210),
        ("II", "ADC", None, 2005, 1),
    ]


def test_case_names():
    ex = extract("In State v. Abdul Karim (2004) 56 DLR (AD) 1, and Rahim vs. Bangladesh, 16 SCOB [2022] AD 45.")
    assert [c.case_name for c in ex.cases] == ["State v. Abdul Karim", "Rahim vs. Bangladesh"]


def test_unknown_reporter():
    c = extract("see 12 XYZ (AD) 34").cases[0]
    assert c.reporter == "XYZ" and not c.known_reporter


def test_bangla_digits_in_case():
    c = extract("৫৬ DLR (AD) ১ দ্রষ্টব্য").cases[0]
    assert (c.volume, c.page) == ("56", 1)


def test_case_name_does_not_take_a_law_name_in_front():
    c = extract("section 999 of the Penal Code and Karim v. State 85 DLR (AD) 12").cases[0]
    assert c.case_name == "Karim v. State"
