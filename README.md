# OpenTrace Core

OpenTrace Core is a local-first foundation for importing and understanding data exports that an individual owns or is permitted to use.

The initial source scope is the Instagram advertising-information folder from an already unpacked export. Support is confirmed independently for each JSON file; `ads_viewed.json` is the first implementation candidate, not a claim that the other files share its schema or are already supported. See [docs/supported-sources.md](docs/supported-sources.md) for statuses and limitations. An export is not a complete account of everything a provider knows or holds.

## Privacy and safety

- Never commit real personal exports, derived private data, credentials, or screenshots containing private data.
- Core import is intended to make no app-initiated outbound network requests. Future local UI services are intended to bind to loopback by default.
- SQLite does not provide automatic encryption; no at-rest encryption guarantee is made.

## Development setup

Prerequisites: Python 3.12 or newer and [uv](https://docs.astral.sh/uv/).

From the repository root, install the exact locked development dependencies:

```sh
uv sync --locked --no-install-project
```

Run the same checks used by CI:

```sh
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked pytest
```

These tests use local files and the Python standard library; they do not need an export, database server, or external service. Dependency installation may need network access the first time. After dependencies are cached, run the checks offline with `uv run --offline --locked ...`.

## Project documentation

- [Scope and requirements](docs/00-scope-and-reqs.md)
- [Architecture](docs/architecture.md)
- [Threat model](docs/threat-model.md)
- [Supported sources](docs/supported-sources.md)
- [ADR-0001: SQLite initial storage](docs/adr/0001-sqlite-initial-storage.md)
