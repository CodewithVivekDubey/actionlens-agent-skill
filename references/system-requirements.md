# ActionLens — System Requirements

## 1. Purpose

This document defines the system, runtime, dependency, file-access, security, and host compatibility requirements for ActionLens — Document Intelligence Agent Skill.

ActionLens is designed to operate across chat-based AI assistants and coding/agent environments. Its execution method depends on the capabilities exposed by the host environment.

The requirements in this document distinguish between:

- Current implementation
- Required host capabilities
- Conditional capabilities
- Planned or future functionality

A documented requirement must not be interpreted as proof that a feature has already been implemented.

## 2. AI Host Requirements

ActionLens targets two primary execution environments.

### 2.1 Chat-Based AI Assistants

Examples include ChatGPT, Claude, and Gemini.

Essential requirements:

- Ability to follow multi-step instructions.
- Ability to understand the user's original request.
- Access to document content through native attachment reading or another supported method.
- Ability to perform structured reasoning and analysis.
- Ability to generate organized responses.

Conditional capabilities:

- Native document reading.
- Python execution.
- Local file access.
- Supporting file access.
- Temporary file management.

The availability of these capabilities depends on the individual host and its configuration.

ActionLens must not assume that every chat assistant supports local file access or Python execution.

### 2.2 Coding and Agent Environments

Examples include Codex, Claude Code, and Cursor.

For Python-based extraction, the environment should provide:

- Access to authorized local files.
- Python execution.
- Required Python dependencies.
- Permission to execute the extraction script.
- Appropriate temporary file handling.

If these capabilities are unavailable, ActionLens should attempt another supported document access method when possible.

### 2.3 Essential Host Capabilities

At least one safe document content access method must be available.

The host should also support:

- Instruction following.
- Multi-step reasoning.
- Structured output generation.
- Preservation of relevant context during analysis.

If no safe document access method is available, ActionLens must explain the limitation and must not claim that the document was analyzed.

## 3. Runtime Requirements

### 3.1 Python Runtime

Python is conditional, not mandatory for every execution mode.

Python is required when ActionLens uses its standalone document extraction script.

Development environment tested:

- Python version: 3.14.4

This is the tested development environment, not a guarantee of compatibility with every Python version or host.

### 3.2 Execution Modes

ActionLens supports three conceptual document access modes:

1. Native Reading Mode — Uses document-reading capabilities provided by the AI host.
2. Python Extraction Mode — Uses the standalone extraction script when local file access, Python, and dependencies are available.
3. Pasted Text Mode — Uses document content explicitly supplied by the user.

The preferred execution method is selected according to actual host capabilities and document accessibility.

### 3.3 Dependency Installation

Dependencies must not be installed silently.

If a required dependency is missing:

- Identify the missing dependency.
- Check whether installation is permitted.
- Explain the requirement to the user.
- Request permission before optional runtime installation.
- Continue through another safe method when possible.

A `requirements.txt` declaration does not guarantee automatic installation by the host.

### 3.4 Extraction Limits

The current Python extraction implementation enforces these limits:

| Limit | Value |
|---|---:|
| Maximum file size | 25 MB |
| Maximum uncompressed archive size | 100 MB |
| Maximum ZIP entries | 2,000 |

These limits apply to the current extractor, not necessarily to native document-reading capabilities.

## 4. Dependencies

### 4.1 Python Dependencies

The current `requirements.txt` contains:

| Dependency | Version | Purpose |
|---|---|---|
| pypdf | 7.4.2 | PDF extraction |
| python-docx | 1.2.0 | DOCX extraction |
| openpyxl | 3.1.5 | XLSX extraction |
| python-pptx | 1.0.2 | PPTX extraction |
| jsonschema | 4.26.0 | Shared Context runtime validation |

The optional self-hosted Gemini adapter dependency is declared separately in
`requirements-gemini.txt` as `google-genai==2.34.0`. It is not required for
document extraction or for the published Agensi v1.4 skill. Install it only
when configuring the self-hosted Gemini adapter.

### 4.2 Standard Library Modules

The extraction script also uses Python standard library modules, including:

- argparse
- json
- csv
- pathlib
- zipfile
- sys

These do not require separate installation.

### 4.3 Dependency Loading

The current extraction script imports its third-party dependencies at module import time.

Therefore, all four third-party dependencies are currently required to execute the script, even when processing formats such as TXT or CSV.

