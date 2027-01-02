# ActionLens — System Architecture

## 1. Purpose

This document describes the overall system architecture of ActionLens, a document intelligence agent skill.

It explains the major architectural components, their responsibilities, interactions, execution strategy, and the principles governing document processing.

ActionLens is designed to analyze user-provided documents by understanding the user's objective, selecting an appropriate analysis workflow, extracting and validating evidence, identifying important findings, and generating structured recommendations.

The architecture supports two different execution environments:

- Chat-based AI assistants.
- Coding and agent environments with local file access and Python execution.

The architecture is designed to adapt to the capabilities exposed by the current host rather than assuming that every environment provides identical functionality.

**Implementation status:** The document extraction engine, Shared Context runtime, host-capability detection, and a partial executable runtime pipeline are implemented and tested. A Gemini-specific host adapter now enforces disclosure/session/model-bound authorization and last-mile payload scanning through an injected authorization store; its offline behavior is covered by fake-client tests. The SQLite store supports durable atomic consumption only for processes sharing one persistent database file. Live Gemini API execution, authenticated host UI integration, multi-host storage, complete fifteen-stage automation, and compatibility verification across external platforms remain unverified.

---

## 2. Architectural Goals

ActionLens architecture follows these goals:

1. **Host Independence:** Support different AI environments through capability-aware execution.
2. **Reliable Document Processing:** Validate document access, extraction, and content before analysis.
3. **Intent-Aware Analysis:** Prioritize the user's objective rather than selecting a workflow based only on document format or topic.
4. **Evidence-Based Findings:** Connect important findings to identifiable document evidence.
5. **Privacy by Design:** Integrate security and privacy checks throughout document processing.
6. **Structured Execution:** Maintain a consistent execution pipeline and shared context.
7. **Failure Transparency:** Preserve errors, warnings, limitations, and partial-processing results.
8. **Extensibility:** Allow additional workflows, document formats, and capabilities without redesigning the entire system.
9. **Multi-Document Support:** Process multiple documents independently while supporting cross-document analysis when appropriate.
10. **Honest Capability Reporting:** Never claim that an unavailable or unverified capability was used.

---

## 3. High-Level Architecture

ActionLens is organized into cooperating architectural components.

```text
                    USER
                     |
                     v
          +------------------------+
          |   Input & Request      |
          |      Handling          |
          +------------------------+
                     |
                     v
          +------------------------+
          |   Host Environment     |
          |   & Capability Check   |
          +------------------------+
                     |
                     v
          +------------------------+
          | Security & Privacy     |
          |       Layer            |
          +------------------------+
                     |
                     v
          +------------------------+
          |   Document Access      |
          |      Manager           |
          +------------------------+
                     |
                     v
          +------------------------+
          | Content Extraction     |
          |      Engine            |
          +------------------------+
                     |
                     v
          +------------------------+
          | Content Validation     |
          +------------------------+
                     |
                     v
          +------------------------+
          | Intent Detection &     |
          | Workflow Selection     |
          +------------------------+
                     |
                     v
          +------------------------+
          |   Analysis Engine      |
          +------------------------+
                     |
                     v
          +------------------------+
          | Evidence Validation    |
          +------------------------+
                     |
                     v
          +------------------------+
          | Recommendations &      |
          | Action Planning        |
          +------------------------+
                     |
                     v
          +------------------------+
          | Output Generation      |
          +------------------------+
                     |
                     v
          +------------------------+
          | Output Inspection      |
          +------------------------+
                     |
                     v
          +------------------------+
          | Final Output Delivery  |
          +------------------------+
                     |
                     v
          +------------------------+
          | Cleanup & Session      |
          | Closure                |
          +------------------------+
```

Security and privacy controls operate across the pipeline. The diagram shows their major position but does not imply that security checks occur only at one stage.

The detailed execution sequence is documented in `execution-contract.md`.

---

## 4. Host Environment Architecture

ActionLens targets two major execution environments.

### 4.1 Chat-Based AI Assistants

Examples of target environments:

- ChatGPT
- Claude
- Gemini

These environments may provide native document-reading or attachment-processing capabilities.

Expected execution approach:

1. Receive the user's request and document.
2. Check whether document content is accessible through the current host.
3. Use native document reading when available and sufficient.
4. Use another safe access method if native reading is unavailable or incomplete.
5. Perform analysis using the capabilities actually exposed by the host.
6. Generate and inspect the report.

Important considerations:

- Native document reading is not guaranteed on every platform.
- Attachment availability does not automatically guarantee complete content access.
- Python execution and local file access may not be available.
- Host-specific limitations must be disclosed.
- ActionLens must not claim that its Python extraction script was executed when native reading was used instead.

