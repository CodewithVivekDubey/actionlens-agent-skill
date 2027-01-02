# ActionLens — Document Intelligence Agent Skill

ActionLens is a document intelligence Agent Skill designed to help AI agents understand, analyze, and extract meaningful information from user-provided documents.

It combines intent-aware workflow selection, structured document analysis, evidence validation, and actionable recommendations.

ActionLens is designed to support both chat-based AI assistants with native document-reading capabilities and coding/agent environments with local file access and Python execution.

Actual capabilities depend on the host environment.

## Key Features

These capabilities represent the overall project scope. Implementation status varies: the repository includes the extraction engine and a partial executable runtime, while other capabilities remain architecture-defined or await host integration. See the Development Status section for details.

- Intent-aware document analysis.
- Ten specialized analysis workflows.
- Support for multiple document formats.
- Structured, evidence-based findings.
- Missing information and contradiction detection.
- Evidence validation and source traceability.
- Actionable recommendations and next steps.
- Security and privacy-focused processing architecture.
- Transparent reporting of extraction limitations and errors.

Some features are still under development. Refer to the Development Status section for implementation details.

## Available Analysis Workflows

ActionLens defines ten specialized workflows:

| Workflow | Purpose |
|---|---|
| Student Opportunity | Scholarships, internships, jobs, and hackathons |
| Resume & Career | Resumes, job descriptions, and career opportunities |
| Research & Technical | Research papers, technical documents, and engineering material |
| Education & Study | Notes, textbooks, syllabi, and educational material |
| Financial & Business | Financial reports, invoices, and business documents |
| Legal Agreements | Contracts, agreements, and legal documents |
| Privacy & Terms | Privacy policies, terms of service, and data-use conditions |
| Data & Spreadsheet | Structured data and spreadsheet analysis |
| Presentation | Slide decks and presentation analysis |
| General | General-purpose document understanding |

The user's explicit objective takes priority over the document's apparent topic.

ActionLens selects one primary workflow and may use a supporting workflow when necessary. Ambiguous requests may require clarification.

Workflow definitions exist in the repository. Complete workflow orchestration and integration are still under development.

## Supported Document Formats

The current Python extraction engine supports seven formats:

| Format | Support | Notes |
|---|---|---|
| PDF | Supported | Text extraction; scanned PDFs may require OCR |
| DOCX | Supported | Body paragraphs, tables, and available section headers/footers |
| TXT | Supported | Plain-text extraction |
| MD | Supported | Markdown text extraction |
| XLSX | Supported | Multiple sheets and cell references |
| CSV | Supported | Structured row and column extraction |
| PPTX | Supported | Slide text/tables, shape-level references, and unsupported-shape reporting |
| JPG / PNG | Not supported by Python extractor | Native host capabilities may vary |

### Extraction Limits

- Maximum file size: 25 MB.
- Maximum uncompressed archive size: 100 MB.
- Maximum ZIP entries: 2,000.

### Current Limitations

- No OCR for scanned PDFs.
- No OCR for embedded DOCX images.
- No guaranteed access to calculated cached values in XLSX files.
- Recognized PPTX image, chart, diagram, media, and other unsupported shapes are reported, but their visual or embedded content is not interpreted. Speaker notes and visual layouts are not extracted.
- CSV formatting and visual presentation are not preserved.

Native document-reading capabilities may support additional content depending on the host environment. Native host support and Python extractor support are separate capabilities.

## How ActionLens Works

ActionLens is designed around a structured 15-stage execution contract:

1. User Input & Request Handling
2. Environment & Capability Check
3. Security & Privacy Checks
4. Document Access
5. Content Extraction
6. Content Validation
7. Intent Detection
8. Workflow Selection
9. Document Analysis
10. Evidence Validation
11. Recommendations & Action Items
12. Output Generation
13. Output Inspection
14. Final Output Delivery
15. Cleanup & Session Closure

