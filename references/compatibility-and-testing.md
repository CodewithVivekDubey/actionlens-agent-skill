# Compatibility and Testing

## 1. Purpose and Scope

This document defines the compatibility requirements, testing strategy and verification standards for ActionLens.

ActionLens is designed to operate across different AI assistants, coding agents and execution environments.

The purpose is to ensure that the system:

- Detects available host capabilities.
- Selects an appropriate document access method.
- Handles unsupported environments safely.
- Produces consistent results across supported document formats.
- Preserves evidence, warnings and processing status.
- Does not claim compatibility without verification.

## 2. Supported Execution Environments

ActionLens targets two primary environment categories.

### 2.1 Chat-Based AI Assistants

Examples include ChatGPT, Claude and Gemini.

Expected integration capabilities may include:

- Native document attachment reading.
- Access to document content exposed by the host.
- Python execution where available.
- File access where explicitly supported.

Native document reading should be preferred when accessible and sufficient.

Python extraction must only be attempted when the host provides the required execution and file access capabilities.

### 2.2 Coding and Agent Environments

Examples include Codex, Claude Code and Cursor.

These environments may provide:

- Local file access.
- Terminal or command execution.
- Python runtime.
- Dependency installation where permitted.
- Script execution.

The actual capabilities must be checked at runtime.

Platform names alone must never be treated as proof of available capabilities.

### 2.3 Agensi Marketplace Script Runtime

Agensi's documented execution model writes each supplied script unchanged to
a temporary file, runs it, and removes it. Each script runs independently and
cannot read sibling files from the package. Agensi recommends keeping script
logic under 20 KB where practical. See:

- https://www.agensi.io/docs/how-agents-load-skills
- https://www.agensi.io/docs/packaging

Compatibility implications for this package:

- `scripts/extract_document.py` is a standalone CLI with no imports from sibling
  `scripts.*` modules. It can be used for extraction when the host provides
  Python, authorized file access, and the required format dependencies. Its
  current source is about 50 KB, above Agensi's 20-KB guideline (a guideline,
  not a stated hard file-size rejection).
- `scripts/validate_document_integrity.py` imports three sibling package
  modules, and `scripts/runtime_orchestrator.py` imports sibling modules. They
  are package modules, not independently executable Agensi temporary scripts
  as shipped.
- The full self-hosted source repository also contains
  `scripts/gemini_host_adapter.py` and
  `scripts/provider_authorization_store.py`. These two files are intentionally
  excluded from this Agensi candidate archive. The Phase F adapter and durable
  SQLite authorization store are therefore not capabilities of this candidate
  distribution.
- The current live Agensi v1.4 listing also does not include those two files
  in its delivered file index, and its declared permissions do not include
  network, environment-variable, or file-write access. They are consequently
  not operational features of the currently published v1.4 skill either.

The Agensi skill should use native document reading or the standalone
extractor; full orchestration and Gemini authorization belong to a host that
can load the complete Python package, configure credentials/network access,
provide an authenticated disclosure UI, and inject persistent storage. No
end-to-end Agensi runtime test is claimed by the local package regression.

## 3. Hybrid Capability Detection

ActionLens evaluates four core capabilities:

| Capability | Description |
|---|---|
| Native Document Reading | Ability to access document content through the host |
| Local File Access | Ability to access authorized document paths |
| Python Execution | Ability to execute Python scripts |
| Required Dependencies | Availability of required extraction packages |

Each capability must have one of three states:

- `available`
- `unavailable`
- `unknown`

An unknown capability must never be treated as available.

Capability detection must use actual evidence from the current environment.

Failure of one capability must not automatically prevent alternative supported processing methods.

## 4. Document Access Strategy

ActionLens follows a native-first access strategy:

1. Use native document reading when content is accessible and sufficient.
2. Attempt Python extraction when native reading is unavailable or insufficient and the required capabilities are available.
3. Accept user-provided pasted text as an alternative.
4. Explain the limitation when no reliable access method is available.

If native reading exposes only partial content, Python extraction should be considered when available.

Document format alone must not determine the access method.

ActionLens must never claim that a document was analyzed if its content was not actually accessible.

## 5. Supported Document Formats

The current extraction engine supports:

