# OpenTrace Core Threat Model (initial)

**Status:** Initial Phase 0 model. Revisit when the importer, API, and UI designs become concrete.

## Security and privacy objectives

- Keep user export data on the user's device during core import.
- Do not execute data from exports or interpret unrecognized fields as trusted facts.
- Prevent malformed or unexpectedly large inputs from causing uncontrolled resource use or corrupting stored data.
- Preserve enough provenance to let users inspect the evidence behind imported records and derived observations.
- Avoid accidental disclosure through logs, tests, screenshots, commits, or CI artifacts.

## Primary user and assumptions

The primary user is an individual inspecting exports they own or are permitted to use. The initial deployment is a single-user local application. We assume the operating system account and device are not already compromised. OpenTrace does not promise to protect data from malware, administrators, backups, or other processes with access to the user's files.

## Trust boundaries and assets

| Boundary/component                | Trust level and assets                                          | Main concerns                                                                                                                       |
| --------------------------------- | --------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| Downloaded provider export        | Untrusted input; may contain private data and malformed content | Schema drift, deceptive filenames, oversized/deep JSON, invalid encodings, unexpected values                                        |
| User-selected unpacked JSON files | Still untrusted, even when selected by the user                 | Parser resource exhaustion, wrong-file selection, corrupt/partial records, inconsistent schemas across files                        |
| Archive (not initially supported) | Untrusted container                                             | Path traversal, symlinks, archive bombs, confusing nested layouts; defer extraction until designed and tested                       |
| Adapter and normalization code    | Trusted code processing untrusted values                        | Incorrect assumptions, silent data loss, invented meaning, unsafe coercion                                                          |
| SQLite database and backups       | Private local data                                              | OS-level access, accidental sharing/commit, no built-in encryption guarantee, migration/data loss                                   |
| Local API and browser UI (future) | Browser content and local requests cross a process boundary     | XSS, unsafe rendering of exported text/URLs, CSRF/local request abuse, unintended non-loopback binding                              |
| Logs, test reports, CI artifacts  | Potential disclosure channel                                    | Private record values or file paths being emitted or uploaded                                                                       |
| Optional model (not in scope now) | Additional processor and trust boundary if introduced later     | Data exposure, unsupported inference, nondeterministic claims; no model receives data without a separate review and explicit design |
| OS and user permissions           | External foundation                                             | Other software under the user account may read local files; loopback binding does not isolate same-device processes                 |

## Threats to address

- **Path traversal and unsafe archives:** Not applicable to the first selected-JSON-files importer if it never extracts archives. Any later archive support must validate entry paths and links, enforce decompressed-size/count limits, and write only to a controlled destination.
- **Resource exhaustion:** A JSON file may be very large or deeply nested. Define file-size, nesting, and record-count limits; fail with a clear error without leaving partial/corrupt state.
- **Schema drift and malformed records:** Provider fields, wrappers, encodings, and timestamp representations can change. Validate per record, preserve valid records when policy allows, report skipped records, and avoid guessing meanings.
- **Data leakage through logs/CI/Git:** Keep real exports outside the repository; use synthetic fixtures; avoid payload logging; inspect artifacts before publishing.
- **Malicious embedded HTML or URLs:** Treat strings as data. Never execute exported HTML; render text using safe UI mechanisms and validate/linkify URLs cautiously when a UI exists.
- **XSS and local web exposure:** Future UI must safely render untrusted values, use restrictive defaults, and bind to loopback. Loopback is not authentication and is not protection from same-device software.
- **False entity merges or overconfident claims:** Keep direct source evidence separate from inferred identity links; make uncertainty explicit and provide provenance.
- **Unsafe privacy claims:** State only that core import makes no app-initiated outbound requests and data is stored locally. Do not claim SQLite encryption, complete provider data, or protection from a compromised OS.
- **Partial failure and duplicate imports:** Ensure rejected/partial imports have defined transaction semantics and repeated imports do not silently duplicate records.

## Initial mitigations and verification

- First importer accepts selected JSON files from the documented Instagram advertising-information inventory; each file is validated independently. It does not unpack the Facebook-labelled or any other archive.
- Use per-file synthetic fixtures with redacted structure, including missing fields, wrong types, malformed JSON, unexpected nested values, and large-input boundary cases.
- Test that an import failure does not leave unintended partial writes and that repeated input is idempotent.
- Test logs and error responses for accidental payload disclosure.
- When the API/UI is implemented, verify loopback binding, safe rendering, request-origin protections as appropriate, and no outbound network calls during import.
- Revisit this model before adding archive extraction, authentication, browser-facing endpoints, encryption, or local AI.

## Open decisions

- Concrete JSON size, depth, and record-count limits.
- Exact database transaction policy for partial imports.
- Whether local authentication or an app lock is needed for the intended deployment.
- Backup, deletion, and database export behavior.
- Threat-model updates when the web UI is exposed on loopback.
