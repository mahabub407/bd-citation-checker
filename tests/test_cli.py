import json

from bdcite.cli import main

FIX = __import__("pathlib").Path(__file__).parent / "fixtures"


def test_check_exit_code_and_text(capsys):
    code = main(["check", str(FIX / "draft_en.txt"), "--problems-only"])
    out = capsys.readouterr().out
    assert code == 1
    assert "Section 999 does not exist" in out and "[ERROR]" in out
    assert "[OK   ]" not in out


def test_check_json(capsys):
    main(["check", str(FIX / "draft_bn.txt"), "-f", "json", "--fail-on", "never"])
    data = json.loads(capsys.readouterr().out)
    assert data["summary"]["error"] >= 1
    assert data["index"]["online"] is False
    assert all({"level", "citation", "message", "line"} <= set(f) for f in data["findings"])


def test_check_markdown_to_file(tmp_path):
    out = tmp_path / "report.md"
    code = main(["check", str(FIX / "draft_en.txt"), "-f", "markdown", "-o", str(out), "--fail-on", "never"])
    assert code == 0
    md = out.read_text(encoding="utf-8")
    assert md.startswith("# Citation check") and "## Errors" in md and "## Cases to look up by hand" in md


def test_clean_text_from_stdin(monkeypatch, capsys):
    import io

    monkeypatch.setattr("sys.stdin", io.StringIO("section 302 of the Penal Code"))
    assert main(["check", "-"]) == 0
    assert "0 error(s)" in capsys.readouterr().out


def test_fail_on_warning(tmp_path):
    p = tmp_path / "d.txt"
    p.write_text("section 25 of the Digital Security Act, 2018", encoding="utf-8")
    assert main(["check", str(p)]) == 0
    assert main(["check", str(p), "--fail-on", "warning"]) == 1


def test_lookup(capsys):
    assert main(["lookup", "দণ্ডবিধি", "302", "999", "18"]) == 0
    out = capsys.readouterr().out
    assert "The Penal Code, 1860" in out
    assert "section 302: exists" in out and "section 999: DOES NOT EXIST" in out and "section 18: omitted" in out
    assert main(["lookup", "Digital Securty Act"]) == 1
    assert "Did you mean" in capsys.readouterr().out


def test_missing_file(capsys):
    assert main(["check", "/no/such/file.txt"]) == 2
