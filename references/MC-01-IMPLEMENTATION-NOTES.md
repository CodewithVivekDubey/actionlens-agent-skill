# ActionLens MC-01 — Shared Context schema draft

## What this file does

`shared-context.schema.json` is a JSON Schema Draft 2020-12 structural contract for the 18 primary Shared Context sections defined in the ActionLens architecture. It captures documented field types and enumerated states where those states are defined.

## Important boundary

JSON Schema validates the shape and local field constraints of one JSON object. It does **not** by itself enforce:

- uniqueness of `document_id`, `evidence_id`, `finding_id`, or other IDs across arrays;
- that referenced document, evidence, finding, or recommendation IDs actually exist;
- exactly one current access/extraction/validation record for each document;
- stage ownership and authorized cross-stage corrections;
- legal status transitions over time;
- session/security aggregate status calculations;
- append-only audit history or previous-state restoration;
- concurrency control or prevention of lost updates;
- whether a security check or cleanup action was truly performed.

Those requirements belong in the Python runtime manager and its tests. They must not be claimed as implemented by this schema alone.

## Design extensions included for audited correction points

The draft includes proposed structures for clarification history, inspection/correction history, delivery confirmation reference, resource-level cleanup records, error recovery history, and warning resolution state. These are schema design extensions intended to address the master correction register; they are not claims about existing runtime behavior.

It also preserves the ActionLens rules that:

- the top-level object has exactly 18 primary sections;
- there is one primary workflow and at most one supporting workflow;
- extraction status and content-validation status are independent;
- security assessment status and individual document security status are separate;
- report generation, inspection, delivery, and cleanup statuses are independent;
- action-item persistence requires explicit authorization and a separately recorded persistence result.

## Status

Draft prepared and meta-validated. Not yet copied into the user's Git repository, integrated into runtime code, or accepted by the full ActionLens test suite. Before merging, compare it against the current working-tree `references/shared-context-schema.md` and add corresponding Python runtime checks.
