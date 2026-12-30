# MC-16 Closeout Report
## JSON CLI Output vs Input

**Status:** Package-level correction scope complete
**Verification date:** 2026-12-29
**Project:** ActionLens Agent Skill

## 1. Objective

Clarify the distinction between JSON-formatted output produced by the
standalone document extraction CLI and JSON files supplied as document input.

The correction does not add JSON document-input support or change the
extractor's runtime behavior.

## 2. Original Audit Traceability

### CT-04 — JSON Output Structure vs JSON Input Support
- Original audit location: printed PDF pages 1836–1837.
- Priority: High.
- Correction: Distinguish validation of the CLI's JSON output structure
  from support for JSON files as extraction input.
- Resolution: Documentation now identifies JSON as CLI output serialization.
  Dedicated tests verify that `.json` input is rejected.

### CT-17 — Standalone JSON CLI Purpose
- Original audit location: printed PDF pages 1847–1848.
- Priority: High.
- Correction: Clarify the exact purpose of the standalone JSON CLI and
  distinguish its output format from supported input document formats.
- Resolution: The CLI is documented as a document-extraction CLI that emits
  structured JSON to standard output. JSON is not an accepted input format.

## 3. Verified Existing Behavior

The extractor's supported input extensions remain:

- `.pdf`
- `.docx`
- `.txt`
- `.md`
- `.xlsx`
- `.csv`
- `.pptx`

The CLI accepts a document file path as its positional input argument.
It serializes the extraction result using JSON and writes it to standard
output (`stdout`).

The `.json` extension is not included in `SUPPORTED_FORMATS`.
A JSON file supplied as input produces an unsupported-format error.

No JSON input parser or new input format was introduced.

## 4. Files Changed

1. `README.md`
   - Clarified the CLI input argument and JSON stdout output.
   - Replaced ambiguous standalone JSON CLI terminology.

2. `references/document-support.md`
   - Clarified that JSON describes the CLI output serialization format.
   - Explicitly stated that `.json` is not a supported input extension.

3. `references/compatibility-and-testing.md`
   - Clarified the standalone CLI's purpose.
   - Distinguished JSON stdout structure testing from JSON document-input support.
   - Updated the latest canonical full-package regression record to 346 tests.

4. `tests/test_extract_document.py`
   - Added `test_json_input_format_is_not_supported`.
   - Added `test_cli_json_input_is_not_supported`.

The extractor implementation was not modified for MC-16.

## 5. Test and Verification Evidence

### Focused MC-16 tests
- Tests: 2
- Result: PASS
- Failures: 0
- Errors: 0
- Runtime: 3.524 seconds

### Complete extraction test module
Command:

`python -m unittest tests.test_extract_document -v`

- Tests: 65
- Result: PASS
- Failures: 0
- Errors: 0
- Runtime: 20.124 seconds

### Full package regression
Command:

`python -m unittest discover -s tests -v`

- Tests: 346
- Result: PASS
- Failures: 0
- Errors: 0
- Runtime: 19.836 seconds

The malformed-PDF test emitted the message `EOF marker not found`,
but the test passed. This did not cause a suite failure.

### Additional checks
- `git diff --check`: PASS.
- Ambiguous terminology search: no remaining matches for the checked
  obsolete standalone JSON CLI labels.
- Backup comparison: MC-16 deltas were limited to the four files listed above.
- The final compatibility record identifies 346 tests as the latest
  canonical full-package regression result.

## 6. Backup and Preservation

Pre-change backup directory:

`backups/mc16-before-update-20261229-185521`

SHA-256 hashes:

- `README.md`:
  `608f85e1816c176b2420bb2b1d72c9d70eb6c27daa859041b7c292aaccee57d2`
- `references/document-support.md`:
  `a5494f16fa1fa7462e25cffbe9bfdb94bfce87d397a38bf6867becb5d88179f3`
- `references/compatibility-and-testing.md`:
  `361aed3f07141499c468497141ee46e821ec1a4a6c1e060246bae7247940806c`
- `tests/test_extract_document.py`:
  `6e5e4279d4621cbc80ca7cb74c94ac1da92b37ac7d0913ff50eab9853a9fabd0`

Existing unrelated modifications, untracked files, fixtures, historical bundles,
and prior correction backups were preserved.

## 7. Limitations and Scope Boundaries

- JSON document input remains unsupported by design.
- This correction verifies the existing CLI contract; it does not establish
  compatibility across untested operating systems or Python versions.
- Full regression evidence applies to the tested repository environment.
- Runtime workflow orchestration and other pending correction-plan items
  remain outside MC-16.
- No claim is made that every ActionLens architecture component is integrated
  into the standalone extractor.

## 8. Release and Publication Boundary

- No commit or push was performed as part of MC-16.
- No Agensi listing, skill package publication, or public release was changed.
- The published Agensi listing remains v1.3 pending completion of the
  remaining correction plan and final release-readiness audit.

## 9. Closeout Decision

**CT-04:** Addressed at package documentation and test-evidence scope.

**CT-17:** Addressed at package documentation and test-evidence scope.

**MC-16:** Package-level correction scope complete.

The standalone CLI's contract is now explicit: supported document files are
inputs; structured JSON is the CLI output format; `.json` files are not
supported extraction inputs.