### 4.2 Coding and Agent Environments

Examples of target environments:

- Codex
- Claude Code
- Cursor

These environments may provide:

- Local file access.
- Python execution.
- Terminal access.
- Access to installed dependencies.

Expected execution approach:

1. Check the available runtime and file permissions.
2. Verify Python and required dependencies when Python extraction is needed.
3. Validate the requested file.
4. Execute the extraction script when appropriate.
5. Validate extracted content.
6. Continue through the analysis pipeline.

Local file access must remain restricted to files authorized by the user.

### 4.3 Host Compatibility Principle

The above platforms are target environments, not automatically verified compatible integrations.

Each environment must be tested independently for:

- Skill loading.
- Supporting file access.
- Native document reading.
- Local file access.
- Python execution.
- Dependency availability.
- Structured output generation.
- Cleanup capabilities.

Compatibility levels are defined in `system-requirements.md`.

---

## 5. Hybrid Capability Detection

ActionLens uses a hybrid capability detection approach.

It checks four core capabilities:

| Capability | Purpose |
|---|---|
| Native Document Reading | Determines whether the host can expose document content directly. |
| Local File Access | Determines whether authorized local files can be accessed. |
| Python Execution | Determines whether Python scripts can run. |
| Required Dependencies | Determines whether the extraction engine's dependencies are available. |

### 5.1 Capability States

Each capability receives one of three states:

| State | Meaning |
|---|---|
| `available` | Availability has been established through evidence. |
| `unavailable` | The capability is known not to be available. |
| `unknown` | Availability cannot currently be established. |

Rules:

- Unknown must never be treated as available.
- Capability decisions must be based on evidence.
- A failure in one capability must not unnecessarily stop processing when another safe method is available.
- Capability information must be preserved in the shared context.

### 5.2 Capability Independence

Capabilities are evaluated independently.

For example:

- Native document reading may work without Python.
- Python may be available while native document reading is unavailable.
- Local file access may exist while required dependencies are missing.
- A host may support pasted text but neither native reading nor Python extraction.

ActionLens must select a processing method based on the actual combination of available capabilities.

---

## 6. Document Access Architecture

The architecture defines a native-first access strategy with controlled fallback. The package runtime implements a native-reading attempt through a configured HostAdapter, followed by Python extraction when native reading is unavailable or insufficient and the required capabilities are available. Explicit host denial prevents fallback. This behavior has been exercised with test HostAdapters; it does not establish a live native-reading integration with Agensi, Gemini, Claude, or another external host. Production host-specific integration remains pending.

### 6.1 Access Priority

The preferred order is:

1. Native document reading.
2. Python-based extraction.
3. User-provided pasted text.
4. Stop processing and explain the limitation if no safe access method is available.

### 6.2 Native-First Processing

When the host exposes document content:

- Use native reading first.
- Check whether the accessible content is sufficient for the requested analysis.
- Preserve available document structure and source references.
- Record limitations when only partial content is accessible.

### 6.3 Intelligent Fallback

If native reading is unavailable or insufficient:

- Check whether local file access is available.
- Check whether Python execution is available.
- Check whether all required dependencies are available.
- Use the extraction engine only when the required conditions are satisfied.

If Python extraction cannot be used, ActionLens may request pasted text.

### 6.4 Access Integrity

ActionLens must:

- Process only authorized documents.
- Avoid unnecessary directory or file scanning.
- Never modify the original document without permission.
- Preserve document identity and source references.
- Record access failures and partial access.
- Never claim successful document analysis when content was not actually accessible.

---

## 7. Content Extraction Architecture

The extraction engine is responsible for converting supported documents into accessible text and structured content.

### 7.1 Supported Formats

The current Python extraction engine supports:

| Format | Extension |
|---|---|
| PDF | `.pdf` |
| Microsoft Word | `.docx` |
| Plain Text | `.txt` |
| Markdown | `.md` |
| Microsoft Excel | `.xlsx` |
| Comma-Separated Values | `.csv` |
| Microsoft PowerPoint | `.pptx` |

The extractor is a separate component from the AI analysis engine.

### 7.2 Extraction Responsibilities

The extraction component must:

- Validate file existence and supported format.
- Apply file size and archive limits.
- Validate file signatures and document structure.
- Detect encrypted or invalid documents where supported.
- Extract accessible text and structured content.
- Preserve source references wherever supported.
- Return structured extraction results.
- Report extraction errors and warnings.

### 7.3 Extraction Limitations

Current limitations include:

