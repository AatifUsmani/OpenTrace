# OpenTrace Core

OpenTrace Core is a local-first foundation for importing and understanding data exports that an individual owns or is permitted to use.

The initial source scope is the Instagram advertising-information folder from an already unpacked export. Support is confirmed independently for each JSON file; `ads_viewed.json` is the first implementation candidate, not a claim that the other files share its schema or are already supported. See [docs/supported-sources.md](docs/supported-sources.md) for statuses and limitations. An export is not a complete account of everything a provider knows or holds.

## Privacy and safety

- Never commit real personal exports, derived private data, credentials, or screenshots containing private data.
- Core import is intended to make no app-initiated outbound network requests. Future local UI services are intended to bind to loopback by default.
- SQLite does not provide automatic encryption; no at-rest encryption guarantee is made.

## Project documentation

- [Scope and requirements](docs/00-scope-and-reqs.md)
- [Architecture](docs/architecture.md)
- [Threat model](docs/threat-model.md)
- [Supported sources](docs/supported-sources.md)
- [ADR-0001: SQLite initial storage](docs/adr/0001-sqlite-initial-storage.md)
