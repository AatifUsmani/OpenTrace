# Hackathon import API: local demo

This increment adds a local-only Python API around the Instagram adapters and persistent Relate repository. It supports the exact loose-JSON basenames in [Supported Sources](supported-sources.md); it does not accept ZIPs, arbitrary JSON, DMs, contact files, or export folders.

## Run locally

In one terminal, from the repository root:

```sh
uv sync --locked
uv run --locked uvicorn opentrace.api:app --host 127.0.0.1 --port 8000
```

The API binds to loopback. The Relate directory defaults to the platform's OpenTrace application-data directory and can be overridden with the absolute `OPENTRACE_RELATE_PATH` environment variable. Existing SQLite configuration is unchanged. The graph persists between API runs, so after a successful import the user can stop/restart the app and explore the saved graph without selecting the export file again.

In a second terminal, start the frontend:

```sh
cd frontend
npm ci
npm run dev
```

Open the loopback URL printed by Vite (normally `http://127.0.0.1:5173`). The Vite development server proxies `/api` requests to the local backend.

Only import exports the source data. Preview decodes the upload in memory and returns format/coverage counts without writing it. Each request is capped at 16 MiB, accepts one supported filename, rejects duplicate JSON object keys and invalid JSON, and returns fixed reason codes rather than exception text or record values. Ask OpenTrace defaults to deterministic, template-based responses and fixed application-owned Relate retrievals. Optional local mode sends the question and bounded retrieved evidence to Ollama on loopback. Cloud mode is explicitly user-selected and sends the question plus bounded retrieved evidence to the configured provider; raw exports, captions, and URLs are not sent. Question/prompt contents are not logged or persisted by the application.

Deterministic mode requires no model, cloud credential, or network access. Local mode requires Ollama; defaults are `OPENTRACE_OLLAMA_URL=http://127.0.0.1:11434` and `OPENTRACE_OLLAMA_MODEL=qwen3.5:9b`. Cloud mode accepts an OpenAI API key in the Ask UI for that request, or can use `OPENTRACE_CLOUD_API_KEY` configured in the backend environment. Optional `OPENTRACE_CLOUD_MODEL` and `OPENTRACE_CLOUD_BASE_URL` configure an OpenAI-compatible HTTPS endpoint. A UI-entered key stays in page memory by default; the optional Remember checkbox stores it in browser local storage (not encrypted by OpenTrace), and Forget removes it. The key is sent to the loopback backend only for cloud requests and is never returned by API endpoints. The question UI discloses what is sent before cloud mode is used.

## Endpoints

| Method and path                                   | Purpose                                                                                                                          |
| ------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| `GET /api/health`                                 | Process liveness; does not open the graph.                                                                                       |
| `POST /api/preview?filename=<supported basename>` | Send the selected JSON file as the raw request body; return counts/evidence classes without storing records.                     |
| `POST /api/import?filename=<supported basename>`  | Send the same raw body; idempotently upsert canonical records and source evidence in the persistent graph.                       |
| `GET /api/overview`                               | Graph-backed coverage, platform-reported ad records, saved-post count insight, and limitations.                                  |
| `GET /api/graph`                                  | Bounded curated graph nodes/edges, including source evidence references.                                                         |
| `GET /api/evidence/{record_id}`                   | Follow the Relate evidence edge for one canonical record.                                                                        |
| `GET /api/assistant-options`                       | List supported modes and report whether cloud credentials are configured, without returning secrets.                             |
| `POST /api/ask`                                   | Answer using fixed, read-only Relate retrievals and the selected deterministic, local, or cloud response mode.                   |

`POST /api/ask` accepts `{"question":"...","mode":"deterministic"}`; `mode` may be `deterministic`, `local`, or `cloud` and defaults to `deterministic`. Every response gets citations from source records in the application, not model-generated citation text.

## Current limitations

- API docs are available from FastAPI at `/docs` while the server is running. The browser UI is a local development frontend, not a packaged desktop application.
- The thematic-overlap tool compares normalized exact words (minimum four characters) in saved-post titles and advertiser/category names. It is a calculated exploration aid, not evidence of targeting, ad delivery, or causation; citations identify the source records used.
- Upload preview/import handles one loose JSON file per request; ZIP safety, directory discovery, and multipart upload are not implemented.
- A changed export fingerprint creates new graph record identities. Reimport of the same unchanged input is idempotent, but old records from changed exports are not automatically removed.
- There is no graph reset/deletion endpoint; do not promise deletion from the UI.
- The Relate store is local but not encrypted. Protect the device and local app-data directory.
- The count insight counts records found in the selected export; it is not a complete account history or feed-impression count.
- The question agent is not a general-purpose autonomous agent. All modes use fixed read-only Relate retrievals and bounded results. Local mode makes one model-selected retrieval round with a 60-second total deadline; deterministic and cloud modes use a deterministic router. Unsupported or unevidenced questions abstain; the application attaches clickable citations only from retrieved graph records.
- Ollama requests use a 4k context and disable Qwen thinking for responsiveness. The UI identifies the selected model, reports a clear timeout, and lets the user inspect each answer's source record.
- Cloud requests use a 30-second timeout, bounded retrieved evidence, and an HTTPS endpoint. Provider responses distinguish invalid keys, insufficient quota, rate limits, unavailable models, account-access restrictions, malformed requests, provider errors, and timeouts. A valid API key or account balance does not make every model ID available: `OPENTRACE_CLOUD_MODEL` must name a model enabled for that API account and endpoint. Cloud provider privacy/retention terms are outside OpenTrace's control; use cloud mode only after reviewing them.
- The local Ollama runtime and model must support Ollama's chat tool-calling protocol. If the installed version is incompatible, update Ollama with its official installer; the application does not update the runtime or download models automatically.
- Deterministic mode works without Ollama or credentials. Automated tests mock Ollama and hosted responses; a running local model or cloud key is not required for backend or frontend tests.