Lazy dependency loading is a possible future improvement. It must not be considered implemented until the code is updated and tested.

### 4.4 Host Dependency Management

Hosts may have different dependency installation policies.

ActionLens must:

- Declare dependencies clearly.
- Avoid assuming automatic installation.
- Avoid silently modifying the host environment.
- Report missing dependencies accurately.
- Avoid claiming successful extraction when execution fails.

## 5. File Access Requirements

### 5.1 Supported Access Methods

ActionLens uses three document content access methods:

1. Native AI host document reading.
2. Python extraction through authorized local file access.
3. User-provided pasted text.

Local file access, Python execution, and required dependencies are
independent host capabilities. They must all be available before Python
extraction is attempted.

The system must select the safest method that provides sufficient content
for the requested objective.

### 5.1.1 Method-Specific Validation

**Native document reading**

- Verify that actual document content is exposed.
- Assess whether the available content is sufficient.
- Preserve source references and disclose inaccessible portions.

**Python extraction**

- Verify authorization and access to the specific file.
- Verify Python execution and required dependencies independently.
- Execute the actual extraction script.
- Validate its exit status and extracted result.
- Do not infer successful extraction from capability availability alone.

**User-provided pasted text**

- Use only content explicitly supplied by the user.
- Preserve the original request and identify the supplied-content scope.
- Disclose missing context or incomplete source content.
- Do not claim local file access or Python execution when neither occurred.

### 5.2 File Access Restrictions

ActionLens must:

- Access only files authorized by the user.
- Avoid unnecessary directory scanning.
- Avoid accessing unrelated files.
- Preserve the original uploaded file.
- Avoid modifying original documents without explicit permission.
- Track multiple documents separately.
- Preserve extraction warnings and source references.

### 5.3 Current File Validation

The existing Python extractor implements checks for:

- File existence.
- Supported file type.
- File size.
- File signatures.
- Office archive integrity.
- Encrypted document detection.
- Required document structures.

These checks help reject invalid or unsupported input before extraction.

They do not guarantee that every document is safe or that all document content can be extracted correctly.

## 6. Supported Document Formats

### 6.1 Current Python Extraction Support

The existing extraction script supports seven formats:

| Format | Extension | Current Support |
|---|---|---|
| PDF | `.pdf` | Implemented |
| Word Document | `.docx` | Implemented |
| Plain Text | `.txt` | Implemented |
| Markdown | `.md` | Implemented |
| Excel Workbook | `.xlsx` | Implemented |
| CSV | `.csv` | Implemented |
| PowerPoint | `.pptx` | Implemented |

### 6.2 Current Extraction Limitations

The current extractor has the following limitations:

- Scanned PDFs do not have OCR support.
- Embedded DOCX images are not processed through OCR.
- Cached calculated XLSX values are not guaranteed.
- PPTX image and chart interpretation is not implemented.
- PowerPoint visual layout and speaker notes are not extracted.
- CSV formatting and presentation details are not preserved.

Successful text extraction does not guarantee complete document understanding.

### 6.3 Potential Future Formats

The following formats are possible future extensions and are not currently supported by the Python extraction engine:

- DOC
- XLS
- PPT
- RTF
- ODT
- ODS
- ODP
- JSON
- XML
- HTML
- JPG
- PNG

Native AI host capabilities may support additional formats, but this must be assessed separately.

## 7. Optional Capabilities

The following capabilities are optional or future extensions:

| Capability | Status |
|---|---|
| OCR | Not implemented in Python extractor |
| Image understanding | Host-dependent |
| Chart interpretation | Not implemented in current extractor |
| Internet-based verification | Conditional |
| Runtime dependency installation | Requires permission and host support |
| PDF report export | Future capability |
| JSON report export | Future capability |
| Multilingual analysis | Depends on host capabilities and testing |

ActionLens must not claim an optional capability is available unless the current environment actually supports it.

## 8. Security and Privacy Requirements

### 8.1 Privacy by Design

ActionLens must minimize unnecessary exposure of personal and confidential information.

Security and privacy considerations apply throughout document processing.

### 8.2 Sensitive Information

Potentially sensitive information includes:

- Government identification details.
- Financial account information.
- Authentication credentials and secrets.
- Personal contact details.
- Medical information.
- Signatures and identity-related information.
- Confidential legal or business information.
- Personal information belonging to third parties.

### 8.3 Protection Requirements

The architecture defines the following protections:

