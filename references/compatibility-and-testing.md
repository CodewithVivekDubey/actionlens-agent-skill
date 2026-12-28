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

The Python extraction engine currently requires:

- Python 3.14.4 as the tested development environment.
- `pypdf==7.4.2`
- `python-docx==1.2.0`
- `openpyxl==3.1.5`
- `python-pptx==1.0.2`

All four dependencies are currently imported at module level.

Therefore, all listed packages are required to execute the current extraction script, regardless of the input format.

Dependencies must be declared in `requirements.txt`.

Their availability must be checked before extraction.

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
- JSON output structure.
- Error handling.

The current automated extraction test suite has passed 42 tests.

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
- Failed or blocked tests.

Compatibility must be reported for the actual tested configuration.

Successful testing in one host does not establish compatibility with every other host.

## 20. Implementation and Testing Status

### Currently Verified

- Python extraction engine.
- Seven document formats.
- Standalone JSON CLI.
- Automated extraction tests: 42 passed.
- Basic file validation and archive safety checks.

### Architecture Defined; Implementation or Integration Testing Pending

- Hybrid capability detection.
- Native-first access and intelligent fallback.
- Ten-workflow orchestration.
- Shared context runtime.
- Automated evidence validation.
- Comprehensive security controls.
- Multi-document orchestration.
- End-to-end host integrations.

These features must not be represented as fully tested until their implementations and tests are complete.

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