The fifteen stages describe the intended execution contract. A partial executable runtime pipeline is available through `run_actionlens_runtime()`. It coordinates document preparation, workflow handling through a HostAdapter, output generation and inspection, authorization-gated delivery, and registered-resource cleanup. It does not automate all fifteen stages, and host-dependent operations require a configured adapter.

### Document Access Strategy

ActionLens uses a hybrid document-access strategy:

1. Native document reading when accessible and sufficient.
2. Python extraction when native reading is unavailable or insufficient and the required capabilities are available.
3. User-provided pasted text as a fallback.
4. Clear disclosure when no safe access method is available.

Unknown host capabilities are never assumed to be available.

### Evidence-Based Analysis

ActionLens distinguishes between:

- Facts extracted from the document.
- AI interpretations and reasoning.
- Evidence-backed findings.
- Missing information.
- Contradictions.
- Recommendations and action items.

Important findings should include supporting evidence and source references wherever possible.

Evidence validation checks whether findings are supported by accessible document content. It does not independently establish external factual truth.

## Security & Privacy

ActionLens follows a Privacy by Design approach.

Its security architecture is designed around:

- Sensitive information detection.
- Data minimization.
- Protection of third-party personal information.
- Prompt-injection resistance.
- Safe document handling.
- Output inspection.
- Temporary data cleanup.
- Avoidance of sensitive information in logs.

Users should remove or redact unnecessary sensitive information before uploading documents.

High-risk information, such as passwords, OTPs, API keys, and authentication secrets, requires additional caution and may cause processing to pause.

### AI Host Privacy

When using a chat-based AI assistant, document content may be processed by the AI service provider.

ActionLens does not control the provider's internal data handling, retention, or deletion policies. Users should review the privacy policies and controls of their chosen host.

### Execution Target Boundaries

The Agensi marketplace skill and the complete Python package are separate execution targets. Agensi runs each supplied script from its own temporary file and removes it afterwards; a script cannot import sibling files from the package. Keep Agensi-executed scripts self-contained. The standalone `scripts/extract_document.py` is the supported script-based extraction entry point. The multi-module runtime orchestrator, Gemini adapter, authorization store, and package validators require the complete repository package and its module layout; they must not be represented as independently executable Agensi scripts.

The Gemini adapter is an optional self-hosted Python integration. It requires a configured Google GenAI SDK, an authenticated host UI that presents the disclosure and records an affirmative user action, network access, and an injected authorization store. The SQLite store requires a persistent database file shared by participating processes. None of these requirements is implied by basic terminal and file-read permissions. The current published Agensi v1.4 listing has not been updated with the Phase F adapter/store or their required permissions.

Agensi execution rules are documented at <https://www.agensi.io/docs/how-agents-load-skills> and <https://www.agensi.io/docs/packaging>.

Security controls have different implementation and verification levels. The following status distinguishes tested package behavior from runtime integration and external-host limitations.

### Security Implementation Status

**Implemented and Tested:**
- File existence, type, size and format-signature validation.
- Office archive integrity and encrypted-document checks.
- Selected-pattern sensitive-data scanning with documented coverage limits.
- Heuristic prompt-injection scanning; prevention is not implemented.
- Risk assessment and pause/resume lifecycle records.
- Extracted-text redaction helper; original files and embedded metadata are not modified.
- Structured security monitoring helpers and bounded events.

**Integrated into the Tested Runtime Pipeline:**
- Sensitive-data and prompt-injection scanning during document preparation.
- High/critical findings and scanner failures gate downstream host classification and workflow execution.
- Explicit authorization and eligibility checks before output delivery.
- Registered ActionLens-owned temporary-resource cleanup workflow with host-reported verification requirements.
- Gemini-specific outbound API boundary in `GeminiHostAdapter`: selected-pattern scanning of serialized outbound payloads, mandatory model-bound and runtime-session-bound acknowledgement, one-time disclosure consumption, and authorization-store revocation. The SQLite backend provides durable single-use coordination only for processes sharing the same persistent database file.

