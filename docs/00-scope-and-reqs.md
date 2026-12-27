> **Document scope:** This is the long-term OpenTrace Core requirements baseline, not a statement that graph or AI are optional in the current product. The current app treats Relate and bounded, evidence-grounded AI as core capabilities; see [Hackathon Phase 1](hackathon-phase-1-relate.md) and the root README for implemented behavior. Differences in storage or opt-in hosted mode remain scoped to the demo and do not silently rewrite the long-term baseline.

## 1. Problem and user value

People can download large archives from the services they use, but those archives are usually organized for the provider—not for a person trying to make sense of their digital life. Relevant information is scattered across many files, formats, labels, and time ranges. Even after finding a file, a person may not know what its fields mean, how two records relate, whether a list is an event history or a provider-generated category, or what conclusions the evidence can support. OpenTrace Core aims to turn these fragmented exports into a locally explorable, evidence-linked view that helps each person investigate their own questions without pretending an export is complete or that an interpretation is certain.

The product's value is not merely showing a person a list they could already open in a text editor. It is to help them **find relevant evidence across files, see patterns and changes, understand provider terminology, compare related records, and inspect how a conclusion was reached**—while keeping the source data local and under their control.

An export is only the data included in that particular export. OpenTrace must not imply that it represents everything a provider knows or holds about a person.

### Primary user

An individual inspecting data they personally own or are permitted to use. They may be curious, concerned, surprised, researching a specific question, or simply trying to organize years of accumulated records. The initial workflow assumes one local user and does not require a cloud account. Users will not all ask the same questions, so the product should support exploration rather than assume one universal definition of what matters.

### User stories

- **Import:** As a user, I want to bring in a supported export and know what was and was not understood, so I can safely work with a large, unfamiliar archive without losing track of source files.
- **Inspect:** As a user, I want to move between a timeline, related records, and the original source evidence, so I can understand what the export actually says instead of manually searching many files.
- **Understand:** As a user, I want to investigate questions about patterns, provider-supplied categories, and changes over time, and see the evidence and uncertainty behind each result, so I can form my own conclusions.

### Questions users may want to investigate

These are examples of meaningful investigations—not promises that every provider export contains enough evidence to answer them. Some require multiple files or providers and are future capabilities, not current features.

| Example user question                                                                                                                                  | What OpenTrace could help surface                                                                                                                                  | Evidence boundary / why it matters                                                                                                                     |
| ------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| What does this export suggest the service associated with my account, and where did those labels come from?                                            | Provider-supplied categories, advertiser/audience entries, and any related preference or activity records, grouped by source and linked to their original records. | A provider label is evidence that the export contains that label—not proof that the label is accurate, current, or used in a particular decision.      |
| Do the provider-supplied categories resemble the ads or content recorded in my export?                                                                 | A side-by-side or time-aware comparison between category records and exported ad/view/watch records, showing matches and gaps.                                     | Similarity is a correlation in the exported subset; it does not establish why something was shown or what targeting logic the provider used.           |
| What themes, organizations, or topics recur across the records I have, and how do they change over time?                                               | Search, grouping, and timelines across captions, labels, entities, and event types, with counts and representative source records.                                 | Results depend on what the export includes and on explicit, inspectable grouping rules; absence from the export does not prove absence in the service. |
| What kinds of actions are represented in this archive—viewing, watching, dismissing, hiding, or marking “not interested”—and how often do they appear? | Separate event categories and counts, with date ranges and links to examples.                                                                                      | Different event types must not be collapsed into generic “engagement”; an event record does not prove attention, completion, preference, or intent.    |
| Which advertisers or businesses appear in different parts of my export, and what does each occurrence actually mean?                                   | A local entity view connecting occurrences across files, while preserving each source's relationship label and provenance.                                         | A repeated name or uploaded-audience listing does not automatically prove a direct relationship, purchase, or reason for inclusion.                    |
| What personal information did I provide, and where does the export show it?                                                                            | A user-controlled, clearly marked view of submitted answers or details, if that sensitive file is selected and supported.                                          | Sensitive values need data minimization and careful display; OpenTrace should report what the export records, not infer facts beyond it.               |
| Is there anything unexpected, inconsistent, or possibly outdated in the data I downloaded?                                                             | Facets, outlier/date filters, duplicate detection, and a review queue for records that differ from surrounding patterns.                                           | “Unexpected” is a prompt for the user to inspect evidence, not an accusation, diagnosis, or assertion that the provider made an error.                 |
| What can this export not tell me?                                                                                                                      | Coverage summaries: which files were selected, parsed, skipped, empty, unsupported, or missing usable timestamps.                                                  | Making gaps visible is essential; a confident-looking summary must not hide incomplete or unsupported source data.                                     |

Users may begin with a broad curiosity (“what is in this archive?”) or a focused question (“why is this category present?”). The interface should support both: guided discovery for people who do not know where to start, and search/filter/question-driven exploration for people who do. A useful answer may be “the export does not contain enough evidence to answer that.”

### Transparent analysis and graph-grounded AI

The system should make data understandable through reliable parsing, normalization, search, filters, aggregation, timelines, and explicit relationships. Deterministic calculations and graph-grounded AI are complementary product capabilities: the former makes transparent results reproducible; the latter can help users discover possible semantic connections across retrieved records.

AI-generated answers must be constrained to bounded graph retrieval, cite validated records, separate source facts from interpretation, disclose uncertainty and missing coverage, and allow the user to inspect and review each suggestion. AI must not invent provider intent, diagnose the user, turn provider-supplied categories into asserted personal traits, or claim causation from co-occurrence. AI is not permitted to execute arbitrary graph queries or write unvalidated relationships.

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
- Cloud storage, hosted processing, or SaaS in the long-term Core baseline. The current demo's separately disclosed, user-opted-in hosted answer mode is an implementation exception, not the default processing path.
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
- **Initial source scope:** Instagram advertising-information folder; per-file implementation and support are confirmed individually. `ads_viewed.json` is first.
- **Rationale:** This folder contains several useful, related advertising-information categories, while per-file validation avoids assuming that they share a schema or meaning.
- **Status:** Working on first importer.

## 7. Open questions

- Which additional record-level and export-version variations should the synthetic fixtures cover for each advertising-information file?
- Can the complete root shape and record boundaries for the advertiser-list and category files be confirmed from redacted local notes? The samples shared so far are partial.
- What file-size, nesting-depth, and record-count limits are appropriate for safe local JSON imports?
- What support order should be used for implementing the observed advertising-information files?
- Does the first local application need an authentication or lock-screen mechanism? Decide after the threat model; do not add accounts by default.
- What stable source identifiers, if any, are present for activity records? Idempotency must not depend on assuming such an identifier exists.
- Which local data export and deletion controls are required for the first usable release?