| Format | Extension | Extraction Support |
|---|---|---|
| PDF | `.pdf` | Implemented |
| Word | `.docx` | Implemented |
| Text | `.txt` | Implemented |
| Markdown | `.md` | Implemented |
| Excel | `.xlsx` | Implemented |
| CSV | `.csv` | Implemented |
| PowerPoint | `.pptx` | Implemented |

Native document reading depends on the capabilities of the host environment.

Scanned documents, complex layouts, embedded objects and unsupported content may require additional processing or may remain partially accessible.

## 6. Runtime and Dependency Requirements

The standalone extraction CLI (`scripts/extract_document.py`) was tested in a Python 3.14.4 development environment. It requires the corresponding format library for the selected input format:

- `pypdf==7.4.2`
- `python-docx==1.2.0`
- `openpyxl==3.1.5`
- `python-pptx==1.0.2`

Separately, the full self-hosted package uses `jsonschema==4.26.0` for Shared Context runtime validation. The standalone extractor does not import or require `jsonschema`; it is included in the root `requirements.txt` for package-level runtime functionality.

Format libraries use guarded, per-library imports. Import failures are retained and reported as structured dependency errors for the affected format.

### Recorded Python Environment Evidence

Latest canonical full-package regression: 507 tests passed, 0 failures and 0 errors in 138.716 seconds (WSL/Linux; CPython 3.14.4; repository `.venv`; user-reported run on 2027-01-01 after AGL-01/AGL-02 corrections).

Historical evidence also records successful execution of an earlier exact
extraction-script build on CPython 3.13.5 for PPTX and Markdown. The tested
script build had SHA-256:

`39d87dbac30076102fa26e7bb8f502cc7bd9f2c31a48468bcf31542946a954ad`

This is historical, format-limited execution evidence. It does not establish
that the current working-tree script has been rerun on Python 3.13.5, that
all seven formats were tested there, or that the full project regression
suite passed on that interpreter.

The corresponding format library is required to extract that format. A host lacking one library may still process formats whose libraries are available.

### Test-only Dependencies

The automated test suite has additional dependencies that are not required by the extraction runtime:

- `jsonschema[format]` — schema and Shared Context validation tests.
- `reportlab` — PDF fixture and test-document generation.

These dependencies are declared in the repository-root `requirements-dev.txt`. Install that file when preparing a development or test environment. It includes `requirements.txt`, so a separate runtime installation is not necessary in that environment.

Runtime dependencies must be declared in `requirements.txt`.
Test-only dependencies must be declared in `requirements-dev.txt`.
For the standalone extractor, only the format library corresponding to the selected input format is required; `jsonschema` is not an extractor dependency. Other dependencies in `requirements.txt` may be required by full self-hosted package functionality.

Runtime dependency availability is checked for the selected format. Missing dependencies and import failures are classified separately.

If dependencies are missing:

1. Check whether installation is permitted.
2. Request user consent before optional installation.
3. Never install dependencies silently.
4. Use native reading or pasted text when possible.
5. Explain the limitation when no alternative exists.

A declared dependency does not guarantee that a host environment installs it automatically.

## 7. Environment Compatibility Requirements

ActionLens must account for differences in:

- Operating systems.
- Python versions.
- File permissions.
- Execution permissions.
- Available dependencies.
- Network access.
- Temporary storage.
- Native attachment handling.
- Host-specific tool restrictions.

The extraction engine must not assume unrestricted filesystem access.

Only authorized file locations should be accessed.

### Compatibility Verification Matrix

