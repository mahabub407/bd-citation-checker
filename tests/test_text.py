import zipfile

from bdcite.text import norm_section, read_document, roman_to_int, title_key, to_ascii_digits, year_of


def test_bangla_digits():
    assert to_ascii_digits("দণ্ডবিধির ৩০২ ধারা") == "দণ্ডবিধির 302 ধারা"
    assert len(to_ascii_digits("৩০২")) == 3  # same length keeps positions valid


def test_roman_numerals():
    assert roman_to_int("XLV") == 45
    assert roman_to_int("v") == 5
    assert roman_to_int("৪৬") == 46
    assert roman_to_int("IIII") is None
    assert roman_to_int("abc") is None


def test_section_numbers():
    assert norm_section("৩০২ক") == "302A"
    assert norm_section(" 304a ") == "304A"
    assert norm_section("54(1)(a)") == "54"


def test_title_key_english():
    assert title_key("The Penal Code, 1860") == "penal code"
    assert title_key("1 The Penal Code, 1860") == "penal code"
    assert title_key("Penal Code (XLV of 1860)") == "penal code"
    assert title_key("The Bankers' Book Evidence Act, 1891") == "banker book evidence act"
    assert title_key("The Bangladesh Bank Order, 1972 (President's Order)") == "bangladesh bank order"


def test_title_key_bangla_spelling_and_case_endings():
    assert title_key("দন্ডবিধির") == title_key("দণ্ডবিধি")
    assert title_key("ফৌজদারী কার্যবিধির") == title_key("ফৌজদারি কার্যবিধি")
    assert title_key("ডিজিটাল নিরাপত্তা আইনের") == title_key("ডিজিটাল নিরাপত্তা আইন, ২০১৮")
    # both ways of writing য় give the same key
    assert title_key("আয়কর আইন") == title_key("আয\u09bcকর আইন")


def test_year_of():
    assert year_of("আইন, ২০১৮") == 2018
    assert year_of("Penal Code") is None


def test_read_docx(tmp_path):
    p = tmp_path / "d.docx"
    body = ('<w:document xmlns:w="w"><w:body><w:p><w:r><w:t>Section 302 of the Penal Code</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>দণ্ডবিধির ৩০২ ধারা &amp; more</w:t></w:r></w:p></w:body></w:document>')
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", body)
    text = read_document(p)
    assert "Section 302 of the Penal Code" in text
    assert "দণ্ডবিধির ৩০২ ধারা & more" in text
    assert text.count("\n") >= 2