- No OCR for scanned PDFs.
- No OCR for embedded document images.
- Formula cells are extracted as formula text; formulas are not calculated and cached results are not read or verified.
- Recognized unsupported PowerPoint shapes are reported, but their visual or embedded content is not interpreted. Speaker notes and visual layout are not extracted.
- Complex DOCX formatting, comments, and tracked changes are not guaranteed to be fully represented.
- CSV formatting is not preserved; UTF-8 decoding failures may use a recorded CP1252 or Latin-1 fallback.
- CSV formatting and presentation details are not preserved.

Native AI document-reading capabilities may expose additional content, depending on the host. This must not be confused with the Python extractor's supported functionality.

---

## 8. Workflow Architecture

ActionLens contains ten specialized analysis workflows.

| Workflow | Primary Purpose |
|---|---|
| Student Opportunity | Analyze scholarships, internships, admissions, and student opportunities. |
| Resume & Career | Review resumes, job descriptions, career documents, and applications. |
| Research & Technical | Analyze research papers, technical documentation, and reports. |
| Education & Study | Understand educational material, notes, and study documents. |
| Financial & Business | Review financial documents, business reports, and related information. |
| Legal Agreements | Examine agreements, contracts, clauses, and potential concerns. |
| Privacy & Terms | Analyze privacy policies, terms of service, and data practices. |
| Data & Spreadsheet | Interpret tabular data, spreadsheets, and structured datasets. |
| Presentation | Analyze presentations and slide-based documents. |
| General | Handle document requests that do not fit another specialized workflow. |

### 8.1 Workflow Selection

Workflow selection considers:

- The user's explicit request.
- The user's intended objective.
- Accessible document content.
- Relevant document context.
- Workflow selection confidence.

### 8.2 Selection Rules

1. Explicit user intent has priority over inferred document topic.
2. Document format alone must not determine the workflow.
3. Select one primary workflow.
4. Select a supporting workflow only when it provides meaningful additional value.
5. Ask for clarification when medium-confidence ambiguity materially affects workflow selection; for low confidence, clarification is mandatory.
6. Record the selection reason in shared context.

### 8.3 Workflow Confidence

| Confidence | Action |
|---|---|
| `high` | Select the workflow automatically. |
| `medium` | Ask for clarification when ambiguity materially affects workflow selection. Otherwise, state the assumption and proceed. |
| `low` | Ask for clarification before workflow-specific analysis. |

These confidence levels represent qualitative assessment, not statistical probabilities.

### 8.4 Workflow Independence

Each workflow should define its own:

- Analysis objectives.
- Relevant information to extract.
- Important findings.
- Domain-specific risks.
- Missing information.
- Recommendations.
- Expected report structure.

Workflows should use shared architecture and common evidence standards rather than implementing separate document-processing pipelines.

---

## 9. Shared Context Architecture

ActionLens uses a **Single Shared Context** architecture.

A common structured context carries information between execution stages.

Instead of maintaining unrelated state objects for every component, stages update their designated sections within the shared context.

### 9.1 Shared Context Sections

The context contains the following sections:

1. Session
2. Request
3. Documents
4. Host Capabilities
5. Security
6. Access
7. Extraction
8. Validation
9. Intent
10. Workflow
11. Analysis
12. Evidence
13. Recommendations
14. Output
15. Inspection
16. Delivery
17. Cleanup
18. Errors

### 9.2 Context Responsibilities

The shared context must:

- Preserve the original user request.
- Track each document independently.
- Store capability detection results.
- Preserve extraction results and warnings.
- Maintain findings and evidence references.
- Separate raw evidence from AI interpretation.
- Record workflow decisions and their reasons.
- Track processing errors and limitations.
- Maintain independent processing statuses.
- Avoid unnecessary duplication of sensitive content.

### 9.3 Stage Ownership

Each execution stage is responsible for updating its designated context sections.

A stage must not silently overwrite unrelated information or remove evidence and warnings produced by earlier stages.

Detailed fields and the illustrative JSON structure are documented separately in `shared-context-schema.md`.

---

## 10. Analysis and Evidence Architecture

The analysis engine transforms validated document content into structured findings.

It covers five major areas:

1. Facts and information extraction.
2. AI interpretation and reasoning.
3. Evidence-based findings.
4. Missing information and contradictions.
5. Recommendations and action items.

### 10.1 Raw Evidence and AI Interpretation

These must remain separate.

**Raw Evidence:**

Information directly extracted from the accessible document, with source references.

**AI Interpretation:**

Reasoning, explanations, conclusions, and assessments derived from document evidence.

An interpretation must not be presented as a direct document statement.

### 10.2 Finding-Level Evidence Mapping

