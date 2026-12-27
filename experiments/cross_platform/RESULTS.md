# Results: cross-platform discovery experiment

> **Synthetic-only experiment.** No personal exports were read. These results do not describe real users, platform internals, ad targeting, or causation. The experiment is a test of analysis mechanics, not product-market fit.

## Executive result

The local LLM did **not** demonstrate incremental discovery value over the baselines. On the 1,818-event set, the LLM returned three findings: none met the predeclared strong-grounding rule, one was only tentative, and two were unsupported. It produced no strongly grounded novel theme and did not correctly identify a directional time trend in any size. One large-set claim said “coffee” appeared across all four services while all three cited records were YouTube records. The medium-set trend answer claimed year-long growth while its four cited records ran only from January to March.

The curated semantic lexicon performed best, but that is an intentionally favorable, handcrafted baseline aligned to the synthetic topic vocabulary—not evidence that learned semantic analysis would perform similarly on real exports. Exact-token matching produced many generic-word false discoveries. In this experiment, the useful part was transparent grouping and source/date evidence, not an AI agent or a graph database.

## Dataset and method

- 50, 300, and 1,800 base events, with duplicate/no-op probes added (51, 303, and 1,818 analyzed records).
- The smaller sizes are platform-stratified, nested samples from the same 1,800-event population.
- Four synthetic export-like sources: Instagram saved activity, YouTube watch activity, Reddit public activity, and Amazon product views/purchases. Dates span 2025.
- Latent labels and intended trend/usefulness profiles are in separate `ground_truth.json` files. Analysis functions receive only the four public platform files. The runner opens truth only after each method has finished.
- LLM: local Ollama `qwen3.5:9b`, temperature 0, 4,096 context tokens, 500 output-token cap; one bounded call per size with at most eight exact-token candidate summaries and three example records each. No cloud API was used.
- The semantic baseline is a curated alias list, **not an embedding model**. The LLM retrieval stage is exact-token based; the model was not given the full event list.

A strong finding requires at least three cited records to share one hidden theme, at least 55% citation purity, and at least two cited platforms. Two coherent records are tentative; mixed or unsupported citations count as false discoveries. The threshold is deliberately strict and synthetic usefulness is designer-assigned. Recall is measured over themes with at least three events on at least two services in that size's held-out set.

## Results by size

| Base events (analyzed) | Method                    | Strong / findings | Tentative | Unsupported | Eligible-theme recall |    Runtime |
| ---------------------: | ------------------------- | ----------------: | --------: | ----------: | --------------------: | ---------: |
|                50 (51) | Exact-token deterministic |            1 / 11 |         2 |           8 |             1/4 (25%) | negligible |
|                50 (51) | Curated semantic lexicon  |             2 / 2 |         0 |           0 |             2/4 (50%) | negligible |
|                50 (51) | Qwen retrieval/synthesis  |             0 / 3 |         1 |           2 |              0/4 (0%) |     45.3 s |
|              300 (303) | Exact-token deterministic |            1 / 30 |         0 |          29 |           1/8 (12.5%) | negligible |
|              300 (303) | Curated semantic lexicon  |             4 / 6 |         0 |           2 |             4/8 (50%) | negligible |
|              300 (303) | Qwen retrieval/synthesis  |             0 / 3 |         0 |           3 |              0/8 (0%) |     58.4 s |
|          1,800 (1,818) | Exact-token deterministic |            2 / 30 |         0 |          28 |             2/8 (25%) | negligible |
|          1,800 (1,818) | Curated semantic lexicon  |             6 / 7 |         0 |           1 |             6/8 (75%) | negligible |
|          1,800 (1,818) | Qwen retrieval/synthesis  |             0 / 3 |         1 |           2 |              0/8 (0%) |     57.8 s |

“Strong” is the objective ground-truth criterion, not a human usefulness judgment. In the 1,800-event set, the semantic method had one strongly grounded finding in the preassigned higher-usefulness tier; the LLM had none. The LLM had zero novel, strongly grounded findings at every size.

## Notable findings and failures

1. **Exact words are noisy.** At 1,800 events, only 2 of 30 deterministic candidates were strongly grounded; 28 were unsupported under the scoring rule. Generic words can be ubiquitous without defining a stable interest.
2. **Curated grouping recovers useful themes, with known bias.** It found 6 of 8 eligible themes at the largest size with 6/7 strong findings. This was helped by an alias lexicon designed around the generator's known topic families; it is a useful conventional baseline, not a fair claim of broad semantic understanding.
3. **LLM synthesis overclaimed from retrieved evidence.** In the large set it described “coffee” as present on all four platforms, but its three citations were all YouTube activity about coffee tables. This is both a platform-coverage mismatch and a semantic false discovery. In the medium set, the model claimed a hostel theme grew from January to December, while the cited evidence ended in March; its trend direction did not match the held-out profile.
4. **Caveats did not make unsupported claims correct.** The model often included reasonable-sounding caveats, but still attached high confidence to unsupported or weakly supported claims. Across the medium LLM answer, two of three model evidence-type labels did not match the actual cited records. There were no invalid record IDs in the final outputs; the failures were interpretation, coverage, and unsupported specificity rather than fabricated IDs.
5. **No scale rescue.** Increasing from 50 to 1,800 events improved semantic recall, but did not make the LLM produce a strongly grounded finding. It remained about a minute per local call on this machine.
6. **No causal or sensitive inference was attempted or evaluated.** Counts and cross-platform co-occurrence do not explain why a platform recommended, displayed, or targeted anything.

The complete per-finding JSON and CSV include claims, confidence, cited record IDs, dates, source file/locator, actual evidence types, model-claimed evidence types, truth support/purity, temporal audit, and explicit platform/evidence-type consistency flags. Raw local model responses and latency/token metadata are preserved in each `summary.json`.

## Interpretation and product recommendation

**Do not make “AI discovers hidden connections” the product claim based on this evidence.** A sensible next version would prioritize user-controlled, transparent views: deduplicated theme counts over time, explicit evidence strength (saved/watch/public activity vs. product view vs. purchase), citation drill-down, and clear uncertainty. A hand-authored concept map or a separately benchmarked embedding retriever may be worth testing, but should be compared against that simple analytics baseline using more varied language and human review.

**A graph database is not justified by this experiment.** A small relational or in-memory index can support the tested counts, time series, and citations. Keep a graph only if users show value in traversing richer relationships across records and provenance—do not imply the graph itself discovers meaning. The current OpenTrace importer still supports only its stated Instagram files; this experiment's other platforms are synthetic harness inputs, not application support.

This is a negative result for the tested Qwen + exact-token retrieval configuration, not proof that all models or retrieval systems fail. The synthetic language is repetitive and the lexicon is favorable to the semantic baseline; no embeddings, independent replication, real exports, or user study were included. The next valid experiment would use more varied paraphrases, separate human relevance judgments, stronger query-specific retrieval, and an evaluation split not used to author the concept vocabulary.
