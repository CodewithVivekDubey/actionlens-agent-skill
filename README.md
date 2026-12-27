# ActionLens — Document Intelligence Agent Skill

ActionLens is a document intelligence Agent Skill designed to help AI agents understand, analyze, and extract meaningful information from user-provided documents.

It combines intent-aware workflow selection, structured document analysis, evidence validation, and actionable recommendations.

ActionLens is designed to support both chat-based AI assistants with native document-reading capabilities and coding/agent environments with local file access and Python execution.

Actual capabilities depend on the host environment.

## Key Features

These capabilities represent the overall project scope. Some are implemented in the current extraction engine, while others are defined in the architecture and are awaiting implementation.

- Intent-aware document analysis.
- Ten specialized analysis workflows.
- Support for multiple document formats.
- Native-first document reading with intelligent extraction fallback.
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
| DOCX | Supported | Paragraph and table extraction |
| TXT | Supported | Plain-text extraction |
| MD | Supported | Markdown text extraction |
| XLSX | Supported | Multiple sheets and cell references |
| CSV | Supported | Structured row and column extraction |
| PPTX | Supported | Slide text and table extraction |
| JPG / PNG | Not supported by Python extractor | Native host capabilities may vary |

### Extraction Limits

- Maximum file size: 25 MB.
- Maximum uncompressed archive size: 100 MB.
- Maximum ZIP entries: 2,000.

### Current Limitations

- No OCR for scanned PDFs.
- No OCR for embedded DOCX images.
- No guaranteed access to calculated cached values in XLSX files.
- No extraction of PPTX images, charts, speaker notes, or visual layouts.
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

The fifteen stages describe the intended execution contract. The complete automated pipeline and orchestration are not yet fully implemented.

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

Security architecture is defined, but not every proposed security safeguard has been implemented or independently verified.

### Security Implementation Status

**Currently Implemented:**
- File existence and type validation.
- File size and format signature checks.
- Office archive integrity checks.
- Encrypted document detection.
- Required document structure validation.

**Architecture Defined — Implementation Pending:**
- Sensitive information detection and risk classification.
- Prompt-injection detection and protection.
- Sensitive data redaction and restriction.
- Output privacy inspection.
- Comprehensive temporary data cleanup.
- Security monitoring across all execution stages.

Only implemented and verified controls should be treated as active protections.

## System Requirements

Requirements depend on the execution environment.

### Chat-Based AI Assistants

- Compatible AI assistant or agent.
- Ability to follow skill instructions.
- Access to document content through native reading or pasted text.
- Ability to perform structured analysis and generate organized output.

### Coding / Agent Environments

- Compatible AI agent or coding environment.
- Python 3.14.4 (development environment) or Python 3.13.5 (validated execution environment) for Python-based extraction.
- Local file access.
- Required Python dependencies.

### Python Dependencies

The current extraction engine uses:

- `pypdf==7.4.2`
- `python-docx==1.2.0`
- `openpyxl==3.1.5`
- `python-pptx==1.0.2`

All four third-party dependencies are currently required by the Python extraction script because they are imported at module level.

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

### 4. Run the Extraction Script

```bash
python scripts/extract_document.py path/to/document.pdf
```

### 5. Display Available Command Options

```bash
python scripts/extract_document.py --help
```

The extraction script produces structured JSON output.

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

```text
actionlens-agent-skill/
├── README.md
├── SKILL.md
├── requirements.txt
│
├── scripts/
│   └── extract_document.py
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
│   └── test_extract_document.py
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

### Completed

- Initial Agent Skill structure.
- Ten specialized workflow definition files.
- Python document extraction engine.
- Support for seven document formats.
- File validation and basic security checks.
- Standalone JSON command-line interface.
- Automated extraction and CLI tests.

### Architecture Designed

- Hybrid capability detection.
- Native-first document access with intelligent fallback.
- Shared Context architecture.
- Fifteen-stage execution contract.
- Evidence mapping and validation.
- Missing information and contradiction detection.
- Recommendations and action-item architecture.
- Security and privacy architecture.

### In Progress

- Further integration and refinement of main skill instructions.
- Complete execution pipeline implementation.
- Shared Context implementation.
- Workflow orchestration.
- Evidence validation implementation.
- Security safeguard implementation.
- Host compatibility testing.
- Documentation refinement and consistency review.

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