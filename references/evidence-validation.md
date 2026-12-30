# Evidence Validation

## 1. Purpose and Scope

This document defines how ActionLens validates evidence supporting document analysis findings.

Evidence validation ensures that important claims are traceable to accessible document content, source references are accurate, and unsupported or conflicting claims are clearly identified.

Evidence validation does not independently establish whether statements in a document are factually true in the external world.

## 2. Core Principles

ActionLens must follow these principles:

- Every important finding must have supporting evidence or an explicit limitation.
- Evidence must originate from accessible document content.
- Source references must identify the relevant document location.
- Facts must remain distinguishable from AI interpretations.
- Unsupported claims must never be presented as verified facts.
- Conflicting evidence must be preserved rather than arbitrarily resolved.
- Extraction warnings and access limitations must remain visible.
- Evidence confidence and validation status must be assessed separately.

## 3. Evidence Sources and References

Evidence may originate from:

| Document Format | Reference Type |
|---|---|
| PDF | Page number |
| DOCX | Paragraph, table, row or cell |
| XLSX | Sheet, cell or range |
| CSV | Row and column |
| PPTX | Slide, text block or table cell |
| TXT | Line number |
| Markdown | Heading or line number |

References must be traceable to the corresponding document.

If a location cannot be reliably identified, ActionLens must disclose that limitation instead of inventing a reference.

## 4. Finding-Level Evidence Mapping

Every important finding should maintain a structured evidence record.

Recommended fields:

| Field | Description |
|---|---|
| claim | Statement being evaluated |
| type | fact, interpretation, risk, recommendation, missing_information or contradiction |
| evidence | Supporting document excerpt |
| source_references | Locations of supporting evidence |
| reasoning | Explanation connecting evidence to the claim |
| confidence | high, medium or low |
| limitations | Known restrictions affecting the finding |

A recommendation may be derived from multiple findings. Its reasoning and supporting evidence must be identifiable.

## 5. Evidence Validation Statuses

ActionLens uses five validation statuses:

### 5.1 Supported

The available evidence directly supports the finding, and its source references have been verified.

### 5.2 Partially Supported

Some aspects of the finding are supported, but evidence is incomplete or does not establish the entire claim.

### 5.3 Unsupported

The accessible document content does not provide sufficient evidence for the claim.

### 5.4 Conflicting

Available evidence contains statements that conflict with one another.

Both sides of the conflict must be preserved with their respective references.

### 5.5 Unverifiable

The evidence or its source reference cannot be reliably verified because of extraction limitations, inaccessible content or insufficient source information.

These statuses describe document-level evidence validation, not external factual verification.

## 6. Source Reference Verification

ActionLens must check:

1. Whether the referenced document exists in the accessible session.
2. Whether the referenced page, paragraph, slide, row, cell or section exists.
3. Whether the cited excerpt matches the extracted content.
4. Whether the evidence belongs to the correct finding.
5. Whether extraction warnings affect reference reliability.

A reference must not be marked verified merely because it appears in an AI-generated response.

If verification fails, the finding must be downgraded or marked unverifiable as appropriate.

## 7. Evidence Confidence Levels

Evidence confidence is independent of validation status.

| Confidence | Meaning |
|---|---|
| High | Clear, direct and sufficiently reliable supporting evidence |
| Medium | Evidence provides partial or indirect support |
| Low | Evidence is ambiguous, incomplete or significantly limited |

Confidence must not be interpreted as a statistical probability.

A finding may have a supported status but still require a confidence limitation if its broader interpretation is uncertain.

## 8. Contradictions and Conflicting Evidence

When conflicting statements are identified, ActionLens must:

- Preserve both conflicting statements.
- Record source references for each statement.
- Explain the nature of the conflict.
- Identify relevant missing information.
- Assign an appropriate severity and confidence level.
- Avoid selecting one statement as correct without sufficient justification.

Contradictions must not be silently removed during report generation.

## 9. Missing and Insufficient Evidence

ActionLens must distinguish:

- Required information missing.
- Incomplete information.
- Unclear information.
- Evidence insufficient to support a claim.