| Dimension | Configuration | Verification status | Evidence and limitations |
|---|---|---|---|
| Operating system | Linux under WSL2 | VERIFIED | Latest canonical full-package regression ran in this environment. This does not establish native Linux distribution portability. |
| Operating system | Native Windows | NOT TESTED | No native Windows regression evidence is recorded. |
| Operating system | macOS | NOT TESTED | No macOS regression evidence is recorded. |
| Python | CPython 3.14.4 | VERIFIED | Latest canonical full-package regression: 507 tests passed, 0 failures and 0 errors in 138.716 seconds (WSL/Linux; CPython 3.14.4; repository `.venv`; user-reported run on 2027-01-01 after AGL-01/AGL-02 corrections). |
| Python | CPython 3.13.5 | PARTIAL / HISTORICAL | An earlier exact script build was executed for PPTX and Markdown. The current working-tree build and full suite have not been verified on this interpreter. |
| Runtime dependencies | Four format libraries plus `jsonschema==4.26.0` pinned in `requirements.txt` | VERIFIED IN CURRENT ENVIRONMENT | All four format libraries and `jsonschema==4.26.0` were present in the recorded CPython 3.14.4 environment, as listed in the captured environment evidence. |
| Test dependencies | `jsonschema[format]`, `reportlab` | DECLARED; NOT RECORDED IN MC-13 SNAPSHOT | Both are declared in `requirements-dev.txt`. The MC-13 snapshot records `jsonschema==4.26.0` but does not separately record the `jsonschema` format extra or `reportlab` presence/version. The user-reported 507-test run is separate execution evidence and does not establish exact installed versions of these test-only dependencies. `scripts/test_environment.py` prints environment metadata as JSON to standard output; it does not automatically write a snapshot file. |
| Host capabilities | File access, permissions, Python execution, dependencies, temporary storage and native attachment support | CONDITIONAL | Must be checked in each host. Local package tests do not establish end-to-end compatibility with every AI host or agent platform. |
| Agensi marketplace runtime | Live ActionLens v1.4 skill; isolated temporary-script execution | PARTIAL / NOT VERIFIED | Instruction/native-reading use and the standalone extractor are the intended path. Multi-module orchestration, Gemini adapter and durable store are not operational in the published v1.4 package/permission set. |
| Other OS/Python combinations | Any configuration not listed above | NOT TESTED | No compatibility claim is made without execution evidence. |

The matrix describes recorded evidence, not a guarantee of compatibility.
A passing result in WSL2 must not be generalized to native Windows, macOS,
other Linux distributions or untested Python versions.

## 8. Extraction Engine Testing

The extraction engine must be tested independently of workflow orchestration.

Current testing includes:

- Supported file formats.
- Successful text extraction.
- Invalid and corrupted files.
- Missing files.
- Directories supplied instead of files.
- Encrypted documents.
- File size restrictions.
- Archive integrity.
- Uncompressed size limits.
- ZIP entry count limits.
- CLI behavior.
- CLI JSON stdout output structure (not JSON document-input support).
- Error handling.

A historical extraction run recorded 42 passing tests. This is retained as historical evidence, not the current extraction or full-suite total. The Phase D extraction/CLI regression passed 74 tests on 2026-12-30.

This result validates the tested extraction functionality, not the entire ActionLens architecture or every host integration.

## 9. Capability Detection Testing

Testing must cover all three capability states:

- Available.
- Unavailable.
- Unknown.

Important scenarios include:

1. Native reading available, Python unavailable.
2. Native reading unavailable, Python and dependencies available.
3. Native reading partially available, Python extraction available.
4. Python available but dependencies missing.
5. Local file access unavailable.
6. Pasted text available without document access.
7. All document access methods unavailable.
8. Capability detection returns unknown.

Expected behavior:

- Select only methods supported by verified capabilities.
- Never assume unknown means available.
- Preserve alternative processing options.
- Disclose limitations.
- Avoid claiming successful processing without accessible content.
Additional separation checks:

- A capability marked `available` does not establish that a particular document was accessed successfully.
- A failed actual access attempt must remain failed even when the host capability is available.
- Python execution, local file access, and required dependencies must be tested independently.
- An `unknown` capability must not be treated as available.
- A capability assessment must not be substituted for an actual execution result.

## 10. Document Access and Fallback Testing

Test the complete access-selection strategy.

Verify:

- Native reading is preferred when sufficient.
- Python extraction is used when appropriate.
- Partial native content triggers fallback when possible.
- Pasted text remains an alternative.
- Unsupported environments produce clear limitations.
- Access failures are recorded.
- Original user requests remain preserved.

Fallback must not silently change the analysis objective.
Additional access-selection acceptance criteria:

- Apply security restrictions before each access attempt.
- A security block must not be bypassed through another access method.
- Attempt Python fallback after incomplete native reading only when its prerequisites and security checks permit it.
- Missing dependencies or declined installation must lead to a safe alternative or an explicit limitation.
- Record the method that actually supplied the content and its access outcome.
- Preserve document identity, source references, partial-access information, and limitations.

## 11. Workflow Integration Testing

All ten workflows must eventually be tested:

1. Student Opportunity.
2. Resume & Career.
3. Research & Technical.
4. Education & Study.
5. Financial & Business.
6. Legal Agreements.
7. Privacy & Terms.
8. Data & Spreadsheet.
9. Presentation.
10. General.

