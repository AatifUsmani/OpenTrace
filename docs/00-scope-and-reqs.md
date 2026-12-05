## 1. Problem

People use many online services, and information about their activity is spread across those services. Reviewing separate exports manually is difficult, and it is hard to understand how information from different sources relates over time. OpenTrace Core will help an individual inspect and understand data they have obtained from providers, while keeping the data under their control on their own device.

An export is only the data included in that particular export. OpenTrace must not imply that it represents everything a provider knows or holds about a person.

### Primary user

An individual inspecting data they personally own or are permitted to use. The initial workflow assumes one local user and does not require a cloud account.

### User stories

- **Import:** As a user, I want to select a supported local export file and receive a clear result, so I know which records were accepted and which could not be imported.
- **Inspect:** As a user, I want to view imported records with their source and time information, so I can check what the export actually contains.
- **Understand:** As a user, I want summaries and links back to source evidence, so I can understand patterns without treating an inference as a confirmed fact.

## 2. Scope

OpenTrace Core is a local-first foundation for importing and understanding user-provided data exports. The system will:

- Import supported exports on the user's device, without requiring network access for the import pipeline.
- Validate and normalize supported records into a versioned canonical model.
- Preserve provenance so imported records and later observations can be traced to their source.
- Let the user inspect and understand imported data through features such as a timeline, search, and graph.
- Give the user control over locally stored data.

### Out of scope

- Scraping data brokers or other sites for information about people.
- Collecting provider account credentials.
- Automating data-removal requests.
- Cloud storage, hosted processing, or SaaS.
- Claims that a provider export is complete or reveals everything the provider knows.

## 3. Functional requirements

The first importer is limited to one provider and the Instagram advertising-information folder. Each JSON file/category is reviewed, implemented, and marked supported individually; folder membership alone does not imply schema compatibility.

- **FR-01 — Input selection:** The user can select supported local JSON files from the Instagram advertising-information folders in an already unpacked export. The source scope is the advertising-information inventory below; archive extraction and files outside that inventory are not included in the first importer.
- **FR-02 — Normalization:** Supported source records are converted into the current version of OpenTrace's canonical representation. Unsupported source fields must not be silently presented as understood data.
- **FR-03 — Validation and partial failure:** The importer validates each selected file and its records. It imports valid records from supported files and reports unsupported files or invalid records with a useful reason. If no selected file can be read or no supported records are found, the import is rejected and the user is told why.
- **FR-04 — Import summary:** After an import attempt, the user can see whether it succeeded, partially succeeded, or was rejected, plus per-file status and counts of records found, imported, and skipped.
- **FR-05 — Idempotency:** Re-importing the same set of supported files does not create duplicate canonical records.
- **FR-06 — Provenance:** Each imported record can be traced to its provider, source file, source record location when available, and the import/parser version that produced it.
- **FR-07 — Local inspection:** The user can view successfully imported advertising-information records in an appropriate chronological or categorical view and identify their source file. Records without a usable timestamp are clearly distinguished rather than assigned an invented time.
- **FR-08 — User-facing clarity:** A user can tell which source and category were imported, what the import result was, and what action to take when an import is rejected.

## 4. Non-functional requirements

- **NFR-01 — Offline operation:** Parsing, validation, normalization, and persistence work with network access disabled.
- **NFR-02 — Local persistence:** Imported data remains available after the application is closed and reopened.
- **NFR-03 — Determinism:** Given the same supported input and parser version, normalization produces the same canonical records and import outcome.
- **NFR-04 — Input security:** Export contents are treated as untrusted data. The importer does not execute content from an export and must reject unsafe or malformed inputs safely. Resource limits and archive-handling details will be set during threat modeling.
- **NFR-05 — Documentation:** User-facing behavior, supported input formats, known limitations, and developer workflows are documented and updated when they change. Major architectural decisions receive an ADR.
- **NFR-06 — Verification:** Changes are supported by automated tests appropriate to the behavior, including unit tests and end-to-end checks for the import workflow. A passing test suite is required before a change is considered done.

## 5. Tech stack

- Python, FastAPI, and Pydantic for the backend and validation.
- SQLite with SQLAlchemy and Alembic for local persistence and schema migrations.
- pytest and automated quality checks.
- React and TypeScript for the interface.
- Cytoscape.js for graph visualization

## 6. First source decision

- **Provider:** Meta's Instagram export.
- **Input:** Local JSON files selected from the advertising-information folders of an already unpacked export. The first importer will not open or extract archives.
- **Observed file inventory:** The inspected export included these files. This is an inventory from one export, not a guarantee that every account or export version contains them or uses the same layout.
  - `ads_and_topics/`
    - `ads_viewed.json` — first implementation candidate.
    - `in_app_message.json` — observed; canonical mapping and tests pending.
    - `posts_viewed.json` — observed; canonical mapping and tests pending.
    - `posts_you're_not_interested_in.json` — observed; canonical mapping and tests pending.
    - `profiles_you're_not_interested_in.json` — observed; canonical mapping and tests pending.
    - `suggested_profiles_viewed.json` — observed; canonical mapping and tests pending.
    - `videos_watched.json` — observed; canonical mapping and tests pending.
  - `instagram_ads_and_businesses/`
    - `ad_preferences.json` — observed; canonical mapping and tests pending.
    - `advertisers_using_your_activity_or_information.json` — observed; canonical mapping and tests pending.
    - `information_you've_submitted_to_advertisers.json` — observed; canonical mapping and tests pending; may contain personal information, so handle as sensitive if supported later.
    - `other_categories_used_to_reach_you.json` — observed; canonical mapping and tests pending; provider-supplied categories must not be presented as verified facts about the user.
- **Initial source scope:** Instagram advertising-information folder; per-file implementation and support are confirmed individually. `ads_viewed.json` is the first implementation candidate.
- **Observed structure:** Samples supplied for the listed files show recurring JSON fields and nested containers, including timestamps, `media`, and labeled/nested values such as `label_values`, `label`, `value`, `href`, `vec`, `dict`, and `title`; some nested times use `timestamp_value`. Presence, root shape, nesting, and meaning vary by file. These observations describe one export and are not a provider schema guarantee. Partial samples are marked in [supported-sources.md](supported-sources.md).
- **Rationale:** This folder contains several useful, related advertising-information categories, while per-file validation avoids assuming that they share a schema or meaning.
- **Status:** The user has inspected and supplied representative schema samples or structure descriptions for the listed files. Implementation still needs per-file canonical mappings and synthetic tests for field variations and failure behavior; truncated samples need confirmation from redacted field/type notes. Real export values and export-specific sizes/counts do not belong in this document or repository.

## 7. Open questions

- Which additional record-level and export-version variations should the synthetic fixtures cover for each advertising-information file?
- Can the complete root shape and record boundaries for the advertiser-list and category files be confirmed from redacted local notes? The samples shared so far are partial.
- What file-size, nesting-depth, and record-count limits are appropriate for safe local JSON imports?
- What support order should be used for implementing the observed advertising-information files?
- Does the first local application need an authentication or lock-screen mechanism? Decide after the threat model; do not add accounts by default.
- What stable source identifiers, if any, are present for activity records? Idempotency must not depend on assuming such an identifier exists.
- Which local data export and deletion controls are required for the first usable release?
