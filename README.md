# OpenTrace

**Explore the Instagram export you downloaded—locally, with every result traceable to its source.**

OpenTrace is a local web app for inspecting three supported Instagram JSON export files. It puts platform-reported ad categories and advertiser entries beside saved-post activity, lets you browse the imported records in a persistent Relate graph, and links records back to their source file and record location. Ask OpenTrace offers deterministic, local Ollama, and explicitly opted-in cloud answer modes over a small set of approved, read-only Relate retrievals; it is not an unrestricted agent.

The purpose is to make a personal export easier to explore without overstating what it means. For example, an exported ad category is evidence that the category appears in the export—not an explanation for why Instagram showed a particular ad. All results describe only the files imported into this local demo.

## Use case: what connects to what?

Instagram exports scatter information across files and use provider-specific labels. OpenTrace turns selected entries into a small graph so a person can browse what the export contains and follow each record to its provenance.

The current graph connects a local user node to imported advertiser, ad-category, and saved-post records. Each imported record connects to a source-evidence node containing its supported filename and record locator. This makes Relate useful to the app: graph traversals power the overview, ad profile, saved-post count, question responses, graph view, and evidence lookup.

## How OpenTrace uses Relate—and why

- **Mode:** Persistent, directory-backed Relate store, opened in process by the Python application.
- **Why Relate:** Relate is the graph source of truth: application-owned retrievals traverse explicit record-to-evidence relationships to ground answers and show supporting records. No model can write to the graph or submit Cypher.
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

Prerequisites: Python 3.12+, [uv](https://docs.astral.sh/uv/), Node.js 22+, and npm. **For the fastest start, use Deterministic mode**—no model download, API key, or network access is needed. To use the natural-language agent, choose **Cloud** in Ask OpenTrace and enter your own OpenAI API key in the password field. API usage is billed separately from a ChatGPT subscription; see [OpenAI API billing](https://help.openai.com/en/articles/8156019). By default, the key stays in page memory. The optional **Remember on this device** checkbox stores it in browser local storage, which is not encrypted by OpenTrace; **Forget API key** removes it. The key is sent to the loopback OpenTrace backend with cloud requests. Cloud mode sends the question and bounded records retrieved for it to OpenAI; it does not send the raw export, captions, or URLs. The provider may process requests under its API terms. Optional local mode uses Ollama and a locally downloaded model; details and the observed latency are in [Local model note](#local-model-note). From a clone, open two terminals in the repository.

### 1. Start the local API and choose the persistent graph directory

From the repository root:

```sh
uv sync --locked
OPENTRACE_RELATE_PATH="$PWD/.opentrace-relate" uv run --locked uvicorn opentrace.api:app --host 127.0.0.1 --port 8000
```

The API binds to loopback. Relate creates the configured store when an operation first opens it. Keep this process running while using the web app. Local mode uses the default model `qwen3.5:9b`; configure `OPENTRACE_OLLAMA_MODEL` or `OPENTRACE_OLLAMA_URL` if needed. The `.opentrace-relate/` directory persists across API restarts and is ignored by Git.

The OpenAI API key can be entered directly in the Cloud mode panel. For a locally managed setup instead, you may configure `OPENTRACE_CLOUD_API_KEY` in the backend process environment; the default model is `gpt-4o-mini`, chosen as a practical, lower-cost option for a small demo budget. A funded API account does not provide access to arbitrary model names: the model ID must exist and be enabled for that API account/endpoint. If OpenAI reports model-not-found or access denied, choose a model ID available to your account with `OPENTRACE_CLOUD_MODEL`. `OPENTRACE_CLOUD_BASE_URL` can select another OpenAI-compatible HTTPS endpoint. Never commit API keys.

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
3. Explore **Ad profile** for the separate platform-reported records and calculated shared-word candidates; explore **Activity** for dated saved-post records. The graph starts with imported records; filter by saved posts or ad profile and enable source locations when you want to inspect provenance. Select any record to open its source locator.
4. Open **Ask OpenTrace**, choose one of the three modes, and try: “Do my saved posts overlap with advertiser names or ad categories?” Deterministic mode is the no-download default; local mode uses Ollama; cloud mode displays its disclosure before sending the selected question and evidence. The answer can surface exact shared words such as “gardening” or “photography” across the synthetic saved-post titles, advertiser names, and platform-reported categories. These are calculated text overlaps for exploration—not evidence that a saved post influenced targeting or explains ad delivery. Citations show the source records on both sides.
5. Stop and restart the API, keeping the same `OPENTRACE_RELATE_PATH`, to verify that imported graph data remains available.

## Local model note

Local model support is a future goal: make the agent practical for people who prefer not to use a hosted API. The current optional Ollama path uses `qwen3.5:9b` by default and requires downloading a multi-gigabyte model. In one synthetic end-to-end smoke test on the development machine, a full answer took about **28.3 seconds**. This is a single observed run, not a controlled benchmark; smaller candidate models have not yet been downloaded or measured. The local mode remains available for experimentation, but it is not required for the submission/demo path. Ollama requests are bounded to a 4k context, Qwen thinking is disabled, and the UI reports timeouts.

The UI and API are local development services, not a packaged desktop app. The browser sends selected files only to the loopback API. Deterministic mode makes no inference request; local mode sends the question and bounded evidence only to the configured Ollama loopback service. Cloud mode sends the question and bounded retrieved evidence to the explicitly configured provider after opt-in. OpenTrace does not persist or log question/prompt contents.

## What is and is not implemented

- **Implemented in the web app/API:** preview and import for the three listed files; persistent Relate-backed overview, graph and evidence queries; deterministic, local Ollama, and opt-in cloud answer modes over fixed read-only graph retrieval tools; deterministic saved-post insight; and exact-word thematic overlap calculations with citations to the underlying records.
- **Not implemented in the CLI:** `opentrace import` and `opentrace summary` are still explicit stubs. Use the web app/API for the working import and summary features.
- **Not implemented in the demo:** a general-purpose autonomous agent, arbitrary Instagram JSON support, ZIP extraction, folder discovery, import deletion/reset, or SQLite persistence for the hackathon graph.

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

Tests use synthetic data, temporary stores, and mocked Ollama responses; they do not need a personal export, a running Ollama service, or a database server.

## Hackathon submission checklist

- Add the required GitHub repository topic **`relate`** (the recommended additional topic is `relate-neo4j-hackathon`).
- Submit a 1–2 minute demo video showing import, graph exploration, and evidence lookup.
- Keep the repository public and never commit real exports, private data, credentials, or the generated `.opentrace-relate/` store.

## Further documentation

- [Hackathon import API and endpoint reference](docs/hackathon-import-api.md)
- [Supported sources and schema notes](docs/supported-sources.md)
- [Hackathon Relate verification and source inventory](docs/hackathon-phase-1-relate.md)
- [Hackathon Relate persistence decision (ADR-0003)](docs/adr/0003-relate-hackathon-persistence.md)
- [Bounded local research agent decision (ADR-0004)](docs/adr/0004-local-relate-research-agent.md)
- [Architecture](docs/architecture.md)
- [Scope and requirements](docs/00-scope-and-reqs.md)
- [Threat model](docs/threat-model.md)
- [Original SQLite baseline decision (ADR-0001)](docs/adr/0001-sqlite-initial-storage.md)
- [Ingestion contracts decision (ADR-0002)](docs/adr/0002-ingestion-contracts.md)
- [Frontend-specific notes](frontend/README.md)