Testing must verify:

- Explicit user intent takes priority.
- Document content contributes to workflow selection.
- Format alone does not determine the workflow.
- High-confidence selections can proceed automatically.
- Medium-confidence selections request clarification when ambiguity materially affects workflow selection; otherwise, proceed with a stated assumption.
- Low-confidence selections request clarification before workflow-specific analysis.
- Exactly one primary workflow is selected.
- Optional supporting workflows are used only when justified.
- Selection reasons are preserved.

## 12. Evidence and Analysis Testing

Tests must cover:

- Finding-level evidence mapping.
- Source reference verification.
- All five evidence validation statuses.
- Evidence confidence levels.
- Unsupported claims.
- Partially supported claims.
- Conflicting statements.
- Missing information.
- Extraction limitations.
- Recommendation-to-finding traceability.

Important claims must not be presented as verified without sufficient supporting evidence.

## 13. Security and Privacy Testing

Security testing must cover:

- Sensitive information detection.
- High-risk credential handling.
- Redaction and restriction behavior.
- Prompt injection resistance.
- Unsafe document instructions.
- Sensitive-data-safe logging.
- Output privacy inspection.
- Temporary file handling.
- Failure handling.
- Multi-document security isolation.

Security tests must distinguish implemented controls from planned controls.

### MC-11 Provider Processing Lifecycle Tests

The provider-processing lifecycle test coverage validates:

- Disclosure presentation and acknowledgement ordering.
- ActionLens-controlled external transfer prerequisites.
- Pre-transfer versus post-transfer assessment timing.
- Declined disclosure and transfer-state consistency.
- Host-controlled transfer limitation disclosure.
- Transfer timestamps, completion evidence, unique event IDs, and chronology.
- Schema acceptance and rejection of representative lifecycle records.

The targeted regression command covering shared-context schema tests,
provider-processing lifecycle tests, and provider-processing schema tests
passed **76 tests** on 2026-12-29.

These are package-level schema and helper tests. They do not establish actual
provider upload integration, automatic invocation of sensitive-data scanning
in a live processing pipeline, legal consent, runtime network enforcement,
or control over host-managed processing.

### MC-12 to MC-14 Security Helper Verification Boundaries

Package-level tests cover the following implemented helpers:

- MC-12: selected-pattern sensitive-data scanning, extracted-text redaction
  and rescan verification, heuristic prompt-injection detection, and
  risk/pause/resume lifecycle validation.
- MC-13: bounded security monitoring events, sensitive-safe structured
  logging, and implementation/test control evidence records.
- MC-14: multi-document security references, evidence integrity, and
  document-specific security record consistency.
- Output lifecycle tests cover inspection history, correction and finding
  revalidation, delivery eligibility, and output integrity.
- Cleanup lifecycle tests cover cleanup attempts, independent verification,
  aggregate status, and cleanup-record integrity.

These tests validate package-level behavior. They do not prove automatic
runtime invocation, technical process blocking, prompt-injection prevention,
actual file deletion, persistent monitoring, or automatic output-content
privacy scanning.

The current focused security regression executed on 2026-12-30 covered
146 tests across the security detection, prompt-injection, redaction,
security lifecycle, monitoring, provider-processing lifecycle, cleanup
lifecycle, and multi-document security modules. Result: 146 passed,
0 failures, 0 errors. This is focused helper-level evidence, not a complete
runtime security certification.


A successful test of one security feature does not establish complete system security.

## 14. Multi-Document Testing

Test scenarios involving:

- Multiple supported documents.
- Different document formats in one session.
- Successful and failed extraction together.
- Conflicting information across documents.
- Duplicate content.
- Different security classifications.
- Partial processing.
- Document-specific source references.

Each document must maintain its own access, extraction, validation and security status.

One document's failure must not silently invalidate unrelated documents.

### MC-14 Package-Level Multi-Document Integrity Tests

The dedicated test module is `tests/test_multi_document_security_integrity.py`.

Coverage includes:

- Actual `documents.items` collection structure.
- Duplicate document identities and unknown document references.
- Single-document and cross-document security findings.
- Assessment-to-finding document ownership.
- Per-document access, extraction, validation and security check records.
- Redaction, lifecycle and monitoring document references.
- Session-level monitoring events with null document identity.
- Mixed document outcomes and preservation of partial processing.

