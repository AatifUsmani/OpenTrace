# Consent-first user evaluation plan

This protocol is for evaluating whether people can inspect possible links between exported activity and platform-reported ad-profile records without confusing a hypothesis with a fact. It is not a request to collect or upload exports. Start with the built-in fictional demo; use real exports only when a participant actively opts in.

## Evaluation questions

1. Can participants distinguish records explicitly present in an export from calculated matches and AI-suggested hypotheses?
2. Can they find the source file, record locator, date (when present), and evidence type for each side of a proposed connection?
3. Do they understand that a relationship does not establish why an ad was delivered or that saved activity caused a profile entry?
4. Can they correct, accept, or dismiss an AI suggestion, and do they understand that feedback is stored in the local graph?
5. Which labels, provenance details, or uncertainty cues remain unclear or feel overconfident?

## Safe default: synthetic-only sessions

- Use **Load synthetic demo** in the OpenTrace app. The fictional records are added to the same local Relate graph as any supported Instagram records.
- Ask participants to inspect one calculated theme path, one AI suggestion (if the local model is available), and a source record. Ask them to narrate what is known versus inferred.
- Do not use benchmark `ground_truth.json` during the task. Hidden labels are for offline method evaluation and must not be shown to the model or participant before they judge a connection.
- The synthetic demo is not evidence that the feature performs well on real exports. Report findings separately from benchmark metrics.

## Optional real-export session

Only proceed when the participant independently chooses to use their own data and has been told what the local app stores and what optional model mode sends.

1. Explain the current limits: the app parses only the three named Instagram JSON files, stores normalized records and source locators in an unencrypted local Relate directory, and has no import-delete/reset control. The app does not discover folders or read other platform exports as real data.
2. Show the privacy screen and local model setting before import. Keep network access disabled for the session where practical; do not enable cloud mode. Never ask for an API key.
3. Let the participant choose the file and operate the UI. Do not copy, photograph, screen-share, or retain file contents. Avoid recording sessions unless separately and explicitly consented to; prefer facilitator notes without names or record text.
4. Tell them they may skip any record, stop immediately, or withdraw their feedback without explanation. Do not inspect sensitive records on their behalf.
5. Do not upload exports, graph databases, captions, URLs, or screenshots to issue trackers, analytics, model providers, or this repository. Do not run external benchmark scripts on participant exports.
6. Because graph deletion is not implemented, explain how to close the app and that the local app-data graph remains on disk. Do not use a shared or managed device for personal exports. Do not promise deletion until a verified reset feature exists.

## Suggested task script

- “Find one activity record and tell me what source supports it.”
- “Compare the evidence class and date on both sides of this possible connection.”
- “Is this connection explicitly reported by a platform, calculated from text, or suggested by AI? What would change your confidence?”
- “Does this establish why an ad appeared, or that one record caused another?”
- “Inspect the AI suggestion and choose whether you would keep or dismiss it. What do you expect that action to do?”

Do not coach participants toward a desired answer. After each task, ask them to rate confidence (1–5) and describe any confusing language. Record task completion, misinterpretations, and usability issues only; avoid collecting personal record names or identifiers.

## Consent and reporting checklist

- Obtain clear, affirmative consent before any real-export use. Consent is specific to the session and can be withdrawn.
- Participation is voluntary and unrelated to account access, employment, grading, or service eligibility.
- Store only anonymized task observations and aggregate counts. Set a short retention period and delete notes at its end.
- Do not infer sensitive traits, diagnose participants, or report individual-level advertising profiles.
- Report the sample, data mode (synthetic or voluntarily supplied export), limitations, and whether a local model was available. Keep synthetic benchmark results separate from human usability findings.
- For formal research or publication, obtain the appropriate institutional review and legal/privacy review before recruiting or handling personal exports.
