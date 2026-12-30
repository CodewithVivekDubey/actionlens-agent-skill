# Document Support

## 1. Purpose and Scope

This document defines the document formats supported by ActionLens, their extraction methods, known limitations and handling requirements.

ActionLens supports document analysis through two primary approaches:

1. Native document reading provided by the host environment.
2. Python-based document extraction using the standalone extraction engine.

The actual processing method depends on available host capabilities and document accessibility.

## 2. Supported Document Formats

The current Python extraction engine supports seven formats.

| Format | Extension | Extraction Library | Status |
|---|---|---|---|
| PDF | `.pdf` | pypdf | Implemented |
| Word | `.docx` | python-docx | Implemented |
| Text | `.txt` | Python standard library | Implemented |
| Markdown | `.md` | Python standard library | Implemented |
| Excel | `.xlsx` | openpyxl | Implemented |
| CSV | `.csv` | Python standard library | Implemented |
| PowerPoint | `.pptx` | python-pptx | Implemented |

These formats have been implemented in the extraction engine. Their support does not guarantee perfect extraction of every document structure or embedded object.

The standalone extraction CLI accepts a file in one of these seven formats and
prints its structured extraction result as JSON to standard output (`stdout`).
This describes the CLI's output format, not JSON document input support:
`.json` is not a supported input extension.

## 3. PDF Documents

### 3.1 Extraction Capabilities

ActionLens uses `pypdf` for PDF text extraction.

Supported extraction includes:

- Text content.
- Page-based content organization.
- Page-level source references.
- Basic document metadata where available.

### 3.2 Limitations

- Scanned PDFs may not contain extractable text.
- OCR is not implemented in the Python extraction engine.
- Complex layouts may produce imperfect reading order.
- Tables may lose their original visual structure.
- Embedded images are not necessarily converted into text.
- Password-protected documents may be inaccessible.

### 3.3 Source References

PDF evidence should reference page numbers.

If page content is inaccessible, affected findings must disclose the limitation.

## 4. Word Documents

### 4.1 Extraction Capabilities

ActionLens uses `python-docx` for DOCX extraction.

Supported content includes:

- Paragraph text.
- Tables.
- Table rows and cells.
- Structured document text.

### 4.2 Limitations

- Complex formatting may not be preserved.
- Text inside images may not be extracted.
- Embedded objects may remain inaccessible.
- Available section headers and footers are extracted, including default, first-page, and even-page variants where present. Complex formatting, comments, and tracked changes are not guaranteed to be fully represented.
- Comments and tracked changes are not guaranteed to be fully represented.

### 4.3 Source References

References should identify:

- Paragraph numbers.
- Table numbers.
- Row and cell locations.
- Header/footer section, part, and variant where extracted.

## 5. Text Documents

### 5.1 TXT Files

Plain text files are processed using Python's standard file-handling capabilities.

Supported content includes readable text and line-based organization.

Potential limitations include:

- UTF-8/UTF-8-SIG is preferred; CP1252 and Latin-1 fallbacks are recorded when required.
- Inconsistent line endings.
- Binary or malformed content.

Source references should use line numbers where available.

### 5.2 Markdown Files

Markdown files are processed as text.

Supported content includes:

- Headings.
- Paragraphs.
- Lists.
- Tables represented in Markdown syntax.
- Code blocks.
- Links and references.

The extractor does not guarantee rendering or interpretation of every Markdown extension.

Source references include line numbers and, for Markdown, the most recent heading when available.

## 6. Excel Documents

### 6.1 Extraction Capabilities

ActionLens uses `openpyxl` for XLSX extraction.

Supported content includes:

- Workbook sheets.
- Cell values.
- Rows and columns.
- Worksheet-level organization.
- Basic cell-level references.

### 6.2 Limitations

- Formula cells are extracted as formula text; the current extractor does not calculate formulas.
- Cached formula results are not read or verified by the current extractor.
- External data connections may not be available.
- Charts and visualizations may not be fully represented.
- Complex formatting may not be preserved.
- Macros in XLSM files are outside the current supported format scope.