The combined validation interface is tested together with the existing
evidence-integrity tests.

At MC-14 regression verification, the focused related suite passed 132 tests,
and the complete canonical command
`python -m unittest discover -s tests -v` passed 344 tests with no failures
or errors.

These results verify package-level helpers and regression compatibility.
They do not demonstrate automatic runtime invocation, independent workflow
scheduling or process isolation; those remain separate integration requirements.

## 15. Shared Context Testing

Verify that:

- All required top-level sections exist.
- Each stage updates its designated section.
- Original user intent is preserved.
- Evidence and source references remain traceable.
- Warnings propagate between stages.
- Processing statuses remain distinct.
- Errors are recorded accurately.
- Multi-document records remain isolated.
- Final output reflects the validated shared context.

Schema validation must reject malformed or inconsistent context structures.

## 16. End-to-End Testing

End-to-end testing must verify the complete execution pipeline:

1. User input.
2. Environment and capability detection.
3. Security and privacy checks.
4. Document access.
5. Content extraction.
6. Content validation.
7. Intent detection.
8. Workflow selection.
9. Document analysis.
10. Evidence validation.
11. Recommendations and action items.
12. Output generation.
13. Output inspection.
14. Final delivery.
15. Cleanup and session closure.

Tests must include successful processing, partial processing, clarification requests and controlled failures.

## 17. Regression Testing

Whenever existing functionality changes, relevant previously passing tests must be rerun.

Regression testing should cover:

- Extraction behavior.
- CLI compatibility.
- Shared context schema.
- Workflow selection.
- Evidence validation.
- Security boundaries.
- Output generation.
- Error handling.

A change must not be considered safe merely because the newly added test passes.

## 18. Test Result Classification

Test results should use clear classifications:

| Status | Meaning |
|---|---|
| PASS | Expected behavior verified |
| FAIL | Expected behavior not achieved |
| BLOCKED | Test could not run because of an external dependency or environment limitation |
| NOT TESTED | No verification has been performed |
| PARTIAL | Only part of the expected behavior was verified |

Blocked and untested functionality must never be reported as passing.

## 19. Compatibility Reporting

Compatibility reports should identify:

- Host environment.
- Operating system.
- Python version where applicable.
- Available capabilities.
- Dependency availability.
- Tested document formats.
- Successful processing methods.
- Known limitations.
- Test counts grouped by each result classification: PASS, FAIL, BLOCKED, NOT TESTED, and PARTIAL.
- The affected tests and capabilities for each classification.
- For PARTIAL results, the behavior verified and the remaining unverified portion.
- For BLOCKED and NOT TESTED results, the reason verification was not completed.
- Failed or blocked tests, with their impact on compatibility.

Each test must be assigned one primary result classification. BLOCKED, NOT TESTED, and PARTIAL results must not be included in PASS counts.

Compatibility must be reported for the actual tested configuration.

Successful testing in one host does not establish compatibility with every other host.

## 20. Implementation and Testing Status

### Currently Verified

- Python document extraction engine and seven supported document formats.
- Standalone extraction CLI with structured JSON output.
- Basic file validation and archive safety checks.
- Runtime Shared Context creation, guarded updates, and schema validation.
- Local runtime capability detection and dependency reporting.
- Runtime document preparation with selected-pattern sensitive-data scanning and heuristic prompt-injection scanning.
- Runtime intent/workflow orchestration contracts, including clarification handling and execution-evidence requirements.
- Runtime output generation and inspection contracts.
- Explicit-authorization delivery gates and delivery confirmation validation.
- Registered-resource cleanup lifecycle with host-reported verification requirements.
- Unified partial runtime pipeline exercised through test host adapters.
- Runtime-specific regression: 91 tests passed, 0 failures and 0 errors.
- Latest canonical full-package regression: 507 tests passed, 0 failures and 0 errors in 138.716 seconds (WSL/Linux; CPython 3.14.4; repository `.venv`; user-reported run on 2027-01-01 after AGL-01/AGL-02 corrections).
- Canonical full regression command used for the latest run: `python -m unittest discover -s tests -q`.
- Runtime-specific regression command covers the nine runtime test modules.
- Latest verification environment: WSL/Linux, CPython 3.14.4, repository `.venv`.

