# MC-15 — Runtime, Dependencies and Compatibility

**Status:** Package-level correction scope complete
**Verification date:** 2026-12-29
**Branch:** main
**Commit/push:** Not performed.

## 1. Original Audit Traceability

| Correction | Original concern | Disposition |
|---|---|---|
| CT-03 | Distinguish Python 3.14.4 development evidence from Python 3.13.5 runtime evidence. | Corrected; current full regression and historical partial evidence are distinguished. |
| CT-05 | Preserve test scope, environment and limitations with test counts. | Corrected; historical counts are labeled and latest full regression is recorded. |
| CT-06 | Define compatibility across operating systems, Python versions and host restrictions. | Addressed through a compatibility verification matrix. |
| CT-18 | Link implementation claims to test evidence, runtime version and scope. | Addressed through recorded command, environment and limitations. |
| CT-19 | Separate blocked, partial and untested capabilities. | Addressed; untested configurations are not represented as passing. |

Original audit references: CT-03, CT-05 and CT-06, pages 1836–1837; CT-18 and CT-19, pages 1847–1848.

## 2. Dependency Disposition

The root `requirements.txt` retains four pinned runtime dependencies:

- `pypdf==7.4.2`
- `python-docx==1.2.0`
- `openpyxl==3.1.5`
- `python-pptx==1.0.2`

No runtime dependency version was changed.

The existing root `requirements-dev.txt` separates test dependencies:

- `-r requirements.txt`
- `jsonschema[format]>=4.21,<5`
- `reportlab>=4.4,<6`

`jsonschema[format]` supports schema-validation tests. `reportlab` is used for PDF fixtures and test-document generation.

The archived MC-01 bundle was not modified.

Development dependency ranges are bounded but not exactly pinned. No lockfile or bit-for-bit reproducible environment is claimed.

## 3. Files Updated

- `README.md` — corrected Python compatibility wording; added development/test installation, canonical test command, environment snapshot command and development requirements to project structure.
- `references/compatibility-and-testing.md` — documented test-only dependencies, historical test counts, Python evidence and compatibility matrix.
- `scripts/test_environment.py` — added ReportLab to captured dependency versions.
- `tests/test_security_monitoring.py` — added an assertion for ReportLab in the environment snapshot.

The compatibility matrix records:

- WSL2/Linux with CPython 3.14.4: VERIFIED for the latest full regression.
- CPython 3.13.5: PARTIAL / HISTORICAL; earlier exact script build tested for PPTX and Markdown.
- Native Windows and macOS: NOT TESTED.
- Host-specific capabilities: CONDITIONAL.
- Other OS/Python combinations: NOT TESTED.

Historical Python 3.13.5 script build SHA-256:
`39d87dbac30076102fa26e7bb8f502cc7bd9f2c31a48468bcf31542946a954ad`

## 4. Final Test Evidence

Canonical command:

`python -m unittest discover -s tests -q`

Result on 2026-12-29:

- 344 tests passed.
- 0 failures.
- 0 errors.
- Runtime: 16.341 seconds.

Additional checks:

| Check | Result |
|---|---|
| Focused security monitoring tests | 25/25 PASS |
| Python compilation | PASS |
| `python -m pip check` | No broken requirements |
| Environment snapshot | PASS |
| ReportLab version capture | PASS |
| `git diff --check` | PASS |

Captured environment:

- CPython 3.14.4
- Linux under WSL2, x86_64
- jsonschema 4.26.0
- pypdf 7.4.2
- openpyxl 3.1.5
- python-docx 1.2.0
- python-pptx 1.0.2
- reportlab 5.2.0

The malformed-PDF test emitted the known non-fatal `EOF marker not found` diagnostic; the test passed.

## 5. Remaining Limitations

1. The current working-tree extractor and full regression suite have not been rerun on Python 3.13.5.
2. Native Windows, macOS and other unlisted configurations remain untested.
3. Host-specific file access, permissions, temporary storage and end-to-end integrations remain conditional.
4. Development dependency ranges are not exact locks.
5. A clean isolated installation from scratch was not part of this verification.
6. Package regression does not prove that all ActionLens orchestration/runtime features are integrated.

## 6. Release Boundaries

- No Git commit or push was performed.
- Existing untracked files, backups, fixtures and archived bundles were preserved.
- The separate ActionLens application repository was not modified.
- Agensi ActionLens v1.3 remains unchanged.
- No publication is authorized by this report.

## 7. Closeout Assessment

**MC-15 package-level correction scope:** COMPLETE.

**Universal runtime/platform compatibility:** NOT ESTABLISHED.

**Release readiness:** Not established by MC-15 alone. MC-16, MC-17, MC-18 and Phases C, D and E remain pending.
