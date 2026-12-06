"""CLI behavior tests; no command accesses an export or external service."""

import pytest

from opentrace.cli import main


def test_help_lists_phase_one_commands(capsys) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--help"])

    assert exc_info.value.code == 0
    output = capsys.readouterr().out
    assert "inspect" in output
    assert "import" in output
    assert "summary" in output


def test_import_stub_does_not_open_source_file(capsys, tmp_path) -> None:
    source = tmp_path / "not-opened.json"
    source.write_text("synthetic sentinel", encoding="utf-8")

    exit_code = main(["import", str(source)])

    assert exit_code == 2
    assert source.read_text(encoding="utf-8") == "synthetic sentinel"
    assert "source file was not opened" in capsys.readouterr().out


def test_summary_stub_does_not_open_database(capsys) -> None:
    assert main(["summary"]) == 2
    assert "no database was opened" in capsys.readouterr().out


def test_inspect_reports_paths_without_creating_them(monkeypatch, capsys, tmp_path) -> None:
    data_dir = tmp_path / "does-not-exist"
    monkeypatch.setenv("OPENTRACE_DATA_DIR", str(data_dir))
    monkeypatch.delenv("OPENTRACE_DB_PATH", raising=False)

    assert main(["inspect"]) == 0
    output = capsys.readouterr().out
    assert str(data_dir / "opentrace.sqlite3") in output
    assert "No files or directories were created." in output
    assert not data_dir.exists()
