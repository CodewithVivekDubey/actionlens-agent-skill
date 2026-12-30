# ActionLens MC-17 — Workflow Orchestration vs Documentation

**Date:** 29 December 2026
**Status:** Package-level correction complete; operational runtime integration pending.
**Project:** ActionLens Agent Skill

## 1. Objective

Verify that workflow documentation accurately distinguishes workflow
definitions, package-level validation contracts, and actual runtime
orchestration.

Correct workflow instruction references so they resolve to the actual
workflow files in the package.

## 2. Original Correction Traceability

| ID | Requirement | Verified package implementation | Remaining limitation |
|---|---|---|---|
| SK-01 | Shared Context runtime verification | Shared Context schema and package-level validation helpers exist. | No complete executable orchestration runtime or persistent shared-context manager was established. |
| SK-02 | Supporting workflow boundaries | At most one distinct supporting workflow is permitted; run records must match selected workflow roles. | Automatic primary/supporting workflow dispatch remains unimplemented. |
| SK-03 | Workflow confidence and clarification | Low-confidence intent and workflow selections require clarification. Medium-confidence rules permit a stated assumption when ambiguity is not material. | Host/runtime enforcement and interactive clarification handling are not established. |
| SK-04 | Loading versus execution evidence | Schema and validator distinguish instruction-load status/evidence from execution status/evidence. | Runtime must generate genuine events and persist their evidence. |

These correction IDs were previously addressed at package-contract scope
in MC-08. MC-17 verifies their implementation boundaries rather than
duplicating their original work.

## 3. Workflow Reference Finding

The repository contains ten workflow instruction files.

The original test fixtures generated underscore-separated filenames from
workflow IDs. Eight of those generated paths did not match the actual
hyphen-separated filenames.

The canonical mapping is now explicit in
`scripts/workflow_selection.py`:

- student_opportunity -> workflows/student-opportunity.md
- resume_career -> workflows/resume-career.md
- research_technical -> workflows/research-technical.md
- education_study -> workflows/education-study.md
- financial_business -> workflows/financial-business.md
- legal_agreements -> workflows/legal-agreements.md
- privacy_terms -> workflows/privacy-terms.md
- data_spreadsheet -> workflows/data-spreadsheet.md
- presentation -> workflows/presentation.md
- general -> workflows/general.md

## 4. Implementation Changes

### scripts/workflow_selection.py

- Added canonical workflow ID-to-path mapping.
- Derived the allowed workflow-name set from the mapping.
- Added package-root resolution.
- Validates the aggregate primary workflow instruction reference.
- Validates each primary and supporting workflow run reference.
- Checks that the canonical instruction file exists.
- Retains existing selection, role, clarification, loading-evidence,
  and execution-evidence integrity checks.

The helper validates records. It does not load or execute workflows.

### tests/test_workflow_selection.py

- Updated fixtures to use canonical references.
- Added a test verifying all ten canonical workflow files exist.
- Added a negative test for an incorrect primary reference.
- Added a negative test for an incorrect supporting reference.

The incorrect research_technical path retained in the negative test is
intentional and verifies rejection behavior.

### references/compatibility-and-testing.md

Updated the latest canonical full-package regression record to 349 tests,
0 failures and 0 errors, with MC-17 verification identified.

No Shared Context schema change was necessary.

## 5. Test Evidence

### Python compilation

Command:

`python -m py_compile scripts/workflow_selection.py tests/test_workflow_selection.py`

Result: PASS.

### Workflow selection tests

Command:

`python -m unittest tests.test_workflow_selection -v`

- Tests: 17
- Passed: 17
- Failures: 0
- Errors: 0

### Workflow and Shared Context tests

Command:

`python -m unittest tests.test_workflow_selection tests.test_shared_context_schema -v`

- Tests: 75
- Passed: 75
- Failures: 0
- Errors: 0
- Runtime: 0.370 seconds

### Full package regression

Command:

`python -m unittest discover -s tests -v`

- Tests: 349
- Passed: 349
- Failures: 0
- Errors: 0
- Runtime: 27.925 seconds

### Additional validation

- `git diff --check`: PASS.
- All ten canonical workflow paths: verified present.
- Obsolete incorrect path references: only the intentional negative test remains.
- Helper and test changes: compared against the pre-change backup.

## 6. Backup

Pre-change backup:

`backups/mc17-before-workflow-path-fix-20261229-192037`

SHA-256:

- `scripts/workflow_selection.py`:
  `c05dee906458ac8c746a68fc386959608a393d36258f7b60ff58f648379e4cfa`
- `tests/test_workflow_selection.py`:
  `af5d2f39e4c449b239361760cd9f1cbf8afc4bfb5ed1c5ab6592235b83ff50c2`

The helper and test changes were verified against these copies.

## 7. Runtime Limitations

The following capabilities were not implemented or established by MC-17:

1. Automatic loading of selected workflow instruction files.
2. Automatic execution of primary and supporting workflows.
3. Host-level workflow dispatch and orchestration.
4. Generation of genuine instruction-load and execution events.
5. Persistent workflow-run and execution-evidence storage.
6. Automatic invocation of the integrity validator by a host runtime.
7. Complete runtime management of Shared Context across all execution stages.

The presence of workflow files, schemas, validation helpers, and passing
unit tests does not establish these runtime capabilities.

The host environment must perform the actual loading and execution and
provide trustworthy evidence.

## 8. Documentation and Release Boundary

README, SKILL, architecture, execution contract, and compatibility
documentation distinguish implemented package capabilities from
architecture-defined or pending orchestration.

No claim of a complete executable fifteen-stage pipeline is made.

No commit or push was performed.
No Agensi listing or publication was changed.
The published Agensi listing remains v1.3.

## 9. Closeout Assessment

**Package-level workflow contract and reference validation:** Complete.

**SK-01 to SK-04 package-level verification:** Reviewed and retained.

**Operational workflow orchestration:** Pending; not claimed as implemented.

**MC-17 package correction scope:** Complete, with runtime integration
limitations explicitly carried forward to final architecture and
release-readiness review.

**Release/publication:** Not authorized.