- Pre-upload privacy warnings.
- Sensitive information detection.
- Risk classification.
- Data minimization.
- Redaction or processing restriction.
- Prompt injection protection.
- Output privacy inspection.
- Temporary data cleanup.
- Safe error handling.
- Prevention of secret logging.

These protections must be distinguished from currently implemented controls.

### 8.4 Current Implementation Status

The repository includes several implemented security components, but their
coverage and runtime boundaries differ:

- The extractor performs file-level type, size, signature, archive-integrity
  and supported document-structure checks.
- Selected-pattern sensitive-data scanning is implemented; coverage is not
  comprehensive.
- Heuristic prompt-injection scanning is implemented; prevention and
  host-level tool-execution enforcement are not.
- Risk-assessment and pause/resume lifecycle helpers are implemented. A
  recorded pause does not by itself prove that a host or running process
  stopped.
- Extracted-text redaction is implemented; original files and embedded
  metadata are not modified.
- Structured security-monitoring helpers are implemented, but persistent
  event storage and automatic workflow-wide monitoring are not established.
- The tested runtime pipeline invokes selected-pattern scanning during
  document preparation; high/critical findings and scanner failures gate
  downstream host classification and workflow execution.
- Selected-pattern scanning of generated report text is integrated into the
  tested runtime pipeline; this is not comprehensive output privacy scanning.
- The Gemini-specific adapter applies authorization checks and selected-pattern
  scanning at its own outbound API boundary. This is package-tested with fake
  clients, not verified against a live Gemini API or production host UI. It
  does not control other providers or host-managed transfers.
- Registered-resource cleanup lifecycle support exists, but actual host cleanup
  and secure deletion require separate host integration and verification.

These package-level implementations do not establish comprehensive security
protection, universal detection, prompt-injection prevention, original-file
redaction, provider-side deletion, or enforcement over host-controlled actions.

### 8.5 AI Host Privacy

The AI host may receive or process document content according to its own architecture, settings, and privacy policies.

ActionLens cannot guarantee deletion of information already transmitted to an external AI provider.

Users should review the applicable host privacy policy before submitting sensitive documents.

### 8.6 Secure Processing Principles

ActionLens follows these architectural principles:

- Least Privilege.
- Data Minimization.
- Privacy by Design.
- No Secret Logging.
- Prompt Injection Protection.
- Output Protection.
- Fail Safely.
- Honest Capability Disclosure.

Encryption in transit and at rest depends on the capabilities and configuration of the host environment and storage system.

## 9. Host Compatibility Requirements

### 9.1 Target Environments

ActionLens is designed for potential use with:

**Chat-based AI assistants:**
- ChatGPT
- Claude
- Gemini

**Coding and agent environments:**
- Codex
- Claude Code
- Cursor

These are target environments, not confirmed compatibility claims.

Each environment must be tested individually.

### 9.2 Compatibility Assessment

Testing should evaluate:

- Skill instruction loading.
- Supporting file access.
- Native document reading.
- Local file access.
- Python execution.
- Dependency availability.
- Multi-step reasoning.
- Structured output generation.
- Temporary file handling and cleanup.

### 9.3 Proposed Compatibility Levels

**Level 1 — Native Compatible**

The host can load ActionLens instructions and supporting files and can read document content through native capabilities.

**Level 2 — Python Compatible**

The host provides the required local file access, Python execution, and dependencies for the extraction script.

**Level 3 — Limited Compatible**

The host can follow ActionLens instructions but relies on content explicitly pasted by the user.

If no safe document content access method is available, ActionLens must not process the document.

### 9.4 Compatibility Verification

Compatibility must be established through actual testing.

A platform name alone is not evidence that a capability is available.

Testing results should record:

- Host and environment.
- Tested capabilities.
- Successful execution methods.
- Known limitations.
- Test date.
- Compatibility level.

## 10. Requirement and Implementation Distinction

This document describes both current technical requirements and the intended architecture.

The following distinction must remain clear:

- Implemented: functionality present in the current code and verified through testing.
- Architecture-defined: behavior agreed upon and documented but not necessarily implemented.
- Host-dependent: functionality supplied by the execution environment.
- Future: functionality planned for later development.

No feature should be described as implemented merely because its design or documentation has been finalized.

---

**Document:** ActionLens System Requirements
**Status:** Architecture finalized; documentation draft
**Related Documents:** `SKILL.md`, `references/execution-contract.md`, `references/security-and-privacy.md`, `references/document-support.md`