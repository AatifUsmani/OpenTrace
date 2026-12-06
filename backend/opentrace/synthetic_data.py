"""Generate synthetic-only inputs for importer tests and local demos."""

import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


SYNTHETIC_RECORD = {
    "timestamp": 1_700_000_000,
    "media": [],
    "label_values": [
        {"label": "Synthetic label", "value": "synthetic value"},
        {"label": "Synthetic URL", "value": "https://example.invalid/item"},
    ],
}


def generate_fixtures(output_dir: Path) -> list[Path]:
    """Five synthetic fixture classes in an explicit output directory.

    This generator never reads source exports. Existing files with the generated names
    are overwritten, so callers should use a dedicated temporary or ignored directory.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    generated: list[Path] = []

    payloads = {
        "normal.json": [SYNTHETIC_RECORD],
        "duplicate.json": [SYNTHETIC_RECORD, SYNTHETIC_RECORD],
        "missing_field.json": [{"media": [], "label_values": []}],
    }
    for filename, payload in payloads.items():
        path = output_dir / filename
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        generated.append(path)

    malformed_path = output_dir / "malformed.json"
    malformed_path.write_text('{"records": [}\n', encoding="utf-8")
    generated.append(malformed_path)

    hostile_path = output_dir / "hostile_archive.zip"
    with ZipFile(hostile_path, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("../outside.txt", "synthetic traversal probe")
        archive.writestr("safe/record.json", json.dumps([SYNTHETIC_RECORD]))
    generated.append(hostile_path)

    return generated