Historical evidence is retained:
- The earlier Phase E 359-test regression (19.174 seconds) remains the pre-runtime baseline.
- The 358-test and 349-test results remain historical Phase E and MC-18 evidence respectively.
- These earlier results are historical checkpoints. Later milestones include 450, 458, 467, 471, and 506 passing tests; the 507-test run above is the latest recorded canonical regression.

Runtime adapter tests use test adapters to exercise the contract. They do not establish compatibility with a live Gemini, Claude, or other provider integration.

### Implemented Partially; Further Implementation or Integration Testing Pending

- Production host-specific native-reading integration and fallback verification; the partial HostAdapter native-attempt, controlled Python fallback and explicit-denial behavior has test-adapter coverage.
- Complete automation of all fifteen execution-contract stages.
- Autonomous claim-to-source evidence validation.
- Complete recommendation and action processing within the unified runtime.
- Independent multi-document workflow isolation and scheduling.
- Persistent security monitoring and workflow-wide event integration.
- Comprehensive output-content privacy scanning beyond the implemented selected-pattern generated-report scan.
- Original-file and embedded-metadata redaction.
- Generic provider-upload integration and cross-provider or host-controlled transfer enforcement; the Gemini-specific adapter enforces its own outbound API boundary only.
- Prompt-injection prevention and host-level unauthorized tool-execution enforcement.
- Actual host cleanup integration and secure deletion.
- Live Gemini API validation and production host integration; Claude and other provider adapters; and host-specific compatibility verification.
- Individual compatibility verification for each supported external host.

Passing package-level or test-adapter regression does not establish production integration, external-provider compatibility, or complete fifteen-stage execution.

## 21. Related Documentation

- `README.md`
- `SKILL.md`
- `references/system-requirements.md`
- `references/execution-contract.md`
- `references/architecture.md`
- `references/shared-context-schema.md`
- `references/evidence-validation.md`
- `references/security-and-privacy.md`
- `references/document-support.md`

## 22. Final Compatibility Principle

ActionLens must operate according to verified host capabilities, not assumptions.

Every compatibility claim must be supported by actual implementation and testing evidence.

## MC-06 — Finding Lifecycle Test Requirements

Lifecycle tests cover sequential validation attempts, preservation of prior
history, claim-snapshot matching, material-change invalidation, transitive
dependent-finding propagation, unknown dependencies, and dependency cycles.

These package tests do not establish automatic invocation or persistence by
the orchestration runtime. That integration must be tested separately.

## MC-07 — Recommendation and Action Lifecycle Tests

Tests cover recommendation generation status values, finding-reference
integrity, duplicate action IDs, allowed and rejected action transitions,
completion confirmation, blocker resolution, and preservation of status
history.

Tests also verify that user confirmation does not imply external execution
verification. Persistent saving and external action execution remain
separate capabilities and require their own authorization and integration
tests.

## MC-08 — Intent and Workflow Tests

Tests cover low-confidence clarification, clarification-reason requirements,
selected primary workflow traceability, primary/supporting separation,
instruction-load evidence, execution evidence, and cases where instructions
were loaded but not executed.

Tests must not treat the presence of a workflow instruction file or its
successful loading as proof of workflow execution. Runtime orchestration
requires separate integration tests.


## MC-09 — Output, Inspection, and Delivery Lifecycle Tests

The MC-09 package tests cover:

- Generation state requirements for pending, generated, partially generated,
  failed, and blocked outcomes.
- Partial-generation missing-section and limitation disclosure requirements.
- Failure reasons and references to existing error records.
- Structured inspection-attempt history, sequential numbering, duplicate
  attempt rejection, and configured attempt limits.
- Structured correction events and inspection-attempt/finding references.
- Material correction revalidation through the MC-06 finding lifecycle helper.
- Non-material corrections that must not claim evidence revalidation.
- Delivery eligibility, inspection-history matching, stale-finding rejection,
  and delivery confirmation evidence.
- Partial delivery requirements for identifying undelivered sections.

The latest full package regression recorded for this work is 178 passing
tests in the WSL/Linux environment with Python 3.14.4.

These are package-level schema and helper tests. They do not prove that a host
orchestration runtime automatically invokes the helpers, persists lifecycle
history, generates every declared format, or performs external delivery.
Those capabilities require separate runtime integration and end-to-end tests.

