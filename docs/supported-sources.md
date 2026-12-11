# Supported Sources and Formats

**Status:** Three explicit loose-JSON inputs are supported by the hackathon adapter and synthetic tests. This is not a general Instagram archive importer. “Observed” refers to local export samples and follow-up descriptions.

This document tracks the original advertising-information source scope, per-file schema observations, and the current hackathon adapter support. The original source candidate `ads_viewed.json` remains an observed-but-unsupported format; current support is limited to the three files in the table below.

## Initial source scope

The original pre-hackathon provider/category scope was Instagram advertising information, with `ads_viewed.json` as the first format proposed for implementation. The current hackathon adapter does not support that file. The original plan was to accept one loose JSON file first, then potentially add folder discovery that invokes a matching adapter for each supported category. The reviewed files share recurring JSON structures, but their fields and meanings vary by file. Support is therefore tracked per file; shared parsing logic must not imply that different records have the same meaning.

ZIP archives are not part of the current input implementation. If added later, ZIP handling will be a container/input layer that safely selects JSON members; it will not mean that OpenTrace parses unrelated image, video, or audio members. See [ADR-0002](adr/0002-ingestion-contracts.md) for the staged input decision.

## Hackathon adapter support

The first adapter increment supports these exact Instagram export filenames when selected as loose JSON files:

| File                                                  | Export family           | Evidence represented                                                            | Status and limits                                                                                                |
| ----------------------------------------------------- | ----------------------- | ------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `advertisers_using_your_activity_or_information.json` | Advertising information | Advertiser entries in the export's three recognized sections; platform-reported | Supported. Names are retained only in the local graph; the section meaning is preserved.                         |
| `other_categories_used_to_reach_you.json`             | Advertising information | Values nested under the platform's `Name` vector; platform-reported             | Supported. Does not show why any particular ad was delivered.                                                    |
| `saved_posts.json`                                    | Your Instagram activity | One observed saved-item record per array entry; observed activity               | Supported. A record's optional `Title` is retained; captions, URLs, media and unknown fields are not normalized. |

These are two semantic families—advertising information and saved activity—not support for every file in those folders. Repeated export trees are not automatically merged. Each selected file is decoded within the 16 MiB input limit and processed independently. The adapter returns record counts and safe reason codes; it never includes raw payloads in diagnostics. The local graph store is not encrypted.

Synthetic adapter fixtures live under `tests/fixtures/instagram/`. They use invented values and do not reproduce personal records. The API currently accepts these exact file basenames only; arbitrary JSON and ZIP uploads are rejected.

### `ads_viewed.json`

**Observed sample structure** — based on a locally reviewed export sample; this documents the observed shape, not every possible export variant.

- The JSON root is an array of records.
- Each observed record has:
  - `timestamp`: integer Unix timestamp in seconds.
  - `media`: array; it was empty in the reviewed sample, so the shape of nonempty entries is not established.
  - `label_values`: array of labeled fields and grouped values.
- Entries in `label_values` use these observed forms:
  - **Labeled value:** `label` (string), optionally `value` (string) and `href` (string).
  - **Labeled vector:** `label` (string) and `vec` (array). The observed vectors were empty.
  - **Group:** `title` (string) and `dict` (array). Group entries can themselves contain `title` and `dict`; nested leaf entries use `label` and may include `value`, `href`, or `timestamp_value`.
- Observed labels include `Ad library public URL`, `Brand partner`, `Brand partner's profile`, `URL`, `Caption`, `Title`, `Hashtags`, and `Owner`.
- The `Owner` group contains nested fields labeled `URL`, `Name`, and `Username`.
- Empty arrays, empty strings, absent fields, and nonempty values are distinct input cases and must not be silently treated as equivalent.

This sample provides a concrete starting shape for a possible future `ads_viewed.json` adapter and synthetic tests. It does not establish that every record has all these fields, that `media` is always empty, or that the format is stable across export versions. `ads_viewed.json` is not currently supported by the application.

The Phase 2 adapter boundary and provenance/report decisions are documented in [ADR-0002](adr/0002-ingestion-contracts.md). The contract is not an implementation or support claim.

## Per-file schema observations

## Parsing and schema policy

- Use a shared defensive parser for recurring container patterns where helpful, but define a per-file adapter/mapping for semantics and canonical record type.
- Validate each selected file and each record independently. Do not assume all files are top-level arrays; the supplied advertiser/category examples are partial object-shaped excerpts.
- Preserve distinctions between event types (for example, viewed, watched, dismissed, and marked not interested), preference state, advertiser lists, and provider-supplied categories.
- A label without a `value` is not automatically malformed. Handle optional `value`, `href`, `vec`, `dict`, `title`, and timestamp fields according to per-file rules.
- Treat timestamps as source values until their units, timezone interpretation, and conversion behavior are confirmed and tested. Keep record-level timestamps separate from nested `timestamp_value` event times.
- One supplied caption sample appears to contain mojibake(encoding). Preserve source text as evidence and test/diagnose encoding before any repair; do not silently rewrite text based on a guess.
- The observed structures come from one export and are not a formal provider schema or a guarantee of future stability. Schema drift and account-to-account variation remain expected.
- “Sample observed” means the structure was described from a sample. “Supported” means parsing, canonical mapping, malformed/variant behavior, and failure handling have synthetic tests and the file is deliberately listed as supported. The three files in the Hackathon adapter support table meet that bar; `ads_viewed.json` does not.
- Unknown fields may be ignored for canonical interpretation, but must not be presented as understood. Retaining raw source fragments is a separate privacy decision and is not implied by this document.

## Formats and layouts outside initial support

| Source/layout                                      | Status      | Notes |
| -------------------------------------------------- | ----------- | ----- |
| Other Instagram/Meta product folders or files      | Unsupported |
| Facebook-labelled archive in the downloaded export | Unsupported |
| HTML, CSV, PDF, and other non-JSON inputs          | Unsupported |
| Arbitrary ZIP or other archive layouts             | Unsupported |

## Updating this document

For each file, track observed structure, known variants, canonical mapping, parser/canonical version, support status, limitations, and synthetic tests. Keep “observed” distinct from “implemented and tested.” Update the requirements and architecture docs when the supported behavior changes.
