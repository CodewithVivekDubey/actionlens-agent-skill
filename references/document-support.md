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
- Headers, footers and advanced layout features may require additional handling.
- Comments and tracked changes are not guaranteed to be fully represented.

### 4.3 Source References

References should identify:

- Paragraph numbers.
- Table numbers.
- Row and cell locations.

## 5. Text Documents

### 5.1 TXT Files

Plain text files are processed using Python's standard file-handling capabilities.

Supported content includes readable text and line-based organization.

Potential limitations include:

- Character encoding issues.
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

Source references should use headings or line numbers.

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

- Formula calculation is not performed by openpyxl.
- Cached formula results may be missing or outdated.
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

- Delimiter differences may affect parsing.
- Encoding problems may affect text.
- Missing or inconsistent headers may complicate interpretation.
- Large datasets may require selective processing.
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
- Text block or shape where possible.
- Table and cell locations where applicable.

## 9. Document Access Methods

ActionLens supports two primary access methods.

### 9.1 Native Document Reading

Use native reading when:

- The host exposes document content.
- The content is accessible.
- The available content is sufficient for the requested analysis.

Native reading may support formats beyond those implemented in the Python extractor, depending on the host.

Such support must not be assumed without verification.

### 9.2 Python Extraction

Use Python extraction when:

- Native reading is unavailable or insufficient.
- Local file access is available.
- Python execution is available.
- Required dependencies are available.

The standalone extraction script must be used according to its documented interface.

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

- Fully accessible content.
- Partially accessible content.
- Inaccessible content.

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

Automated extraction tests currently pass 42 test cases.

### Architecture Defined; Additional Integration Pending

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