# MC-18 Closeout Report — Format Support and Future Capabilities

## Status

**PACKAGE-LEVEL CORRECTION SCOPE CLOSED**

Original correction points: DS-17, DS-18, DS-19.

## Findings and Corrections

| ID | Requirement | Resolution | Status |
|---|---|---|---|
| DS-17 | Synchronize supported formats and test evidence with actual implementation. | Confirmed seven supported formats. Updated extraction/CLI test evidence to 65 passing tests and full-package regression evidence to 349 passing tests. | CLOSED |
| DS-18 | Distinguish native-first access and intelligent fallback design from implemented runtime behavior. | Removed the native-first claim from README key features; documented runtime integration as pending. Architecture text now explicitly identifies the strategy as a design specification. | CLOSED |
| DS-19 | Keep advanced OCR and embedded-content extraction classified as future capabilities. | Preserved current OCR, image, chart, speaker-note and extended embedded-content limitations. No unsupported capability was advertised as implemented. | CLOSED |

## Verified Format Support

The Python extraction engine supports seven input formats:

- PDF (`.pdf`)
- Word (`.docx`)
- Text (`.txt`)
- Markdown (`.md`)
- Excel (`.xlsx`)
- CSV (`.csv`)
- PowerPoint (`.pptx`)

JSON remains an extraction-result serialization format, not a supported input format.

## Implementation Boundaries

- PDF text extraction uses pypdf. OCR is not implemented; image-based pages can produce no-extractable-text warnings.
- XLSX extraction reads worksheet rows and formula text. Formula calculation and cached formula-result verification are not performed.
- PPTX extraction reads slide text and tables. Chart data, image interpretation, visual layout and speaker notes are not extracted by the current engine.
- Native-first host access, intelligent fallback orchestration and host-specific reading remain runtime integration work.
- Additional formats and advanced OCR/embedded-content extraction remain future capabilities.
- No extractor runtime code was changed as part of MC-18. These implementation items remain candidates for the later extraction-engine improvement phase.

## Test Evidence

| Verification | Result |
|---|---|
| `python -m unittest tests.test_extract_document -v` | 65 tests passed |
| `python -m unittest discover -s tests -v` | 349 tests passed, 0 failures, 0 errors |
| Full regression duration | 22.817 seconds |
| Python version | CPython 3.14.4 |
| Stale 42-test documentation check | PASS — no stale claim found |
| `git diff --check` | PASS |
| Architecture completion criteria review | PASS — retained as completion conditions, not current implementation claims |

The 349-test full regression was rerun during MC-18 verification; the compatibility record has been advanced accordingly.

## Files Updated

- `README.md`
- `references/architecture.md`
- `references/document-support.md`
- `references/compatibility-and-testing.md`

## Backup

Pre-update backup directory:

`backups/mc18-before-update-20261229-193831`

The compatibility document was additionally copied into this backup before its MC-18 verification record was updated.

## Scope Limitations

This closeout does not claim implementation of OCR, image extraction, chart interpretation, speaker-note extraction, native-first runtime orchestration or additional file formats. These remain outside the completed MC-18 documentation correction scope.

No commit, push, Agensi listing update or publication was performed.

## Final Status

**DS-17: CLOSED**
**DS-18: CLOSED**
**DS-19: CLOSED**

**MC-18 package-level correction scope: CLOSED.**