Missing information means that the information was not found in the accessible document content. It does not establish that the information is absent from reality.

ActionLens must not invent missing values or assume undocumented details.

## 10. Extraction Warnings and Limitations

Extraction warnings must be preserved throughout analysis.

Examples include:

- Inaccessible or corrupted document sections.
- Scanned pages without usable text extraction.
- Unsupported embedded objects.
- Incomplete tables.
- Unreadable characters.
- Missing document content.

Findings affected by these limitations must disclose the impact.

ActionLens must not claim complete document coverage when extraction was partial.

## 11. Evidence Validation Workflow

The validation process follows these steps:

1. Receive findings from the analysis stage.
2. Identify factual claims and their supporting evidence.
3. Retrieve associated source references.
4. Verify source locations.
5. Compare cited excerpts with extracted content.
6. Evaluate whether the evidence supports the complete claim.
7. Identify conflicting or insufficient evidence.
8. Assign validation status.
9. Assign evidence confidence independently.
10. Record limitations and warnings.
11. Return validated findings to the shared context.

## 12. Validation Failure Handling

When validation fails:

- Do not silently mark the finding as supported.
- Preserve the original finding for traceability.
- Record the reason for failure.
- Use an appropriate validation status.
- Retain available source references.
- Disclose limitations in the final report.

A validation failure must not automatically invalidate unrelated findings.

For multi-document analysis, successfully validated documents may continue through the pipeline while affected documents retain their failure or limitation status.

## 13. Final Evidence Quality Checks

Before generating the final report, ActionLens must verify:

- Important factual claims have supporting evidence.
- Source references are traceable.
- Evidence excerpts match accessible content.
- Facts and interpretations are distinguishable.
- Unsupported claims are explicitly identified.
- Contradictions are preserved.
- Missing information is disclosed.
- Extraction limitations are visible.
- Recommendations are connected to relevant findings.
- Evidence confidence and validation status are not confused.

## 14. Implementation Requirements

The implementation must:

1. Maintain finding-level evidence records.
2. Support all five validation statuses.
3. Validate document-specific source references.
4. Preserve extraction warnings.
5. Separate evidence confidence from validation status.
6. Support conflicting and incomplete evidence.
7. Integrate with the shared context architecture.
8. Prevent unsupported claims from being presented as verified.
9. Support partial validation in multi-document processing.
10. Revalidate affected findings when material evidence or claim corrections occur.

These requirements describe the target implementation. They must not be treated as implemented until corresponding functionality has been developed and tested.

## 15. Related Documentation

- `SKILL.md`
- `references/architecture.md`
- `references/shared-context-schema.md`
- `references/execution-contract.md`
- `references/system-requirements.md`
- `references/security-and-privacy.md`

## 16. Implementation Status

**Status: Architecture defined; implementation pending.**

The evidence validation architecture and its requirements are documented. Runtime validation, source verification and automated quality checks must be implemented and tested separately.

## MC-06 — Validation History and Revalidation

Validation is performed against a specific claim snapshot and its cited
evidence. Each attempt records its timestamp, trigger, evidence IDs, outcome,
and limitations. Previous attempts remain part of the finding history.

A material claim or evidence change requires revalidation. The requirement
propagates to findings that depend directly or transitively on the changed
finding. These dependent findings must not be delivered as current until
they have been revalidated.

Document evidence validation does not, by itself, establish external
real-world truth. Findings and confidence must retain their stated
limitations.


## MC-14 — Combined Document Integrity Validation

The package-level helper `scripts/validate_multi_document_security.py`
checks document ownership and referential integrity across security records.

The combined entry point `scripts/validate_document_integrity.py` invokes
both the existing evidence-integrity helper and the multi-document security
validator. Call it after Shared Context JSON Schema validation.

The combined checks cover document identity, evidence relationships,
document-scoped security findings and assessments, access/extraction/
validation records, redaction results, lifecycle references and monitoring
events.

These checks are implemented and tested at package level. Automatic invocation
by the complete orchestration runtime, workflow scheduling and process
isolation remain separate requirements and must not be inferred from these
tests.
