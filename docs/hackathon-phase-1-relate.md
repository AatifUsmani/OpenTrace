# Hackathon Phase 1: repository, export inventory, and Relate proof

**Status:** Phase 1 inspection and Relate spike completed locally; the private export remains ignored and untracked.

## Repository baseline

- Existing work contains a Python package, locked `uv` environment, pytest/Ruff checks, configuration/CLI stubs, synthetic fixtures, and project documentation.
- There is no functional web app yet; `frontend/README.md` is a placeholder.
- The package is Python 3.12+ and Node/npm are available locally. Relate is now pinned as `relate-db==1.6.0` and imported in Python as `relate`.

## Local export inventory

The selected local directory is accessible in the workspace; no individual folders need to be resent. It contains approximately 17,023 files total, including 2,209 JSON files and 9 archive-like files. Total size is approximately 7.7 GiB. Git tracks zero files from this private directory, and `data/private/` is ignored.

The local inventory script inspected 2,207 JSON files below its 128 MiB per-file limit. It found two larger JSON files (about 231 MB each) and skipped them without parsing. No other JSON file was unreadable or malformed. The inventory includes two substantially parallel export trees plus the separately placed `ads_viewed.json` candidate. The report uses export/file aliases and includes only approved schema keys and JSON value types; it never includes record values. It remains at the ignored path `.opentrace-fixtures/phase1-structural-inventory.json` and should not be committed.

Observed category families include advertising records, follower/following data, comments, likes, saved items, story interactions, and many other account/activity categories. Ads/activity formats are not uniform: some files are arrays with records using `timestamp`, `media`, and `label_values`; other families have object roots or different structures such as `relationships_following`, `string_list_data`, `media_list_data`, and `string_map_data`. This supports choosing a small number of families for the hackathon rather than trying to normalize every JSON file.

The inventory is structural discovery, not semantic interpretation or support validation. It does not show that every account/export version has the same layout. The two oversized files need an explicit decision before any future inspection; do not simply raise the limit because they exist.

## Official export route checked

Checked 2026-12-09. Instagram's official Help Center says an export to a device is requested through Accounts Center / Meta Account settings: **Your information and permissions → Export your information → Create export**, select the profile, choose export-to-device, then customize information categories, date range, format, notification email, and media quality before starting. The Help Center notes that media choices affect archive size and that a prepared download is available for a limited period.

Reference: [Instagram Help Center — Review and export a copy of your Instagram information](https://help.instagram.com/181231772500920). UI wording may change as Meta updates Accounts Center.

## Relate API verification

Package identity and current API were checked against [PyPI `relate-db`](https://pypi.org/project/relate-db/) and the [official Relate Python library reference](https://github.com/relatedb/relate/blob/main/docs/reference/python-library.md), with the detailed [Python API specification](https://github.com/relatedb/relate/blob/main/docs/api/python/spec.md).

Verified API used in the spike:

- Distribution: `relate-db==1.6.0`; import: `import relate`.
- Persistent store: `relate.connect(path)` opens a directory-backed store.
- Cypher: `connection.execute(query, parameter_dict)`; values are bound as `$name`, not interpolated into query text.
- Results: `cursor.fetchall()` yields mapping-like rows.
- Lifecycle: `connection.close()` closes/checkpoints a persistent store; reopening the same path allows a subsequent query.

`scripts/relate_persistence_spike.py` creates synthetic Person → Activity → Content → Topic nodes/edges, closes the store, reopens it, and retrieves the end-to-end path with a parameterized Cypher query. It passes against Relate 1.6.0. The spike uses a temporary directory, verifies exact output, then removes the store. A pytest integration test repeats the proof using `tmp_path`.

This confirms the basic API and persistence needed for a first vertical slice. It does not yet verify all constraints, error behavior, batching/performance, web-server threading/connection ownership, or hackathon graph idempotency.

## Chosen next source candidates

The inventory supports these candidates for a focused demo:

1. `ads_viewed.json` — already described in source notes and a direct bridge to the ad-profile use case. Its schema has an observed sample, but parsing and semantics still need synthetic tests.
2. Saved-item activity — appears to have a large array-based source in the activity tree, suitable for activity → content → topic/evidence exploration if the observed fields justify that model.
3. Comments **or** likes — both are present; comments are sensitive text and the largest files may require extra care, while likes data has an oversized JSON file. Do not ingest DMs or contacts for this demo.

Treat these as candidates, not final support commitments. Review the anonymized structural report and existing redacted schema notes before coding. Repeated export trees may share file structures but must not be assumed byte-identical or treated as separate user entities without deciding which export to import.

## Reproduction

Run from the repository root:

```sh
uv sync --locked
uv run --locked python scripts/inspect_export_structure.py data/private
uv run --locked python scripts/relate_persistence_spike.py
uv run --locked pytest
uv run --locked ruff check .
uv run --locked ruff format --check .
```

The inventory command reads local JSON to inspect structure, but its output omits values. It is intended for local use only. Never commit the export or the generated inventory report.

## Decisions and limitations

- JSON is the content format of the first importer. A ZIP archive, if supported in a later increment, is just a container for selecting JSON members; it does not require decoding media files.
- Start with one loose JSON file for adapter tests. Folder selection can later discover multiple supported files and process each independently. Do not create a Python module per source file unless complexity warrants it.
- Keep the graph small and evidence-driven. Do not infer sensitive traits or why a particular ad was delivered.
- No LLM is needed for Phase 1. Deterministic Relate queries and analytics are the initial product foundation.
- The Relate spike uses synthetic data only. No private export value was submitted to Relate, printed, or committed.