**Remaining or Host-Dependent:**
- Complete sensitive-data detection and automatic extracted-content redaction.
- Prompt-injection prevention and host-level tool-execution enforcement.
- Provider-transfer enforcement outside the tested Gemini adapter boundary, including arbitrary host-managed uploads and other providers.
- Comprehensive output privacy scanning beyond the implemented selected-pattern generated-report scan.
- Persistent workflow-wide security monitoring.
- Actual host cleanup integration and secure deletion.

Fake-client tests verify the Gemini adapter authorization boundary but do not establish a live Gemini API request, production host UI authentication, or provider-side processing behavior. Other providers and arbitrary host-controlled transfers remain outside this adapter's enforcement boundary.

## System Requirements

Requirements depend on the execution environment.

### Chat-Based AI Assistants

- Compatible AI assistant or agent.
- Ability to follow skill instructions.
- Access to document content through native reading or pasted text.
- Ability to perform structured analysis and generate organized output.

### Coding / Agent Environments

- Compatible AI agent or coding environment.
- CPython 3.14.4 is the currently verified development environment and the environment used for the latest full regression run.
- CPython 3.13.5 has historical exact-script execution evidence for PPTX and Markdown. This earlier result does not establish compatibility of the current working-tree script or a full regression run on Python 3.13.5; see `references/compatibility-and-testing.md`.
- Local file access.
- Required Python dependencies.

### Python Dependencies

The extraction engine uses four format-specific packages:

- `pypdf==7.4.2`
- `python-docx==1.2.0`
- `openpyxl==3.1.5`
- `python-pptx==1.0.2`

The executable Shared Context runtime additionally requires
`jsonschema==4.26.0` for canonical schema validation.

Format libraries use guarded imports. Missing or failed imports are recorded and returned as structured dependency errors when that format is processed.

Python execution is not mandatory when native document reading or pasted text is sufficient.

## Installation & Setup

### 1. Extract the Package

Download the ActionLens ZIP package and extract it to your preferred location.

Open the extracted `actionlens-document-intelligence` folder in your terminal or code editor.

```bash
unzip actionlens-document-intelligence.zip
cd actionlens-document-intelligence
```

### 2. Create and Activate a Virtual Environment

```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

For development and automated testing, install the additional dependencies:

```bash
pip install -r requirements-dev.txt
```

This file includes the runtime requirements and adds `jsonschema[format]` for schema-validation tests and `reportlab` for PDF test-document generation. These are development/test dependencies, not additional extraction runtime requirements.

### Run the Automated Test Suite

From the repository root:

```bash
python -m unittest discover -s tests -v
```

To inspect the current test environment:

```bash
python scripts/test_environment.py
```

### 4. Run the Extraction Script

```bash
python scripts/extract_document.py path/to/document.pdf
```

### 5. Display Available Command Options

```bash
python scripts/extract_document.py --help
```

The standalone extraction CLI accepts one supported document file path as
input and writes the extraction result as a structured JSON object to standard
output (`stdout`). JSON is the CLI's output format; `.json` files are not a
supported input document format.

Dependency installation and script execution depend on the host environment and its permissions.

## Usage

ActionLens is designed to receive:

- A user's original request.
- One or more documents.
- Additional instructions or preferences.
- Relevant context when available.

It then determines the appropriate document-access method, identifies the user's objective, selects a workflow, and prepares an evidence-based report.

The final report may include:

- Executive summary.
- Key findings.
- Detailed analysis.
- Evidence and source references.
- Missing information.
- Contradictions.
- Risk assessment.
- Recommendations.
- Action plan.
- Limitations.

The actual sections depend on the user's request and the information available.

## Project Structure

**Scope of the tree below:** This is the full self-hosted ActionLens source-repository layout, not a literal inventory of the Agensi candidate archive. In the full repository, the root-level `shared-context.schema.json` and `schemas/shared-context.schema.json` are active mirror copies and must remain byte-for-byte identical. The Agensi candidate archive intentionally includes only `schemas/shared-context.schema.json`; it excludes the root-level mirror, `requirements-dev.txt`, and the `tests/` directory. Therefore, repository-only paths shown below must not be assumed to exist in the Agensi distribution. See **Execution Target Boundaries** and the Compatibility and Testing reference for the candidate's actual distribution limits.

```text
actionlens-agent-skill/
├── README.md
├── SKILL.md
├── requirements.txt
├── requirements-dev.txt
├── shared-context.schema.json
├── schemas/
│   └── shared-context.schema.json
├── scripts/
│   ├── extract_document.py
│   ├── runtime_context.py
│   ├── runtime_capabilities.py
│   ├── runtime_adapters.py
│   ├── runtime_orchestrator.py
│   └── security, lifecycle and validation helpers
│
├── workflows/
│   ├── student-opportunity.md
│   ├── resume-career.md
│   ├── research-technical.md
│   ├── education-study.md
│   ├── financial-business.md
│   ├── legal-agreements.md
│   ├── privacy-terms.md
│   ├── data-spreadsheet.md
│   ├── presentation.md
│   └── general.md
│
├── tests/
│   ├── create_test_documents.py
│   ├── test_extract_document.py
│   ├── test_runtime_*.py
│   ├── test_security_*.py
│   ├── test_*_lifecycle.py
│   └── fixtures/
│
└── references/
    ├── system-requirements.md
    ├── execution-contract.md
    ├── architecture.md
    ├── shared-context-schema.md
    ├── evidence-validation.md
    ├── security-and-privacy.md
    ├── compatibility-and-testing.md
    └── document-support.md
