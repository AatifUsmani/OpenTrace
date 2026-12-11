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

Only import exports the source data. Preview decodes the upload in memory and returns format/coverage counts without writing it. Each request is capped at 16 MiB, accepts one supported filename, rejects duplicate JSON object keys and invalid JSON, and returns fixed reason codes rather than exception text or record values. No uploaded record is sent to a network service or hosted model.

## Endpoints

| Method and path                                   | Purpose                                                                                                                          |
| ------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| `GET /api/health`                                 | Process liveness; does not open the graph.                                                                                       |
| `POST /api/preview?filename=<supported basename>` | Send the selected JSON file as the raw request body; return counts/evidence classes without storing records.                     |
| `POST /api/import?filename=<supported basename>`  | Send the same raw body; idempotently upsert canonical records and source evidence in the persistent graph.                       |
| `GET /api/overview`                               | Graph-backed coverage, platform-reported ad records, saved-post count insight, and limitations.                                  |
| `GET /api/graph`                                  | Bounded curated graph nodes/edges, including source evidence references.                                                         |
| `GET /api/evidence/{record_id}`                   | Follow the Relate evidence edge for one canonical record.                                                                        |
| `POST /api/ask`                                   | Run one of three deterministic intents (advertisers, ad-interest categories, saved-post count); no arbitrary Cypher or LLM call. |

## Current limitations

- API docs are available from FastAPI at `/docs` while the server is running. The browser UI is a local development frontend, not a packaged desktop application.
- Upload preview/import handles one loose JSON file per request; ZIP safety, directory discovery, and multipart upload are not implemented.
- A changed export fingerprint creates new graph record identities. Reimport of the same unchanged input is idempotent, but old records from changed exports are not automatically removed.
- There is no graph reset/deletion endpoint; do not promise deletion from the UI.
- The Relate store is local but not encrypted. Protect the device and local app-data directory.
- The count insight counts records found in the selected export; it is not a complete account history or feed-impression count.
- The question handler is deterministic intent matching, not an LLM. Unsupported questions return an explicit limitation.