Every important finding should contain:

| Field | Purpose |
|---|---|
| `claim` | The finding or statement. |
| `type` | Fact, interpretation, risk, recommendation, missing information, or contradiction. |
| `evidence` | A short supporting excerpt. |
| `source_references` | References to the relevant document locations. |
| `reasoning` | Explanation of how the finding was derived. |
| `confidence` | High, medium, or low. |
| `limitations` | Relevant uncertainty or processing limitations. |

### 10.3 Source References

Source references should reflect the document format.

Examples:

- PDF: Page number.
- DOCX: Paragraph, table, or cell.
- XLSX: Sheet and cell or range.
- CSV: Row and column.
- PPTX: Slide or table cell.
- TXT and Markdown: Line or section.

### 10.4 Evidence Validation

Evidence validation checks whether findings are supported by the extracted document content.

Possible validation statuses:

- `supported`
- `partially_supported`
- `unsupported`
- `conflicting`
- `unverifiable`

Evidence validation does not establish external factual truth.

When external verification has not been performed, conclusions must be described as statements supported by the document, not independently verified facts.

Detailed rules are documented in `evidence-validation.md`.

---

## 11. Missing Information and Contradiction Architecture

ActionLens treats missing information and contradictions as separate analysis categories.

### 11.1 Missing Information

Missing information is classified as:

- `required_information_missing`
- `incomplete_information`
- `unclear_information`

A missing-information finding means that the information was not found in the accessible document content. It does not prove that the information does not exist elsewhere.

### 11.2 Contradictions

When two or more document statements conflict, ActionLens must:

- Identify the conflicting statements.
- Preserve references to both sources.
- Explain the nature of the conflict.
- Avoid arbitrarily selecting one statement as correct.
- Recommend verification when appropriate.

### 11.3 Severity

Missing information and contradictions may have context-dependent severity:

- `high`
- `medium`
- `low`

Severity and confidence are separate attributes.

---

## 12. Recommendations Architecture

Recommendations are derived from findings, evidence, and the user's objective.

### 12.1 Recommendation Categories

- Immediate Action
- Information Required
- Verification Required
- Risk Prevention
- Improvement

### 12.2 Priority Levels

- `high`
- `medium`
- `low`

### 12.3 Action Item Structure

Each action item should contain:

- `action`
- `reason`
- `priority`
- `related_findings`
- `deadline`
- `required_information`
- `status`
- `persistence_authorized`
- `persistence_status`

Action statuses:

- Pending
- Completed
- Blocked

Persistence statuses:

- `not_requested`
- `authorized`
- `saved`
- `failed`
- `not_applicable`

### 12.4 Recommendation Rules

- Recommendations must be connected to relevant findings.
- Do not invent deadlines or missing values.
- Clearly label unverified recommendations.
- Action items may be generated and presented without persistent storage.
- Require an explicit user request before saving action items persistently.
- Document analysis or recommendation generation does not imply saving authorization.
- Record saving authorization separately from the actual persistence result.
- Never claim successful persistence without verification.
- Preserve the user's original objective.
- Do not mark an action as completed without user confirmation.
- Apply appropriate limitations in sensitive domains.

---

## 13. Security and Privacy Architecture

Security and privacy are cross-cutting architectural components.

They are not limited to one workflow or one execution stage.

### 13.1 Security Layers

The security architecture includes:

1. Pre-access file security checks.
2. Post-access sensitive information detection.
3. Prompt injection and malicious instruction detection.
4. Risk classification.
5. Redaction, restriction, or user review.
6. Safe document processing.
7. Output privacy inspection.
8. Temporary data cleanup.

Security monitoring remains active throughout processing.

### 13.2 Pre-Access Checks

Before accessing document content, validate:

- File type.
- File size.
- File signature.
- Archive integrity.
- Suspicious document structures.
- Encryption and required document components where supported.

### 13.3 Post-Access Checks

After content becomes accessible, inspect for:

- Sensitive personal information.
- Authentication secrets.
- Financial credentials.
- Third-party personal information.
- Malicious or embedded instructions.
- Potential prompt injection.

### 13.4 Protection Levels

**Standard Protection**

- Sensitive information detection.
- Privacy warnings.
- Data minimization.
- Masking unnecessary details.
- Output inspection.
- Temporary data cleanup where supported.

**High-Risk Protection**

For passwords, OTPs, API keys, authentication secrets, and highly sensitive financial credentials:

- Pause processing when necessary.
- Warn the user without repeating the sensitive value.
- Explain what should be removed or redacted.
- Request user review.
- Continue only when processing is safe and necessary.

### 13.5 Redaction Modes

