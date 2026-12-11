# OpenTrace

**Explore the Instagram export you downloaded—locally, with every result traceable to its source.**

OpenTrace is a local web app for inspecting three supported Instagram JSON export files. It puts platform-reported ad categories and advertiser entries beside saved-post activity, lets you browse the imported records in a persistent Relate graph, and links records back to their source file and record location. Its current question experience uses fixed, deterministic graph queries; it is not an autonomous agent or a hosted LLM.

The purpose is to make a personal export easier to explore without overstating what it means. For example, an exported ad category is evidence that the category appears in the export—not an explanation for why Instagram showed a particular ad. All results describe only the files imported into this local demo.

## Use case: what connects to what?

Instagram exports scatter information across files and use provider-specific labels. OpenTrace turns selected entries into a small graph so a person can browse what the export contains and follow each record to its provenance.

The current graph connects a local user node to imported advertiser, ad-category, and saved-post records. Each imported record connects to a source-evidence node containing its supported filename and record locator. This makes Relate useful to the app: graph traversals power the overview, ad profile, saved-post count, question responses, graph view, and evidence lookup.

## How OpenTrace uses Relate—and why

- **Mode:** Persistent, directory-backed Relate store, opened in process by the Python application.
- **Why Relate:** Relate is the graph source of truth: the app models explicit links between imported records and their source evidence, then traverses those links to answer questions and show supporting records. This is groundwork for a future retrieval-grounded AI experience.
- **What the graph models:** A local user, supported source-derived records, typed relationships, and source-evidence records connected with `SUPPORTED_BY`.
- **How it is queried:** Fixed Cypher traversals with bounded results and parameterized values. The app does not execute user-supplied Cypher.
- **Where it lives:** By default, in the platform's OpenTrace application-data directory. For the judge/demo setup below, it is stored at `.opentrace-relate/` in the repository root. This directory is ignored by Git; do not commit a real or demo graph store.

This hackathon demo uses Relate as its graph source of truth. SQLite appears in the separate long-term Core architecture records; **the web demo does not currently persist its imported records in SQLite**.

## Supported input and boundaries

The importer accepts one loose JSON file per preview/import and currently recognizes these exact filenames:

- `advertisers_using_your_activity_or_information.json`
- `other_categories_used_to_reach_you.json`
- `saved_posts.json`

Being JSON from Instagram is not sufficient by itself: each export file has its own structure and meaning, so only categories with a tested adapter are accepted. The UI checks the selected file's basename, regardless of which folder it is in. ZIP archives, arbitrary JSON, other Instagram categories, DMs, contact files, and export-folder discovery are not supported.

Uploads are limited to 16 MiB. Preview checks a file without persisting its records; import writes supported records to Relate. Re-importing the same unchanged input is idempotent. Imports from changed exports are not automatically reconciled or deleted. The app does not encrypt the local graph and has no reset/delete feature.

The export may be incomplete. Saved-post records do not represent every post viewed or all account activity, and ad categories do not establish ad-delivery causation. See [Supported sources](docs/supported-sources.md) for parsing details and limits.

## Setup and run

Prerequisites: Python 3.12+, [uv](https://docs.astral.sh/uv/), Node.js 22+, and npm. From a clone, open two terminals in the repository.

### 1. Start the local API and choose the persistent graph directory

From the repository root:

```sh
uv sync --locked
OPENTRACE_RELATE_PATH="$PWD/.opentrace-relate" uv run --locked uvicorn opentrace.api:app --host 127.0.0.1 --port 8000
```

The API binds to loopback. Relate creates the configured store when an operation first opens it. Keep this process running while using the web app. The `.opentrace-relate/` directory persists across API restarts and is ignored by Git.

### 2. Start the web app

In a second terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open the loopback URL printed by Vite (normally `http://127.0.0.1:5173`). The Vite development server proxies API requests to the local backend.

### 3. Try the demo

1. In the UI, choose **Preview file**, select one of the three supported files, review the counts, then choose **Add to my graph**.
2. Repeat for the other supported files. Synthetic examples are in `tests/fixtures/instagram/`; they contain invented values and can be selected directly from the UI.
3. Explore **Ad profile**, **Activity**, and **Explore connections**. Select a graph record to inspect its evidence and source locator.
4. Open **Ask OpenTrace** and try questions about advertisers, ad-interest categories, or saved-post counts. The current answers use fixed local graph queries, show evidence where available, and state their limitations.
5. Stop and restart the API, keeping the same `OPENTRACE_RELATE_PATH`, to verify that imported graph data remains available.

The UI and API are local development services, not a packaged desktop app. The browser sends selected files only to the loopback API; no hosted AI or remote data service is used by this demo.

## What is and is not implemented

- **Implemented in the web app/API:** preview and import for the three listed files; persistent Relate-backed overview, graph and evidence queries; deterministic saved-post insight; and a few fixed question intents.
- **Not implemented in the CLI:** `opentrace import` and `opentrace summary` are still explicit stubs. Use the web app/API for the working import and summary features.
- **Not implemented in the demo:** an autonomous/LLM agent, arbitrary Instagram JSON support, ZIP extraction, folder discovery, import deletion/reset, or SQLite persistence for the hackathon graph.

## Development checks

From the repository root:

```sh
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked pytest
```

For frontend checks, from `frontend/`:

```sh
npm ci
npm test
npm run build
```

Tests use synthetic data and temporary stores; they do not need a personal export or a database server.

## Hackathon submission checklist

- Add the required GitHub repository topic **`relate`** (the recommended additional topic is `relate-neo4j-hackathon`).
- Submit a 1–2 minute demo video showing import, graph exploration, and evidence lookup.
- Keep the repository public and never commit real exports, private data, credentials, or the generated `.opentrace-relate/` store.

## Further documentation

- [Hackathon import API and endpoint reference](docs/hackathon-import-api.md)
- [Supported sources and schema notes](docs/supported-sources.md)
- [Hackathon Relate verification and source inventory](docs/hackathon-phase-1-relate.md)
- [Hackathon Relate persistence decision (ADR-0003)](docs/adr/0003-relate-hackathon-persistence.md)
- [Architecture](docs/architecture.md)
- [Scope and requirements](docs/00-scope-and-reqs.md)
- [Threat model](docs/threat-model.md)
- [Original SQLite baseline decision (ADR-0001)](docs/adr/0001-sqlite-initial-storage.md)
- [Ingestion contracts decision (ADR-0002)](docs/adr/0002-ingestion-contracts.md)
- [Frontend-specific notes](frontend/README.md)
