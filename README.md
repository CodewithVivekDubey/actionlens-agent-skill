# ActionLens — Document Intelligence

ActionLens is a general-purpose document intelligence skill designed to help AI agents understand, analyze, and extract useful information from user-provided documents.

It combines intent-aware workflow selection with structured, evidence-based document analysis.

## Project Goals

- Understand the user's intent before analyzing a document.
- Select an appropriate specialized analysis workflow.
- Support multiple document categories and formats as capabilities are implemented.
- Identify important findings, requirements, deadlines, risks, and missing information.
- Provide clear, actionable recommendations.
- Maintain accuracy, transparency, and document privacy.

## Planned Analysis Workflows

| Workflow | Purpose |
|---|---|
| Student Opportunity | Scholarships, internships, jobs, and hackathons |
| Research & Technical | Research papers, technical documents, and engineering material |
| Privacy & Terms | Privacy policies, terms of service, and data-use conditions |
| General Document Intelligence | General-purpose document understanding |
| Financial & Business | Financial reports, invoices, and business documents |
| Legal & Agreements | Contracts, agreements, and legal documents |
| Education & Study | Notes, textbooks, syllabi, and educational material |
| Resume & Career | Resumes, job descriptions, and career documents |
| Data & Spreadsheet | Structured data and spreadsheet analysis |
| Presentation | Slide decks and presentation analysis |

These are planned workflows. Actual support will depend on the instructions and extraction capabilities implemented in the package.

## Planned File Format Support

| Phase | Formats |
|---|---|
| Phase 1 | PDF, DOCX, TXT, MD |
| Phase 2 | XLSX, CSV |
| Phase 3 | PPTX |
| Phase 4 | JPG, PNG with OCR |
| Phase 5 | Scanned PDFs with OCR |
| Phase 6 | Legacy DOC and XLS, if feasible |

The file format determines the extraction method. Document content and user intent determine the analysis workflow.

## Architecture

```text
User Request + Document
          |
          v
Document Access & Extraction
          |
          v
Document Understanding
          |
          v
Intent & Workflow Selection
          |
          v
Specialized Analysis
          |
          v
Evidence-Based Results
          |
          v
Recommendations & Next Steps
```

## Accuracy and Privacy

ActionLens follows these principles:

- Never invent document facts or figures.
- Distinguish source information from interpretations.
- Identify missing or contradictory information.
- Preserve important dates, numbers, and conditions.
- Communicate extraction limitations honestly.
- Do not transmit document contents externally without clear user authorization.
- Require explicit permission before performing persistent actions.

## Project Structure

```text
actionlens-agent-skill/
├── SKILL.md
├── README.md
├── .gitignore
├── workflows/
├── scripts/
├── references/
└── tests/
```

## Development Status

This project is under active development.

The initial objective is to establish a reliable Agent Skill architecture and validate its compatibility with the Agensi platform before expanding document formats and specialized workflows.

## License

To be decided.