### 6.3 Source References

Excel evidence should identify:

- Worksheet name.
- Cell address.
- Relevant cell range.

Formula text and calculated values must not be confused.

If a formula result cannot be verified, ActionLens must disclose that limitation.

## 7. CSV Documents

### 7.1 Extraction Capabilities

CSV files are processed using Python's standard CSV handling capabilities.

Supported content includes:

- Rows.
- Columns.
- Header information.
- Cell values.
- Tabular relationships.

### 7.2 Limitations

- The extractor attempts comma, semicolon, tab, and pipe delimiter detection; uncertain detection falls back to comma with a warning.
- UTF-8/UTF-8-SIG is preferred, with recorded CP1252/Latin-1 fallback when required.
- Missing or inconsistent headers may complicate interpretation.
- The current extractor does not silently omit rows through a separate row-count limit; file-size and resource limits still apply.
- CSV files do not preserve spreadsheet formatting or formulas.

### 7.3 Source References

References should identify row numbers and column names or positions.

## 8. PowerPoint Documents

### 8.1 Extraction Capabilities

ActionLens uses `python-pptx` for PPTX extraction.

Supported content includes:

- Slide text.
- Text within supported shapes.
- Slide organization.
- Table content where accessible.

### 8.2 Limitations

- Text inside images may not be extracted.
- Speaker notes are not extracted by the current Python extraction engine.
- Complex SmartArt may not be fully represented.
- Chart data and visual interpretation are not extracted by the current Python extraction engine.
- Animations and transitions are not preserved as analytical content.
- Visual positioning and design may be lost.

### 8.3 Source References

References should identify:

- Slide number.
- Shape index, shape name, and shape type for extracted or recognized unsupported shapes.
- Table and cell locations where applicable.

## 9. Document Access Methods

ActionLens supports three document content access methods:

1. Native AI host document reading.
2. Python extraction using authorized local file access.
3. User-provided pasted text.

Local file access is a prerequisite for Python extraction. It is a host
capability, not a separate document-content access method.

Select the safest method that provides sufficient content for the user's
requested analysis. Access selection must consider security restrictions,
actual content availability, completeness, and required capabilities.

### 9.1 Native Document Reading

Use native reading when:

- The host exposes actual document content.
- The content is accessible and sufficiently complete for the requested analysis.
- Applicable security checks permit processing.

Native reading may support formats beyond those implemented in the Python
extractor, depending on the host. Such support must not be assumed without
verification.

### 9.2 Python Extraction

Use Python extraction when:

- Native reading is unavailable or insufficient.
- Access to the specific user-authorized local file is available.
- Python execution is available.
- All required dependencies are available.
- File validation and applicable security checks permit processing.

The standalone extraction script must be used according to its documented
interface. Dependency availability alone does not establish successful
script execution or successful document access.

### 9.3 User-Provided Pasted Text

Use pasted text when the user explicitly supplies document content and
native reading or Python extraction is unavailable or insufficient.

- Analyze only the content actually supplied.
- Preserve the user's original analysis objective.
- Disclose when the supplied text may represent only part of the source.
- Do not claim that the complete original document was accessed unless
  that is established by evidence.

## 10. Extraction Requirements

All extraction methods should preserve:

- Document identity.
- Original filename where available.
- Document format.
- Extracted content.
- Source references.
- Extraction warnings.
- Processing status.

Extraction must not silently discard known limitations.

The extracted content must be validated before analysis begins.

## 11. File Size and Archive Limits

The current extraction engine applies these limits:

| Control | Limit |
|---|---:|
| Maximum file size | 25 MB |
| Maximum uncompressed size | 100 MB |
| Maximum ZIP entries | 2,000 |

These limits help control resource consumption and archive-related risks.

Files exceeding supported limits must be rejected or handled through an explicitly supported alternative.

The system must not silently bypass these restrictions.