- Detect
- Redact
- Restrict

Redacted text should use `[REDACTED]`.

The original document must not be modified without permission.

Text masking alone must not be described as complete file redaction when underlying PDF or image data may remain recoverable.

### 13.6 AI Host Privacy

ActionLens must not assume that every AI provider has identical data-handling or retention policies.

Users must be informed that the host AI service may receive or process document content.

ActionLens must not claim control over provider-side retention, deletion, or security mechanisms unless the host explicitly exposes and verifies those controls.

Detailed controls are documented in `security-and-privacy.md`.

### 13.7 Provider Processing Lifecycle

The `security.provider_processing` record captures disclosure status,
processing route, transfer-control boundary, assessment timing, transfer
status, evidence references, warnings, and lifecycle history.

The Gemini-specific runtime now connects this lifecycle to the actual
`GeminiHostAdapter` API boundary. Before outbound model requests, the runtime
assesses request fields and extracted documents; the adapter also scans the
serialized outbound payload and fails closed without a valid, one-time,
model-bound and runtime-session-bound authorization. The authorization store
supports in-memory use for tests/single-process development and a durable
SQLite backend for processes sharing one persistent database file.

This does not authenticate the host UI, prove that the disclosure was actually
shown or accepted, provide legal consent, control provider-side retention, or
enforce transfers made by other adapters or host-managed services. Live
Gemini API execution remains unverified. Host-managed processing must retain
an explicit control limitation.


---

## 14. Multi-Document Architecture

ActionLens supports processing multiple documents within a single user request.

### 14.1 Document Isolation

Each document must have a unique identity.

The system must maintain separate:

- Document metadata.
- Access results.
- Extraction results.
- Validation results.
- Security findings.
- Evidence references.
- Processing errors.

Evidence from one document must not accidentally be attributed to another document.

### 14.2 Cross-Document Analysis

When requested or useful, ActionLens may compare information across documents.

Examples:

- Comparing two agreements.
- Comparing a resume against a job description.
- Comparing multiple research papers.
- Comparing financial reports.

Cross-document findings must preserve references to every relevant source.

### 14.3 Partial Processing

Failure of one document should not automatically prevent analysis of other successfully accessible documents.

The final report must disclose:

- Successfully processed documents.
- Partially processed documents.
- Failed documents.
- Relevant limitations.

---

## 15. Error Handling and Recovery Architecture

ActionLens must propagate errors instead of silently converting failures into successful results.

### 15.1 Error Categories

Examples include:

- Unsupported file format.
- Missing or inaccessible file.
- File validation failure.
- Missing dependencies.
- Python execution failure.
- Extraction failure.
- Incomplete or corrupted content.
- Evidence validation failure.
- Security restriction.
- Output inspection failure.
- Cleanup failure.

### 15.2 Error Handling Principles

1. Record errors in shared context.
2. Preserve warnings from earlier stages.
3. Identify the affected document and processing stage.
4. Avoid exposing secrets or unnecessary personal information in error messages.
5. Continue independent processing when safe.
6. Retry only when a meaningful recovery path exists.
7. Disclose partial results and limitations.
8. Never report success when a required stage has failed.
9. Critical errors must declare their impact scope and corresponding processing restriction. Apply restrictions proportionately to the affected document, stage, or session; severity alone must not imply session-wide termination.

### 15.3 Revalidation

If a material finding is corrected or changed after evidence validation, the affected evidence must be validated again before delivery.

---

## 16. Output and Processing Status Architecture

ActionLens maintains separate statuses for report generation, inspection, delivery, and cleanup.

These statuses must not overwrite one another.

### 16.1 Generation Status

`generation_status` records the report generation state.

Possible values:

- `pending`
- `generated`
- `partially_generated`
- `failed`
- `blocked`

### 16.2 Inspection Status

`inspection_status` records whether the generated report passed quality and privacy inspection.

Possible values:

- `pending`
- `passed`
- `passed_with_warnings`
- `needs_revision`
- `blocked`

### 16.3 Delivery Status

`delivery_status` records whether the inspected report was delivered.

Possible values:

- `pending`
- `delivered`
- `partially_delivered`
- `blocked`
- `failed`

### 16.4 Cleanup Status

`cleanup_status` records the aggregate cleanup result.

Possible values:

- `pending`
- `completed`
- `partially_completed`
- `attempted_unverified`
- `not_required`
- `unavailable`
- `failed`

Each cleanup group contains an `items` array. Every resource records its
identity, type, current cleanup status, append-only `attempt_history`, and
`verification_history`.

