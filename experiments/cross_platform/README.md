# Cross-platform discovery experiment (synthetic only)

This isolated experiment tests whether cross-platform analysis of personal-data export-like records yields useful, grounded findings beyond ordinary analytics. It does **not** extend OpenTrace's supported import formats and does not read `data/private/` or any account export.

## Reproduce

From the repository root, run `uv run python experiments/cross_platform/run.py`. This generates the synthetic export-shaped datasets, evaluates deterministic and semantic baselines, then calls the already-running local Ollama service (`qwen3.5:9b` by default) for bounded retrieval/synthesis. Output goes to `experiments/cross_platform/artifacts/`. Use `--skip-llm` for the two local, non-model baselines only; use `--model MODEL_ID` to select an installed Ollama model; `--sizes small medium large` selects dataset sizes.

Default sizes are 50, 300, and 1,800 base events (the large set is inside the requested 1,000–3,000 range), with about 1% duplicate/no-op probes added to each. The 300- and 50-event sets are platform-stratified, nested samples from the same 1,800-event population, so scale comparisons are less confounded by different synthetic draws. Events span 12 months across Instagram, YouTube, Reddit, and Amazon. Seed is fixed. Amazon product views and purchases are distinct evidence types; Instagram saved items, YouTube watch history, and Reddit public activity are not presented as complete histories. Data is fictional and labeled synthetic.

## Outputs

- `artifacts/datasets/{small,medium,large}/{instagram,youtube,reddit,amazon}.json`: analysis inputs; no latent theme labels.
- `artifacts/datasets/{size}/ground_truth.json`: held-out labels and the intended trend/usefulness profiles. This file is loaded only after all methods finish.
- `artifacts/results/{size}/findings.json` and `findings.csv`: per-finding claims, dates, confidence, evidence type and IDs, validity, evidence purity, and baseline-equivalence fields.
- `artifacts/results/{size}/summary.json` and `artifacts/summary_all.json`: counts, method scores, platform mix, and local model settings/latency.

## Methods and scoring

1. **Deterministic:** exact shared-token co-occurrence across at least two platforms. This reflects ordinary counting/matching, not AI.
2. **Semantic:** a human-authored, fixed alias lexicon groups related terms (for example, “pour over” and “coffee beans”). It is a transparent semantic baseline, **not** a learned embedding model. This keeps the experiment dependency-free and exposes the effect of curated knowledge; it will miss expressions not in its lexicon.
3. **LLM-assisted:** Ollama answers three fixed questions per size in one bounded call, with at most one concise finding per question. Each call receives up to eight exact-token candidate summaries and up to three short example records per candidate—not the full event set. It must return evidence IDs and caveats. Model, prompt size, settings, token counts, and latency are recorded. Local errors, timeouts, and malformed/truncated JSON are retained in the report; no cloud API is used.

A finding is considered **strongly grounded** only when at least three cited records support one hidden theme, at least 55% of citations map to that theme, and citations span at least two platforms. Two coherent citations are marked **tentative/insufficient**, not conflated with an incoherent hallucination; fewer or mixed-theme citations are unsupported. This is a conservative proxy, not a human relevance study. “Usefulness” is a synthetic, preassigned 0–2 rubric in held-out truth. Baseline equivalence compares an LLM finding's grounded theme with any grounded deterministic or semantic finding; novelty is counted only if an LLM-only theme is also grounded. Unsupported claims, invalid citations, weak correlations, and broad/ambiguous matches are preserved rather than silently filtered.

## Important limitations

This is a controlled synthetic benchmark, not evidence about real exports or product-market fit. The generator intentionally uses repeated fictional topic families and a curated lexicon, so it favors the semantic method. It does not evaluate real embedding retrieval, diverse natural language, user satisfaction, privacy UX, or causal claims. The “utility” labels encode the experiment designer's prior judgment; they are not user research. A 50-record set can have unstable topic coverage. Results should be read as a test of analysis mechanics and hallucination control, not as evidence that any platform's export is complete or reveals why content or ads were shown.
