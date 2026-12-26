# OpenTrace

**Explore personal-data records, possible connections, and their evidence in one local graph.**

OpenTrace is a local web app for inspecting three supported Instagram JSON export files and a built-in fictional cross-platform dataset. Both data paths use the **same frontend, persistent Relate graph, connection review UI, and evidence inspection flow**. The app distinguishes source-explicit relationships, deterministic concept matches, and AI-suggested hypotheses; each finding can be followed to its source file and locator. Bounded local AI is a core exploration feature, while deterministic and explicitly opted-in cloud answer modes remain available. It is not an unrestricted agent.

The purpose is to make a personal export easier to explore without overstating what it means. For example, an exported ad category is evidence that the category appears in the export—not an explanation for why Instagram showed a particular ad. All results describe only the files imported into this local demo.

## One app, two data choices, one graph experience

The OpenTrace app offers two ways to explore data. Choose supported Instagram export files when you intentionally want to inspect your own local data, or load the built-in synthetic bundle for a safe cross-platform walkthrough. The synthetic bundle is fictional, source-linked, and added to the same Relate graph; it never reads accounts or export folders. In addition, the repository keeps a separate research benchmark for comparing analysis methods against held-out synthetic labels.

| Data choice                    | How to start                                                                                                         | What it demonstrates                                                                                                                                                 |
| ------------------------------ | -------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Built-in synthetic demo        | In the app, select **Load synthetic demo** on Overview                                                               | Instagram, YouTube, Reddit, Amazon activity examples and fictional ad-profile records in the same graph, with dated evidence and connection review.                  |
| Your supported Instagram files | Use the preview/import flow on Overview                                                                              | Three tested Instagram JSON adapters; records are normalized and stored locally with source locators.                                                                |
| Research benchmark             | [Experiment instructions](experiments/cross_platform/README.md) and [results](experiments/cross_platform/RESULTS.md) | Offline comparison of exact-token, curated-semantic, and bounded local-model methods against held-out synthetic truth. This is evaluation tooling, not a second app. |

The benchmark's generated platform files live under [synthetic datasets](experiments/cross_platform/artifacts/datasets/large/manifest.json); per-finding JSON/CSV reports and aggregate scores live under [benchmark results](experiments/cross_platform/artifacts/summary_all.json). All records are fictional. `ground_truth.json` is held out by the evaluator and must not be added to model prompts or loaded into the app. The in-app synthetic walkthrough uses the same source-linked graph and review UI; the benchmark's hidden labels remain evaluator-only.

To reproduce the experiment from the repository root, use `uv run python experiments/cross_platform/run.py`. This regenerates the datasets and reports and calls the local Ollama server (default model `qwen3.5:9b`); it can take a few minutes. To run just the deterministic and curated-semantic methods without Ollama, use `uv run python experiments/cross_platform/run.py --skip-llm`. These commands write into `experiments/cross_platform/artifacts/`, replacing generated outputs there.

The app's built-in cross-platform data is a curated fictional bundle of **242 source-linked records** across Instagram, YouTube, Reddit, and Amazon activity, plus fictional ad categories and advertisers. It is not a general importer for YouTube, Reddit, or Amazon exports. The app does not import folders, ZIPs, or arbitrary platform JSON. The benchmark artifacts remain evaluator inputs rather than app imports. See [Supported input and boundaries](#supported-input-and-boundaries) for exact real-export scope.

## Use case: what connects to what?

Instagram exports scatter information across files and use provider-specific labels. OpenTrace turns selected entries into a small graph so a person can browse what the export contains and follow each record to its provenance.

The graph connects a local user node to imported or synthetic records, with source-evidence nodes holding filenames and record locators. It also distinguishes `SUPPORTED_BY` / platform-explicit records, `CALCULATED_MATCH` links from a fixed, documented alias lexicon, and `AI_SUGGESTED` hypotheses produced from bounded graph evidence. AI links retain method, model, confidence, cited record IDs, explanation, and review status. They do not overwrite source records. Fixed graph traversals power the overview, activity and ad-profile screens, connection review, question responses, graph view, and evidence lookup.

## How OpenTrace uses Relate—and why

- **Mode:** Persistent, directory-backed Relate store, opened in process by the Python application.
- **Why Relate:** Relate is the graph source of truth: application-owned retrievals traverse explicit record-to-evidence relationships to ground answers and show supporting records. No model can write to the graph or submit Cypher.
- **What the graph models:** A local user, supported source-derived records, fictional multi-platform demo records, concepts, typed explicit/calculated/AI-suggested relationships, and source-evidence records connected with `SUPPORTED_BY`.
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

The OpenAI API key can be entered directly in the Cloud mode panel. For a locally managed setup instead, you may configure `OPENTRACE_CLOUD_API_KEY` in the backend process environment; the default model is `gpt-4o-mini`, a cost-conscious choice for a small demo budget. The Cloud panel also lets you enter a model ID per request; the provider validates model IDs against the selected API account and endpoint. `OPENTRACE_CLOUD_MODEL` sets the default and `OPENTRACE_CLOUD_BASE_URL` can select another OpenAI-compatible HTTPS endpoint. Never commit API keys.