A cleanup attempt records a unique attempt ID, sequential attempt number,
timestamp, operation, method, result, details, and an optional error ID.
Attempt results are `succeeded`, `partially_succeeded`, `failed`, or
`unavailable`.

A separate verification record identifies the attempt being checked,
records its timestamp, status, method, and evidence reference. Verification
statuses are `verified`, `not_verified`, or `unavailable`. A verified record
requires an evidence reference and must refer to the latest applicable attempt.

Resource states distinguish successful but unverified attempts from verified
completion. A verified successful attempt produces `completed`; a verified
partial attempt produces `partially_completed`. Failed and unavailable
attempts must not be represented as completed.

The aggregate cleanup status must reflect the individual resource outcomes.
Mixed outcomes must not be reported as blanket success. Provider retention
disclosure is informational and does not establish provider-side deletion.

ActionLens must not claim secure deletion merely because a temporary file was
removed. Normal deletion does not establish secure erasure.

### 16.5 Report Structure

Depending on the user's request and selected workflow, the report may include:

1. Executive Summary.
2. Key Findings.
3. Detailed Analysis.

### 16.6 Generation Completeness and Failure Records

Generation state is independent of inspection and delivery state.

- `pending`: no generated format or generation timestamp is claimed.
- `generated`: an actual output type and generation timestamp are recorded.
- `partially_generated`: the generated output is accompanied by non-empty
  missing-section details and disclosed limitations.
- `failed` or `blocked`: a failure reason and references to existing error
  records are required. These states must not claim an actual generated format.

`generation_error_ids` references error IDs in `errors.items`. The integrity
helper checks that these references resolve. Schema format labels do not prove
that an export format is implemented or supported.

### 16.7 Inspection Attempt Lifecycle

Every inspection is an append-only record in `inspection_history`.

An inspection attempt records:

- Unique inspection attempt ID and sequential attempt number.
- Inspection timestamp and trigger.
- Inspection outcome.
- Quality checks and privacy checks.
- Unsupported claims, detected issues, and required corrections.
- Limitations identified during inspection.

The package helper receives a configured `max_attempts` value. It rejects
duplicate or non-sequential attempts and prevents the configured limit from
being exceeded. The limit is configuration-driven rather than a universal
hard-coded retry count.

### 16.8 Correction and Finding Revalidation

Every correction application event is appended to `correction_history` and
references its inspection attempt.

The event records correction identity, description, application status,
affected finding IDs, material-change classification, and revalidation state.

Applied or partially applied material claim/evidence changes trigger the
MC-06 finding lifecycle helper. Affected findings and their dependent findings
are marked for revalidation. Non-material corrections, such as formatting
changes, must not trigger or claim evidence revalidation.

A correction record does not itself prove that evidence has been successfully
revalidated. A subsequent validation attempt must be recorded separately.

### 16.9 Delivery Eligibility and Confirmation

Delivery validation requires a generated or partially generated output, a
matching latest inspection history record with status `passed` or
`passed_with_warnings`, no outstanding reinspection requirement, no failed or
partially applied corrections, and no findings awaiting revalidation.

Every confirmed delivery is represented in `delivery_confirmation_history`
with a confirmation ID, timestamp, method, and evidence reference.

A partial-delivery confirmation must identify undelivered sections. A
fully-delivered confirmation must have no undelivered sections.

These package contracts and helper tests do not establish automatic runtime
invocation, persistence, or external delivery integration.
4. Evidence and References.
5. Missing Information.
6. Contradictions.
7. Risk Assessment.
8. Recommendations.
9. Action Plan.
10. Limitations.

Not every report requires every section.

Chat-based reporting is the primary output. Other export formats must be treated as optional capabilities until implemented and tested.

---

## 17. Architectural Principles and Safeguards

The following principles apply across components.

| Principle | Architectural Requirement |
|---|---|
| Privacy by Design | Minimize unnecessary collection, processing, and exposure of personal information. |
| Least Privilege | Access only files and capabilities required for the user's request. |
| Evidence Traceability | Maintain source references for important findings. |
| Separation of Concerns | Keep extraction, analysis, validation, and output responsibilities distinct. |
| Fail Safely | Stop or restrict unsafe processing rather than silently continuing. |
| Capability Transparency | Report only capabilities that are actually available. |
| Error Propagation | Preserve failures, warnings, and limitations across stages. |
| Data Minimization | Avoid unnecessary copies and repeated storage of raw content. |
| Multi-Document Isolation | Keep each document's data and evidence distinguishable. |
| User Control | Obtain permission before modifying originals or taking consequential actions. |
| Honest Reporting | Clearly distinguish document facts, AI interpretation, and external verification. |

---

