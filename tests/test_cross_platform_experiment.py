import json
from pathlib import Path

from experiments.cross_platform import run


def test_generator_keeps_truth_out_of_public_export_files(tmp_path: Path) -> None:
    run.generate(tmp_path, count=80, seed=7)

    records = run.load_public(tmp_path)
    truth = json.loads((tmp_path / "ground_truth.json").read_text(encoding="utf-8"))
    public_ids = {record["record_id"] for record in records}

    assert len(records) > 80  # Includes intentional duplicate/no-op probes.
    assert {record["platform"] for record in records} == set(run.PLATFORMS)
    assert set(truth["record_labels"]) == public_ids
    assert all(record["synthetic"] is True for record in records)
    assert all("theme" not in record and "truth" not in record for record in records)
    assert all(
        "record_labels" not in json.loads((tmp_path / f"{platform}.json").read_text())
        for platform in run.PLATFORMS
    )


def test_baselines_only_use_public_record_fields(tmp_path: Path) -> None:
    run.generate(tmp_path, count=300, seed=9)
    records = run.load_public(tmp_path)
    public_ids = {record["record_id"] for record in records}

    for finding in run.deterministic(records) + run.semantic(records):
        assert set(finding["evidence_ids"]) <= public_ids
        assert finding["platforms"]
        assert finding["date_range"]
        assert finding["evidence_type"]


def test_size_sets_are_nested_and_platform_stratified(tmp_path: Path) -> None:
    dataset_root = tmp_path / "datasets"
    run.prepare_datasets(dataset_root)
    records = {
        size: run.load_public(dataset_root / size)
        for size in ("small", "medium", "large")
    }
    ids = {size: {record["record_id"] for record in items} for size, items in records.items()}

    assert len(records["small"]) == 51
    assert len(records["medium"]) == 303
    assert len(records["large"]) == 1818
    assert ids["small"] - {rid for rid in ids["small"] if rid.startswith("sub-")} <= ids["medium"]
    assert ids["medium"] - {rid for rid in ids["medium"] if rid.startswith("sub-")} <= ids["large"]
    for size_records in records.values():
        platform_counts = {p: sum(r["platform"] == p for r in size_records) for p in run.PLATFORMS}
        assert min(platform_counts.values()) > 0
        spread = max(platform_counts.values()) - min(platform_counts.values())
        assert spread < len(size_records) // 2