### 2. Start the web app

In a second terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open the loopback URL printed by Vite (normally `http://127.0.0.1:5173`). The Vite development server proxies API requests to the local backend.

### 3. Try the demo

1. Select **Load synthetic demo** on Overview to add the fictional cross-platform records and example ad-profile entries to the app's local Relate graph. No personal files are read.
2. Optionally, choose **Preview file**, select one of the three supported Instagram files, review the counts, then choose **Add to my graph**. Repeat for the other files if desired. Test fixtures in `tests/fixtures/instagram/` contain invented values.
3. Use **Explore connections** to compare explicit source evidence, fixed-lexicon calculated paths, and AI hypotheses. Each side shows platform, date where present, evidence class, filename, and source locator. Select a record to inspect it. Graph edge styles distinguish explicit, calculated, and AI-suggested relationships.
4. Choose **Find AI-suggested connections** to run a bounded local-model pass over up to 40 source-linked graph records. The model cannot query the graph or write arbitrary edges; the application validates each cited ID and relationship direction before storing a reviewable suggestion. Keep or dismiss suggestions in the same screen. No semantic match establishes causation, targeting source, or why an ad was delivered.
5. **Ad profile** and **Activity** show supported Instagram records and the built-in fictional records. **Ask OpenTrace** offers deterministic, local Ollama, and opt-in cloud modes; cloud requests disclose that bounded retrieved evidence is sent to the configured provider.
6. Stop and restart the API, keeping the same `OPENTRACE_RELATE_PATH`, to verify that graph data remains available.

### Questions to try in Ask OpenTrace

Load the synthetic demo first, then choose Local mode with Ollama running. These questions are grounded in fixed, read-only Relate traversals; answers cite the records actually retrieved. The demo is fictional, and a text match is not evidence that activity caused an ad-profile entry or explains ad delivery.

- **Which themes connect my activity to the demo ad profile?** Explore calculated activity-to-profile paths and inspect both cited records.
- **What activity appears across platforms, and when?** Browse dated, source-linked activity and its platform/evidence labels.
- **How many saved posts are in this graph?** Count source-linked saved-post records in the selected graph.
- **Which ad categories and advertisers appear in the demo?** Review platform-reported profile entries and their source locators.
- **Do any exact words overlap between saved-post titles and profile entries?** Inspect calculated text overlaps without treating them as proof of targeting.

Ask OpenTrace answers only from records returned by its approved retrievals. If a question has no relevant records in the selected graph, the app should say so rather than fill the gap with outside knowledge. Local answers require Ollama; use Deterministic mode for a no-model overview.

## Local model note

Local model support is a core OpenTrace capability for bounded semantic exploration without a hosted provider. The optional Ollama path uses `qwen3.5:9b` by default and requires downloading a multi-gigabyte model. In one synthetic end-to-end smoke test on the development machine, a full answer took about **28.3 seconds**. This is a single observed run, not a controlled benchmark; smaller candidate models have not yet been downloaded or measured. The app remains usable for source review and calculated relationships without a model, but AI hypotheses require a configured local Ollama model. Ollama requests are bounded to a 4k context, Qwen thinking is disabled, and the UI reports timeouts.

The UI and API are local development services, not a packaged desktop app. The browser sends selected files only to the loopback API. Deterministic mode makes no inference request; local mode sends the question and bounded evidence only to the configured Ollama loopback service. Cloud mode sends the question and bounded retrieved evidence to the explicitly configured provider after opt-in. OpenTrace does not persist or log question/prompt contents.

## What is and is not implemented

- **Implemented in the web app/API:** preview/import for the three listed Instagram files; a built-in cross-platform synthetic bundle loaded into the same Relate graph; source-cited fixed-alias calculated relationships; bounded local-model relationship suggestions with validation and accept/dismiss review; differentiated graph edges; and deterministic, local Ollama, and opt-in cloud answers over fixed read-only graph retrieval tools.
- **Not implemented in the CLI:** `opentrace import` and `opentrace summary` are still explicit stubs. Use the web app/API for the working import and summary features.
- **Not implemented in the demo:** a general-purpose autonomous agent, real YouTube/Reddit/Amazon export ingestion, arbitrary Instagram JSON support, ZIP extraction, folder discovery, import deletion/reset, or SQLite persistence for the hackathon graph.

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
- [Consent-first user evaluation plan](docs/user-evaluation.md)
- [Original SQLite baseline decision (ADR-0001)](docs/adr/0001-sqlite-initial-storage.md)
- [Ingestion contracts decision (ADR-0002)](docs/adr/0002-ingestion-contracts.md)
- [Frontend-specific notes](frontend/README.md)
