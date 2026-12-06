"""Synthetic inputs exercise representative malformed and hostile cases."""

import json
from pathlib import Path
from zipfile import ZipFile

from opentrace.synthetic_data import generate_fixtures


def test_generator_writes_five_fixture_classes(tmp_path: Path) -> None:
    generated = generate_fixtures(tmp_path / "generated")

    assert {path.name for path in generated} == {
        "normal.json",
        "duplicate.json",
        "malformed.json",
        "missing_field.json",
        "hostile_archive.zip",
    }
    assert json.loads((tmp_path / "generated" / "normal.json").read_text())
    duplicates = json.loads((tmp_path / "generated" / "duplicate.json").read_text())
    assert duplicates[0] == duplicates[1]
    assert json.loads((tmp_path / "generated" / "missing_field.json").read_text()) == [
        {"media": [], "label_values": []}
    ]
    assert (tmp_path / "generated" / "malformed.json").read_text() == '{"records": [}\n'

    with ZipFile(tmp_path / "generated" / "hostile_archive.zip") as archive:
        assert "../outside.txt" in archive.namelist()
