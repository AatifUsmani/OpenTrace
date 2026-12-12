# ADR-0004: Bounded local research agent over Relate

- **Status:** Accepted; extended to support selectable deterministic, local, and opt-in cloud modes
- **Date:** 2026-12-11
- **Deciders:** OpenTrace project

## Context

The hackathon demo has a persistent Relate graph with imported Instagram records and provenance. Users need an immediate answer path that does not require installing a model, as well as a local model option and an explicit hosted-model opt-in. Every mode must retain the local-first default and source-grounded retrieval boundary.

## Decision

1. Provide three modes. Deterministic mode is the default and does not require inference, network access, or credentials. Local mode uses an Ollama service on loopback (default `http://127.0.0.1:11434`, model `qwen3.5:9b`; configurable through `OPENTRACE_OLLAMA_URL` and `OPENTRACE_OLLAMA_MODEL`). Cloud mode is only used when explicitly selected and configured.
2. Expose fixed, read-only tools to retrieve advertisers, platform-reported ad categories, a saved-post count with bounded source references, and exact-word thematic overlap candidates between saved-post titles and ad-record names. Tools use application-owned Relate queries; the model cannot submit Cypher or mutate the graph. The overlap calculation is explicitly non-causal and includes both source records.
3. Bound each question to 500 characters, tool results to 12,000 serialized characters, the retrieval loop to one round, and the full agent call to 60 seconds. Each Ollama request is capped at 45 seconds, uses a 4k context, disables Qwen thinking, and caps output at 300 tokens. Reject unknown tools and all tool arguments; supported tools have no user/model-controlled query parameters.
4. Return citations from the actual records returned by Relate, not model-generated citation strings. If no supporting source records were retrieved, discard model answer text and abstain.
5. Keep questions and prompts transient in the application: do not log or persist them. Deterministic mode makes no inference request. Local mode sends the question and bounded records to loopback Ollama. Cloud mode sends the question and bounded records from the selected fixed retrieval to an OpenAI-compatible HTTPS endpoint, configured through `OPENTRACE_CLOUD_API_KEY`, `OPENTRACE_CLOUD_MODEL`, and `OPENTRACE_CLOUD_BASE_URL`. The UI discloses this before the request; raw exports, captions, and URLs are not sent.
6. Mock Ollama and cloud responses in automated tests. Deterministic interaction does not require either provider; local and cloud failures return safe, mode-specific errors.

## Consequences

- The local model can choose which approved graph traversal to use; deterministic and cloud modes use a deterministic intent router. A model only phrases answers from the returned evidence; it does not have general-purpose access to the graph.
- The overlap tool is a deterministic calculation over exact normalized words of at least four characters. It is only a prompt for further exploration—not evidence that a saved post caused a category or advertiser entry, was used by an advertiser, or affected ad delivery.
- Model output can still be incomplete or mistaken. The UI displays the actual retrieved records and their source locations, and OpenTrace does not treat generated prose as provider-reported fact.
- The local model and its runtime must be installed and compatible with Ollama tool calling. Cloud provider processing/retention is outside OpenTrace's control, so cloud use remains an explicit opt-in.
- This agent is deliberately narrow; cross-record causal inference, arbitrary Cypher, graph writes, and general-purpose autonomous behavior are out of scope.