## 12. Unsupported and Partially Supported Content

Some content may remain inaccessible even when the parent document format is supported.

Examples include:

- Scanned images without OCR.
- Embedded documents.
- Unsupported attachments.
- Complex charts.
- Audio and video content.
- Password-protected content.
- Unsupported document extensions.

ActionLens must distinguish:

- Fully accessible content: all content within the intended analysis scope is available for processing.
- Partially accessible content: some content is available, but one or more portions cannot be accessed or extracted.
- Inaccessible content: no usable content is available for the intended analysis.

An unsupported parent document format is a format-support outcome, not partially accessible content: the document cannot be processed through the current supported extraction path.

By contrast, when a supported parent document contains an unsupported or inaccessible embedded element, classify the document as partially accessible if other usable content remains. Classify it as inaccessible when no usable content remains for the intended analysis.

Accessibility describes content availability; processing status describes the outcome of a processing stage. Record both where applicable, and do not use "unsupported format", "partially accessible", and "inaccessible" interchangeably.

It must never claim complete document analysis when only part of the content was available.

## 13. Multi-Document Support

ActionLens should support multiple documents in a single analysis session.

Requirements:

- Maintain individual document identities.
- Preserve document-specific extraction results.
- Maintain source references independently.
- Track warnings separately.
- Support different formats within one session.
- Identify contradictions across documents.
- Allow partial processing where safe.
- Prevent accidental mixing of document evidence.

A failure in one document must not silently invalidate successfully processed documents.

## 14. Content Validation After Extraction

Before analysis, extracted content must be checked for:

- Empty or missing content.
- Unexpected extraction failures.
- Incomplete document coverage.
- Invalid or missing source references.
- Structural inconsistencies.
- Extraction warnings.

Post-extraction security checks must also be performed according to the security architecture.

Content that cannot be reliably validated must retain an appropriate limitation status.

## 15. Document Support and Workflow Selection

Document format alone must never determine which analysis workflow is selected.

Workflow selection must consider:

- User intent.
- Document content.
- Relevant context.
- Confidence in the selected workflow.

For example, a PDF may contain a resume, financial statement, research paper or legal agreement.

The format identifies the extraction method, not the analysis objective.

## 16. Adding Future Format Support

Future format support should follow a controlled process:

1. Identify the format and expected use cases.
2. Select an appropriate extraction method or library.
3. Define supported content structures.
4. Define source reference conventions.
5. Identify security and resource risks.
6. Implement extraction.
7. Add automated tests.
8. Test malformed and unsupported files.
9. Document known limitations.
10. Update README and supported-format documentation.

A format must not be advertised as supported before its implementation and verification.

## 17. Current Implementation Status

### Implemented

The standalone extraction engine currently supports:

- PDF.
- DOCX.
- TXT.
- Markdown.
- XLSX.
- CSV.
- PPTX.

At Phase D verification on 2026-12-30, `python -m unittest tests.test_extract_document -v` passed 74 extraction and CLI tests. The latest canonical full-project regression passed 359 tests with 0 failures and 0 errors in 19.174 seconds on 2026-12-30.

### Architecture Defined and Future Capabilities; Integration Pending

- Native-first document access.
- Intelligent fallback.
- Host-specific document reading.
- Comprehensive multi-document orchestration.
- Advanced OCR support.
- Extended embedded-content extraction.
- Additional document formats.

These features must not be described as fully implemented until developed and tested.

## 18. Related Documentation

- `README.md`
- `SKILL.md`
- `references/system-requirements.md`
- `references/execution-contract.md`
- `references/architecture.md`
- `references/shared-context-schema.md`
- `references/evidence-validation.md`
- `references/security-and-privacy.md`
- `references/compatibility-and-testing.md`

## 19. Final Document Support Principle

ActionLens must clearly communicate what it can access, extract and validate.

A supported file extension does not guarantee complete content extraction.

Every analysis must disclose relevant extraction limitations and preserve the distinction between accessible content and inaccessible document information.