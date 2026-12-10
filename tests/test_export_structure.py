"""Synthetic tests for the value-free local export inventory helper."""

import json
from pathlib import Path

from scripts.inspect_export_structure import build_inventory


def test_inventory_reports_structure_without_values_or_account_paths(tmp_path: Path) -> None:
    """The report retains schema clues but anonymizes paths and field names."""
    export = tmp_path / "instagram-private-account-token"
    category = export / "your_instagram_activity" / "saved"
    category.mkdir(parents=True)
    source = category / "saved_items.json"
    source.write_text(
        json.dumps(
            [
                {
                    "timestamp": 123,
                    "label_values": [{"label": "Synthetic label", "value": "secret payload"}],
                    "private-account-key": "secret key value",
                }
            ]
        ),
        encoding="utf-8",
    )

    report = build_inventory(tmp_path, max_file_bytes=1024)
    rendered = json.dumps(report)
    file_report = report["files"][0]

    assert report["summary"]["files_inspected"] == 1
    assert "instagram-private-account-token" not in rendered
    assert "saved_items.json" not in rendered
    assert "secret payload" not in rendered
    assert "secret key value" not in rendered
    assert file_report["top_level_type"] == "array"
    assert file_report["array_length"] == 1
    assert "<other-key>" in rendered
    assert "your_instagram_activity/saved" in rendered


def test_inventory_marks_invalid_json_without_echoing_parser_message(tmp_path: Path) -> None:
    """Malformed input gets a generic status without leaking any file contents."""
    (tmp_path / "broken.json").write_text("personal value that is not JSON", encoding="utf-8")

    report = build_inventory(tmp_path, max_file_bytes=1024)

    assert report["files"][0]["status"] == "invalid_json"
    assert "personal value" not in json.dumps(report)


def test_inventory_skips_files_over_configured_limit(tmp_path: Path) -> None:
    """A configured bound prevents large files from being loaded by inspection."""
    (tmp_path / "large.json").write_text('[{"timestamp": 123}]', encoding="utf-8")

    report = build_inventory(tmp_path, max_file_bytes=2)

    assert report["files"][0]["status"] == "skipped_size_limit"
    assert "top_level_type" not in report["files"][0]
