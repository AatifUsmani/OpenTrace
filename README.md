# OpenTrace Core

OpenTrace Core is a local-first foundation for importing and understanding data exports that an individual owns or is permitted to use.

The repository's original long-term architecture and the time-boxed Relate hackathon build are documented as separate tracks. The hackathon uses Relate for its graph source of truth; this does not silently replace the original SQLite decision. See [docs/hackathon-phase-1-relate.md](docs/hackathon-phase-1-relate.md) and [docs/adr/0001-sqlite-initial-storage.md](docs/adr/0001-sqlite-initial-storage.md).

The original long-term source scope is the Instagram advertising-information folder from an already unpacked export. Support is confirmed independently for each JSON file; `ads_viewed.json` is the first implementation candidate, not a claim that the other files share its schema or are already supported. See [docs/supported-sources.md](docs/supported-sources.md) for statuses and limitations. An export is not a complete account of everything a provider knows or holds.

## Privacy and safety

- Never commit real personal exports, derived private data, credentials, or screenshots containing private data.
- Core import is intended to make no app-initiated outbound network requests. Future local UI services are intended to bind to loopback by default.
- The original SQLite baseline does not provide automatic encryption; the hackathon's Relate store also has no encryption guarantee. Local storage is not a promise of at-rest encryption.

## Development setup

Prerequisites: Python 3.12 or newer and [uv](https://docs.astral.sh/uv/).

From the repository root, one command creates/synchronizes the virtual environment, installs the locked development dependencies, and installs the local CLI:

```sh
uv sync --locked
```

Run the same checks used by CI:

```sh
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked pytest
uv run --locked opentrace --help
```

After dependencies are cached, checks and CLI commands work offline with `uv run --offline --locked ...`. Tests use temporary local paths and synthetic data; they do not need a real export, a database server, or an external service.

## Local configuration and CLI

OpenTrace does not create its data directory or database merely by loading configuration or showing help. Defaults are under the current user's application-data directory. Override paths with `OPENTRACE_DATA_DIR` and `OPENTRACE_DB_PATH`:

```sh
OPENTRACE_DATA_DIR="$HOME/opentrace-local" uv run --locked opentrace inspect
OPENTRACE_DB_PATH="$HOME/opentrace-local/custom.sqlite3" uv run --locked opentrace inspect
```

The `inspect` command reports configured paths and whether they exist. `import` and `summary` are intentionally honest stubs: import does not open its input, and summary does not open a database until those features are implemented.

## Synthetic fixture generator

Generate five synthetic input classes (normal, duplicate, malformed JSON, missing field, and a hostile ZIP path entry) in an ignored output directory:

```sh
uv run --locked python scripts/generate_synthetic_fixtures.py --output-dir .opentrace-fixtures
```

The generated files contain only synthetic values. Never direct the generator at a directory containing personal exports; the generator overwrites files with its own fixed fixture names.

## Hackathon Phase 1: local inventory and Relate proof

Create a value-free structural inventory locally. The script prints only aggregate counts; the ignored report replaces export roots and filenames with aliases, reports JSON shape and field names/types, and never records field values. Files larger than 128 MiB are skipped by default.

```sh
uv run --locked python scripts/inspect_export_structure.py data/private
```

Review `.opentrace-fixtures/phase1-structural-inventory.json` locally. Do not commit or paste it without checking that the structural metadata is safe to share. Override the input root and size limit when needed; the report can also be written to a chosen local path with `--output`.

Verify Relate with an invented graph and temporary persistent store:

```sh
uv run --locked python scripts/relate_persistence_spike.py
```

The spike creates a graph, closes the connection, reopens the store, and runs a parameterized multi-hop query. Its temporary store is removed after the check. See [Hackathon Phase 1: Relate verification](docs/hackathon-phase-1-relate.md) for what was verified and the official API references.

## Project documentation

- [Scope and requirements](docs/00-scope-and-reqs.md)
- [Architecture](docs/architecture.md)
- [Threat model](docs/threat-model.md)
- [Supported sources](docs/supported-sources.md)
- [ADR-0001: SQLite initial storage](docs/adr/0001-sqlite-initial-storage.md)
- [ADR-0002: Safe ingestion and provider-adapter contracts](docs/adr/0002-ingestion-contracts.md)
- [Hackathon Phase 1: Relate verification](docs/hackathon-phase-1-relate.md)