## 18. Extensibility

The architecture is designed to support future expansion.

Potential extensions include:

- Additional document formats.
- OCR for scanned documents.
- Image and chart understanding.
- More specialized analysis workflows.
- External information verification.
- Additional report export formats.
- Improved runtime and dependency management.
- Host-specific integration adapters.

New functionality must follow existing security, evidence, validation, and capability-transparency requirements.

Future capabilities must not be described as implemented until they have been developed and tested.

---

## 19. Component Implementation Status

The architecture includes both implemented components and planned components.

| Component | Current Status |
|---|---|
| Python Document Extraction Engine | Implemented and tested. |
| PDF Extraction | Implemented and tested. |
| DOCX Extraction | Implemented and tested. |
| TXT Extraction | Implemented and tested. |
| Markdown Extraction | Implemented and tested. |
| XLSX Extraction | Implemented and tested. |
| CSV Extraction | Implemented and tested. |
| PPTX Extraction | Implemented and tested. |
| JSON Extraction CLI | Implemented and tested. |
| Basic File Validation | Implemented in the extraction engine. |
| Extraction Error Handling | Implemented and tested. |
| Ten Workflow Definitions | Ten instruction files are present. Runtime loads selected instructions and delegates execution to a configured host adapter; a Gemini-specific adapter is included, while other provider adapters are not. |
| Hybrid Capability Detection | Implemented in scripts/runtime_capabilities.py and tested; reports local capabilities, not external-host compatibility. |
| Native-First Access Orchestration | Partially implemented through the runtime HostAdapter pipeline: native-reading attempt, controlled Python fallback, and explicit-denial handling are covered by test-adapter tests. Production host-specific native-reading integration remains unverified. |
| Shared Context Runtime | Implemented in scripts/runtime_context.py; creates, updates and validates the 18-section Shared Context. |
| Complete Fifteen-Stage Orchestration | Partial executable runtime pipeline implemented; the full 15-stage contract is not yet automated. |
| Evidence Validation Engine | Integrity validators and lifecycle checks implemented; autonomous claim-to-source evidence validation is not integrated. |
| Sensitive Data Detection | Selected-pattern scanning implemented and invoked during runtime document preparation; coverage remains incomplete. |
| Provider Processing Lifecycle Records | Connected to Gemini runtime authorization and outbound API operations; other host/provider transfers are not automatically controlled. |
| Provider Upload Integration and Runtime Transfer Enforcement | Gemini model API calls have a tested fail-closed authorization boundary; live API execution and generic/other-provider transfer enforcement remain pending. |
| Prompt Injection Protection | Heuristic scanning is invoked during runtime preparation; prevention and host tool-execution enforcement remain unimplemented. |
| Redaction and Restriction | Extracted-text redaction helper implemented; automatic runtime redaction, original-file redaction and full restriction enforcement are not established. |
| Output Inspection and Delivery Lifecycle | Runtime adapter lifecycle for generation, inspection and authorized delivery implemented; independent selected-pattern scanning of generated report text runs before host inspection and blocks further inspection and delivery if sensitive patterns are detected or scanning fails. Comprehensive privacy scanning and real host delivery remain incomplete or adapter-dependent. |
| Multi-Document Orchestration | Multiple-document preparation and integrity validation supported; independent workflow isolation and scheduling remain unimplemented. |
| Cleanup Lifecycle Management | Runtime registry, cleanup invocation and verification contracts implemented; actual cleanup requires a configured host adapter. Secure deletion is not claimed. |
| Host Compatibility Testing | Local WSL/Linux CPython 3.14.4 regression verified (507 tests; 138.716 seconds; 2027-01-01 user-reported run). Live Gemini API, Agensi isolated-script package orchestration, Claude and other external hosts remain unverified. |

This table describes the implementation status at the time of writing and must be updated as development progresses.

---

## 20. Related Documentation

The following documents provide detailed specifications for individual architectural areas:

| Document | Purpose |
|---|---|
| `README.md` | Project overview, features, setup, and usage. |
| `SKILL.md` | Main agent instructions and execution behavior. |
| `references/system-requirements.md` | Host, runtime, dependency, file access, and compatibility requirements. |
| `references/execution-contract.md` | Detailed fifteen-stage execution contract. |
| `references/architecture.md` | Overall system architecture. |
| `references/shared-context-schema.md` | Shared context structure and data fields. |
| `references/evidence-validation.md` | Evidence mapping and validation rules. |
| `references/security-and-privacy.md` | Security, privacy, redaction, and data handling. |
| `references/compatibility-and-testing.md` | Host compatibility and testing strategy. |
| `references/document-support.md` | Supported formats, extraction behavior, and limitations. |

