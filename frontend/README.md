# OpenTrace local web interface

This React + TypeScript + Vite frontend talks only to the loopback FastAPI service.

## Run

Start the backend from the repository root in one terminal:

```sh
uv run --locked uvicorn opentrace.api:app --host 127.0.0.1 --port 8000
```

Then from this directory in another terminal:

```sh
npm ci
npm run dev
```

Open the loopback URL printed by Vite (normally `http://127.0.0.1:5173`). Vite proxies `/api` requests to `127.0.0.1:8000`.

## Build check

```sh
npm ci
npm run build
```

The production bundle is emitted to the ignored `dist/` folder. This repository does not yet include a desktop app wrapper or production static-file serving configuration.

The UI only accepts three named Instagram JSON files, previews counts before import, labels platform-reported vs observed vs calculated data, and can inspect source locators. Ask OpenTrace supports deterministic mode (no model/network), local Ollama, and explicitly opted-in cloud synthesis through fixed, read-only Relate retrievals. Cloud mode discloses that the question and bounded retrieved evidence are sent to the configured provider. ZIP files, arbitrary JSON, DMs, contact data, and graph deletion/reset are unsupported. See [the API/setup guide](../docs/hackathon-import-api.md) and [supported sources](../docs/supported-sources.md).