## MC-10 — Cleanup Lifecycle Tests

The MC-10 package tests cover:

- Individual cleanup resources within temporary-file, temporary-copy, and
  processing-data groups.
- Unique cleanup resource IDs and duplicate-resource rejection.
- Append-only cleanup attempt records, unique attempt IDs, and sequential
  attempt numbering.
- Attempt outcomes for success, partial success, failure, and unavailability.
- Separate verification records linked to the latest cleanup attempt.
- Rejection of verification for unknown or failed attempts.
- Evidence-reference requirements for verified cleanup.
- Resource-level status transitions distinguishing completed,
  partially-completed, failed, unavailable, and attempted-unverified outcomes.
- Aggregate cleanup status and integrity checks.
- Schema constraints for partial, failed, unavailable, and unverified cleanup.

The MC-10 targeted test run passed 72 tests. The full package regression
passed 204 tests in 33.110 seconds using
`python -m unittest discover -s tests -q` in WSL/Linux with Python 3.14.4.

These are package-level schema and helper tests. The cleanup lifecycle helper
records cleanup outcomes; it does not itself delete filesystem resources,
perform secure erasure, or delete data held by external AI providers.
Automatic host-runtime invocation, persistent lifecycle history, actual
host-controlled cleanup execution, and provider-side retention controls
require separate integration and end-to-end verification.

## MC-12 — Security Regression Results

The canonical project test command is:

`python -m unittest discover -s tests -v`

Recorded result: **298 tests passed, 0 failures, 0 errors**.

The regression includes the security detection, lifecycle, redaction, prompt-injection, and shared-context schema tests, together with the existing project tests.

A malformed-PDF test emits the non-fatal `pypdf` warning `EOF marker not found`; that test passes. The warning is retained rather than suppressed.

The repository-root command `python -m unittest discover -v` also discovers a root-level duplicate extraction test module whose CLI subprocess path resolves incorrectly. The canonical `-s tests` suite runs the intended project tests and passes. The root-level discovery issue remains separately identified and is not represented as a passing test run.

Test results validate the tested package behavior. They do not establish prompt-injection prevention, original-file redaction, or live orchestrator pause enforcement.

<!-- MC-13: SECURITY MONITORING -->
## MC-13 — Monitoring Tests and Test Environment Evidence

The monitoring implementation is tested in
`tests/test_security_monitoring.py`. Shared-context integration is tested
against `tests/test_shared_context_schema.py`.

The targeted combined regression run completed with 83 tests passing:
20 monitoring helper tests, 5 monitoring/schema integration tests and
58 existing shared-context schema tests.

The captured test environment is retained as repository-side evidence at
`references/MC-13-TEST-ENVIRONMENT.json`. This JSON snapshot is intentionally
not included in the Agensi candidate archive. The included
`scripts/test_environment.py` prints a fresh environment snapshot as JSON to
standard output; it does not write that JSON file automatically.

Captured environment:

- Python: CPython 3.14.4
- Operating system: Linux under WSL2
- jsonschema: 4.26.0
- pypdf: 7.4.2
- openpyxl: 3.1.5
- python-docx: 1.2.0
- python-pptx: 1.0.2

The environment snapshot SHA-256 is:

`6946df7747b343d7294413d9571c14137ae3aae73542e9bc83aa7d4626817193`

The complete canonical regression was subsequently executed on
2026-12-29 using `python -m unittest discover -s tests -v`.

Result: **323 tests passed, 0 failures, 41.726 seconds.**

The test evidence distinguishes implemented package helpers from automatic
runtime controls that have not yet been integrated or verified.

## Follow-up Verification — 31 December 2026

At this 31 December 2026 checkpoint, the 458/458 run was the latest working-tree regression then available and superseded earlier test-count checkpoints at that time. It is a dated historical result; subsequent canonical regression results are recorded in the later verification sections.

- Runtime regression: 99/99 passed.
- Cleanup lifecycle focused tests: 27/27 passed.
- Complete test suite: 458/458 passed, zero failures and errors.
- Python compile check: passed.
- Dependency check: no broken requirements.
- Git whitespace check: passed.
- Generated-output privacy scanning: independently integrated and regression-tested.
- Prompt-injection: real heuristic scanner-to-runtime blocking test passed.
- Native-first reading: native attempt, controlled Python fallback and explicit host-block behavior tested.