---

## 21. Architecture Completion Criteria

The architecture should be considered fully implemented only when:

- Host capability detection works as specified.
- Native-first access and fallback behavior are implemented.
- The shared context is implemented and maintained across stages.
- The fifteen-stage execution pipeline operates reliably.
- All ten workflows are integrated with workflow selection.
- Findings maintain traceable evidence.
- Evidence validation works as specified.
- Missing information and contradictions are handled correctly.
- Security and privacy controls are implemented and tested.
- Multi-document processing preserves document isolation.
- Errors and partial results are propagated correctly.
- Output generation, inspection, and delivery statuses remain independent.
- Cleanup behavior is implemented and accurately reported.
- Target host environments have been tested individually.

Passing extraction tests alone does not establish completion of the full ActionLens architecture.

---

## 22. Final Architecture Statement

ActionLens follows a modular, capability-aware, evidence-driven architecture with security and privacy integrated throughout its execution pipeline.

Its central design principle is to adapt to the actual capabilities of the host environment while preserving the user's original objective, document evidence, processing limitations, and privacy requirements.

The architecture separates document extraction from intelligent analysis, maintains a single shared context across execution stages, and requires important findings to remain traceable to their source material.

The current implementation includes the document extraction engine, Shared Context runtime, local capability detection, and a partial executable runtime pipeline. Native-first access with controlled Python fallback is implemented and covered by adapter tests. However, complete fifteen-stage automation, production host-specific integrations, live target-platform verification, and fully autonomous evidence validation remain incomplete or unverified.

## MC-06 — Finding Lifecycle and Revalidation

A material correction to a finding's claim or evidence invalidates the
previous validation for delivery. ActionLens must mark the changed finding
and its direct and transitive dependent findings as needing revalidation.

Validation attempts are historical records tied to the claim snapshot and
evidence IDs assessed during that attempt. New attempts are appended with
sequential numbering; previous outcomes must remain available.

A finding must not be treated as revalidated merely because its claim text
or evidence references were edited. A new validation attempt against the
current claim snapshot is required before delivery.

## MC-07 — Recommendation and Action Lifecycle

Recommendation generation status and individual action status are separate.
Recommendations use the defined generation outcome vocabulary; action items
retain Pending, Completed, and Blocked states.

Recommendations and action items reference real finding IDs. Do not use
free-text descriptions as identifiers.

An action may be marked Completed only after user confirmation. This does
not mean that an external operation was performed or verified. External
execution requires separate authorization and its verification result must
be recorded independently.

Persistent saving remains separate from generation and presentation.
Action items must not be saved without explicit user authorization.

## MC-08 — Intent and Workflow Boundaries

Intent detection identifies the user's objective separately from the
document topic. Low-confidence intent requires clarification. Medium
confidence permits a stated assumption only when ambiguity does not
materially affect the analysis.

Workflow selection uses user intent and accessible document content.
Exactly one primary workflow is selected, with zero or one supporting
workflow when it adds meaningful value. A supporting workflow must not
duplicate the primary workflow.

Loading workflow instructions and executing a workflow are distinct events.
The existence or loading of a workflow file is not evidence that its
instructions were followed.

## MC-12 — Security Implementation Status and Boundaries

The package now includes deterministic sensitive-data scanning, heuristic prompt-injection detection, extracted-text redaction and verification, and a structured risk/pause/resume lifecycle helper.

The implementation is deliberately bounded:

- Sensitive-data detection covers selected recognizable patterns, not every possible sensitive value.
- Prompt-injection detection is heuristic; prevention and runtime execution enforcement remain unimplemented.
- Redaction affects extracted text only. Original files and embedded metadata remain unchanged.
- Lifecycle records represent the intended pause/resume state and authorization history. They do not prove that an orchestrator or host has stopped processing.

These implementation details supersede earlier generic statements that all security detection and redaction implementation was pending. They do not supersede the outstanding runtime-enforcement requirement.

<!-- MC-13: SECURITY MONITORING -->
## MC-13 — Security Monitoring Component

The package introduces `scripts/security_monitoring.py` as a reusable
monitoring and control-evidence component.

It provides bounded event creation, immutable append operations,
caller-logger JSON emission and structured implementation/test evidence.

`scripts/test_environment.py` captures the Python runtime, platform and
selected dependency versions for test reproducibility.

The monitoring component is currently a package-level capability. It is
not automatically connected to every workflow, does not create a persistent
event store and does not configure host logging infrastructure.

Workflow orchestration and runtime event-emission integration remain
separate verification responsibilities tracked for MC-17.