```

## Development Status

ActionLens is under active development.

### Implemented and Tested

- Ten workflow instruction files.
- Python extraction engine supporting seven document formats.
- File validation and standalone extraction CLI.
- Shared Context runtime with 18 schema-validated sections.
- Local runtime capability detection.
- Partial executable pipeline through `run_actionlens_runtime()`.
- Runtime security scanning and risk gates with documented limitations.
- Host-adapter contracts for workflow execution, output, delivery and cleanup.
- Runtime and package-level regression tests.
- Independent selected-pattern privacy scanning of generated report text; sensitive or unscannable output blocks inspection and delivery.
- Native-first document-reading attempt through the host adapter, with controlled Python fallback; explicit host denial prevents fallback.
- Host-adapter error and warning diagnostics sanitized before entering runtime records.

Latest canonical regression:
- Command: `python -m unittest discover -s tests -q`
- Result: 507 passed, 0 failures, 0 errors (138.716 seconds; user-reported run on 2027-01-01 after AGL-01/AGL-02 corrections).
- Environment: WSL/Linux, CPython 3.14.4, repository `.venv`.
- Includes provider disclosure authorization, replay protection, durable SQLite single-use consumption, and separate-process/concurrent-consumer tests.
Historical Phase F verification (31 December 2026):
- Focused provider/runtime regression: 72/72 passed (31.333 seconds).
- At that checkpoint, `compileall`, `pip check`, and `git diff --check` passed.

The Gemini adapter was exercised with fake clients. No live Gemini API request or authenticated production host UI flow was verified.

### Further Implementation and Integration Pending

- Production host-specific native-reading and fallback integrations.
- Complete automation of all fifteen execution stages.
- Autonomous evidence validation and complete recommendation processing.
- Independent multi-document workflow isolation.
- Comprehensive output privacy scanning and original-file redaction.
- Prompt-injection prevention and host-level tool enforcement.
- Provider upload integration and persistent security monitoring.
- Production host adapters and host-specific compatibility verification.
- Actual host cleanup integration and secure deletion.

Designed architecture does not necessarily indicate implemented functionality.

## Limitations

- Host capabilities vary across AI platforms.
- Python extraction requires the declared dependencies.
- OCR and image extraction are not currently implemented in the Python extractor.
- External verification is separate from document-based evidence validation.
- AI-generated interpretations may require human review.
- Data retention and deletion by external AI providers are outside ActionLens's direct control.

ActionLens should communicate limitations rather than presenting inaccessible or unverified information as confirmed.

## License

To be decided.