Production provider adapters and live host integration remain unverified.

## Gemini Adapter Verification — 31 December 2026

- Historical Phase F environment: Google GenAI SDK 3.12.0 was present at that time. The current repository manifest keeps the optional self-hosted SDK separate in `requirements-gemini.txt`, pinned to `google-genai==2.34.0`. These are distinct version references for different environments, not a typographical equivalence: the historical run does not verify behavior under the current 2.34.0 pin. Re-run the Phase F tests against the pinned version before claiming that pin is verified.
- GeminiHostAdapter implemented for intent classification, workflow execution,
  report generation and report inspection.
- Offline adapter tests: 9/9 passed.
- Fake-client end-to-end ActionLens pipeline test passed.
- Complete project regression: 467/467 passed.
- Python compile check: passed.
- Dependency check: no broken requirements.
- Git whitespace check: passed.

No live Gemini API request was performed. API credentials were not configured.
Delivery, native document reading and cleanup remain unsupported by this
Gemini adapter and require separately verified host integration.
Production provider verification and release approval remain pending.

## Recommendation Integrity Integration — 31 December 2026

The combined document-integrity validator now invokes recommendation/action integrity validation through `scripts/recommendation_lifecycle.py`.

The integrated checks validate recommendation and action identifiers, references to known findings, allowed statuses, and explicit user confirmation for actions marked completed.

Verification evidence:
- Focused regression: 50/50 passed.
- Complete project regression: 471/471 passed in 113.038 seconds.
- Python compile check: passed.
- Dependency check: no broken requirements.
- Git whitespace check: passed.
- Environment: WSL/Linux, CPython 3.14.4.

Four integration tests were added in `tests/test_document_integrity.py`. The existing multi-document test fixture was updated to include the required recommendations section.

These results establish package-level validation integration, not production host integration or external action execution.


## Phase F — Gemini Provider Authorization and Durable Store Verification (31 December 2026 historical checkpoint)

The repository package includes a Gemini-specific `GeminiHostAdapter` and a
`ProviderAuthorizationStore` protocol with in-memory and SQLite implementations.

Verified package behavior:

- A Gemini API operation without a valid provider acknowledgement is blocked
  before the SDK request.
- The disclosure reference is bound to the configured model and runtime
  session, consumed once, and rejected on replay or expiry.
- The runtime scans the original request fields and extracted document text;
  the adapter performs a last-mile selected-pattern scan of the serialized
  outbound payload.
- The SQLite backend stores only the disclosure-reference digest and uses
  atomic state transitions. Tests cover shared store instances, concurrency,
  and separate processes sharing one database file.
- Store errors fail closed. Runtime finalization revokes the session
  authorization.

Verification evidence captured at the 31 December 2026 Phase F checkpoint:

- Focused provider/runtime regression: 72/72 passed in 31.333 seconds.
- Canonical full-package regression: 506/506 passed in 116.188 seconds.
- `python -m compileall -q scripts tests`: passed.
- `python -m pip check`: no broken requirements.
- `git diff --check`: passed.
- Git commits `7727823` and `959b7b5` pushed to `main`.

Verification boundary:

- Fake-client tests do not establish a live Gemini API request.
- The host must display the disclosure, authenticate the user and record the
  affirmative action; the package cannot prove a UI click from an event actor.
- SQLite coordinates only workers sharing the same persistent database file.
  Separate hosts need a shared transactional backend.
- This adapter does not enforce transfers made by other providers or host-owned
  network clients.
- The current Agensi v1.4 listing has not been updated with the Phase F adapter
  or store. Agensi's isolated-script model means the multi-module runtime must
  not be described as directly executable there.

## Latest Regression — 1 January 2027

- Canonical command: `python -m unittest discover -s tests -q`.
- Result: 507/507 tests passed, 0 failures, and 0 errors in 138.716 seconds.
- Environment: WSL/Linux, CPython 3.14.4, repository `.venv`.
- This run followed the AGL-01 and AGL-02 corrections. The additional
  regression test verifies byte-for-byte identity between the root and
  package Shared Context schema files.
- Focused Shared Context and provider-processing schema regression: 69/69
  tests passed in 0.390 seconds.

This is user-reported local package test evidence. It does not establish live
Gemini API behavior, Claude compatibility, Agensi host integration, or
production execution of the complete fifteen-stage contract.
