"""Extract text and structured references from supported ActionLens documents.

The public result retains the original ``status``, ``content``,
``source_references``, ``warnings`` and ``error`` keys for compatibility, while
adding a canonical extraction status, common metadata, and structured
error/warning records suitable for downstream shared-context handling.
"""

from __future__ import annotations

import argparse
import csv
import io
import stat
import json
import sys
import zipfile
from pathlib import Path
from typing import Any

# Format-specific dependencies are isolated so one missing package
# does not prevent the extraction module from loading.
_DEPENDENCY_ERRORS = {}

try:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph
except ImportError as error:
    Document = None
    Table = None
    Paragraph = None
    _DEPENDENCY_ERRORS["docx"] = error

try:
    from openpyxl import load_workbook
except ImportError as error:
    load_workbook = None
    _DEPENDENCY_ERRORS["xlsx"] = error

try:
    from pptx import Presentation
except ImportError as error:
    Presentation = None
    _DEPENDENCY_ERRORS["pptx"] = error

try:
    from pypdf import PdfReader
except ImportError as error:
    PdfReader = None
    _DEPENDENCY_ERRORS["pdf"] = error


SUPPORTED_FORMATS = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".txt": "txt",
    ".md": "md",
    ".xlsx": "xlsx",
    ".csv": "csv",
    ".pptx": "pptx",
}

MAX_FILE_SIZE_MB = 25
MAX_UNCOMPRESSED_SIZE_MB = 100
MAX_ZIP_ENTRIES = 2000


def detect_file_format(file_path):
    path = Path(file_path)
    return SUPPORTED_FORMATS.get(path.suffix.lower())


def validate_document(file_path):
    if not file_path:
        return {"valid": False, "error": "File path is empty."}

    try:
        path = Path(file_path)
    except (TypeError, ValueError):
        return {"valid": False, "error": "Invalid file path."}

    file_format = detect_file_format(path)
    if file_format is None:
        return {"valid": False, "error": "Unsupported file format."}

    # Inspect the filesystem before attempting document processing.
    try:
        file_stat = path.stat()
    except FileNotFoundError:
        return {
            "valid": False,
            "error": "File does not exist.",
            "error_type": "file_not_found",
        }
    except PermissionError as error:
        return {
            "valid": False,
            "error": f"Permission denied while accessing the document: {error}",
            "error_type": "permission_denied",
        }
    except OSError as error:
        return {
            "valid": False,
            "error": f"Unable to access the document: {error}",
            "error_type": "filesystem_access_error",
        }

    if not stat.S_ISREG(file_stat.st_mode):
        return {
            "valid": False,
            "error": "The provided path is not a file.",
        }

    max_size = MAX_FILE_SIZE_MB * 1024 * 1024

    if file_stat.st_size > max_size:
        return {
            "valid": False,
            "error": f"File exceeds the {MAX_FILE_SIZE_MB} MB size limit.",
        }

    try:
        if file_format == "pdf":
            with path.open("rb") as file:
                if b"%PDF-" not in file.read(1024):
                    raise ValueError("Invalid PDF file signature.")

        elif file_format in ("docx", "xlsx", "pptx"):
            # Open explicitly so permission and filesystem failures
            # are not silently interpreted as an invalid ZIP file.
            with path.open("rb") as document_file:
                if not zipfile.is_zipfile(document_file):
                    raise ValueError("Invalid Office document structure.")

                document_file.seek(0)

                with zipfile.ZipFile(document_file, "r") as archive:
                    entries = archive.infolist()

                    if len(entries) > MAX_ZIP_ENTRIES:
                        raise ValueError(
                            "Office document contains too many ZIP entries."
                        )

                    total_uncompressed_size = sum(
                        entry.file_size for entry in entries
                    )
                    max_uncompressed_size = (
                        MAX_UNCOMPRESSED_SIZE_MB * 1024 * 1024
                    )

                    if total_uncompressed_size > max_uncompressed_size:
                        raise ValueError(
                            "Office document exceeds the uncompressed size limit."
                        )

                    if any(entry.flag_bits & 0x1 for entry in entries):
                        raise ValueError(
                            "Encrypted Office documents are not supported."
                        )

                    if archive.testzip() is not None:
                        raise ValueError(
                            "Office document contains corrupted data."
                        )

                    required_files = {
                        "docx": "word/document.xml",
                        "xlsx": "xl/workbook.xml",
                        "pptx": "ppt/presentation.xml",
                    }

                    if required_files[file_format] not in archive.namelist():
                        raise ValueError(
                            "Invalid Office document structure."
                        )

    except FileNotFoundError:
        return {
            "valid": False,
            "error": "File does not exist.",
            "error_type": "file_not_found",
        }
    except PermissionError as error:
        return {
            "valid": False,
            "error": f"Permission denied while accessing the document: {error}",
            "error_type": "permission_denied",
        }
    except OSError as error:
        return {
            "valid": False,
            "error": f"Unable to access the document: {error}",
            "error_type": "filesystem_access_error",
        }
    except (ValueError, zipfile.BadZipFile) as error:
        return {
            "valid": False,
            "error": f"Invalid {file_format.upper()} file: {error}",
        }

    return {
        "valid": True,
        "filename": path.name,
        "format": file_format,
        "error": None,
    }


def _new_format_result() -> dict[str, Any]:
    return {
        "content_parts": [],
        "source_references": [],
        "warnings": [],
        "errors": [],
        "limitations": [],
        "metadata": {},
    }


def _add_warning(
    result: dict[str, Any],
    message: str,
    *,
    stage: str,
    category: str = "extraction_warning",
    impact: str = "May limit extracted content or its interpretation.",
) -> None:
    result["warnings"].append(str(message))
    result.setdefault("warning_details", []).append(
        {
            "stage": stage,
            "category": category,
            "message": str(message),
            "impact": impact,
        }
    )


def _add_error(
    result: dict[str, Any],
    error: Exception | str,
    *,
    stage: str,
    error_type: str,
    recoverable: bool,
    recovery_action: str | None,
    severity: str = "medium",
) -> None:
    message = str(error)
    result["errors"].append(
        {
            "stage": stage,
            "error_type": error_type,
            "severity": severity,
            "message": message,
            "recoverable": recoverable,
            "recovery_action": recovery_action,
            "status": "active" if recoverable else "unresolved",
            "recovery_history": [],
        }
    )


def _completeness_status(
    total_units: int | None,
    processed_units: int,
    failed_units: int,
    partially_processed_units: int,
    *,
    iteration_complete: bool = True,
) -> str:
    if failed_units > 0 or partially_processed_units > 0:
        return (
            "partial"
            if processed_units > 0 or partially_processed_units > 0
            else "failed"
        )
    if iteration_complete and total_units is not None:
        return "complete"
    if iteration_complete and total_units is None:
        return "complete"
    return "unknown"


def _build_metadata(
    file_format: str | None,
    *,
    unit_type: str | None = None,
    total_units: int | None = None,
    processed_units: int = 0,
    failed_units: int = 0,
    partially_processed_units: int = 0,
    iteration_complete: bool = True,
    **format_details: Any,
) -> dict[str, Any]:
    completeness_status = _completeness_status(
        total_units,
        processed_units,
        failed_units,
        partially_processed_units,
        iteration_complete=iteration_complete,
    )
    metadata = {
        "format": file_format,
        "unit_type": unit_type,
        "total_units": total_units,
        "processed_units": processed_units,
        "failed_units": failed_units,
        "completeness": {
            "status": completeness_status,
            "total_units": total_units,
            "processed_units": processed_units,
            "failed_units": failed_units,
            "partially_processed_units": partially_processed_units,
        },
        # The extractor currently has no truncation mechanism. Keep this false
        # unless a future implementation actually omits content due to a limit.
        "truncated": False,
    }
    metadata.update(format_details)
    return metadata


def _make_error_records(errors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    records = []
    for index, item in enumerate(errors, start=1):
        records.append(
            {
                "error_id": f"extraction-error-{index:04d}",
                "stage": item["stage"],
                "document_id": None,
                "error_type": item["error_type"],
                "severity": item["severity"],
                "message": item["message"],
                "recoverable": item["recoverable"],
                "recovery_action": item["recovery_action"],
                "status": item["status"],
                "recovery_history": item.get("recovery_history", []),
            }
        )
    return records


def _make_warning_records(
    warnings: list[str], warning_details: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    records = []
    details_by_message: dict[str, list[dict[str, Any]]] = {}
    for detail in warning_details:
        details_by_message.setdefault(detail["message"], []).append(detail)

    for index, message in enumerate(warnings, start=1):
        candidates = details_by_message.get(message, [])
        detail = candidates.pop(0) if candidates else {}
        records.append(
            {
                "warning_id": f"extraction-warning-{index:04d}",
                "stage": detail.get("stage", "document_extraction"),
                "document_id": None,
                "category": detail.get("category", "extraction_warning"),
                "message": message,
                "impact": detail.get(
                    "impact", "May limit extracted content or its interpretation."
                ),
                "status": "active",
                "resolution": None,
            }
        )
    return records


def _finalize_result(
    file_path: Any,
    file_format: str | None,
    format_result: dict[str, Any],
    *,
    forced_status: str | None = None,
) -> dict[str, Any]:
    content = "\n\n".join(
        part for part in format_result.get("content_parts", []) if part
    )
    references = format_result.get("source_references", [])
    warnings = format_result.get("warnings", [])
    errors = list(format_result.get("errors", []))
    warnings = list(format_result.get("warnings", []))
    warning_details = format_result.get("warning_details", [])
    metadata = format_result.get("metadata") or _build_metadata(file_format)

    # Completeness is independent of extraction success. Missing or invalid
    # completeness information must never silently imply complete success.
    completeness = metadata.get("completeness")
    if not isinstance(completeness, dict):
        completeness = {"status": "unknown"}
        metadata["completeness"] = completeness

    completeness_status = completeness.get("status")
    if completeness_status not in {"complete", "partial", "failed", "unknown"}:
        completeness_status = "unknown"
        completeness["status"] = "unknown"

    has_usable_output = bool(content.strip() or references)

    if forced_status is not None:
        # Explicit orchestration decisions, including blocked, take precedence.
        status = forced_status
    elif completeness_status == "failed":
        status = "error"
    elif errors:
        status = "partial" if has_usable_output else "error"
    elif completeness_status == "complete":
        status = "success"
    elif completeness_status in {"partial", "unknown"}:
        status = "partial" if has_usable_output else "error"

    # Disclose incomplete or unverified completeness to downstream consumers.
    if (
        forced_status is None
        and completeness_status in {"partial", "unknown"}
        and has_usable_output
    ):
        completeness_warning = (
            "Extraction completeness is partial."
            if completeness_status == "partial"
            else "Extraction completeness could not be verified; the result is treated as partial."
        )
        if completeness_warning not in warnings:
            warnings.append(completeness_warning)

    # A failed result must carry an explanatory error even when a format
    # handler reported incomplete metadata without producing an error record.
    if status == "error" and not errors:
        messages = {
            "failed": "Extraction metadata reports that no processing units were successfully completed.",
            "partial": "Extraction was incomplete and produced no usable content.",
            "unknown": "Extraction completeness could not be established and no usable content is available.",
        }
        errors.append({
            "stage": "document_extraction",
            "error_type": "extraction_completeness_failure",
            "severity": "medium",
            "message": messages.get(
                completeness_status,
                "Extraction failed without a recorded error.",
            ),
            "recoverable": False,
            "recovery_action": None,
            "status": "unresolved",
            "recovery_history": [],
        })

    extraction_status = {
        "success": "successful",
        "partial": "partially_successful",
        "error": "failed",
        "blocked": "blocked",
    }.get(status, "failed")
    metadata["format"] = file_format
    metadata["extraction_status"] = extraction_status
    metadata.setdefault("truncated", False)

    error_message = None
    if status == "error" and errors:
        error_message = errors[0]["message"]

    error_records = _make_error_records(errors)
    warning_records = _make_warning_records(warnings, warning_details)
    limitations = list(format_result.get("limitations", []))

    return {
        "filename": (
            Path(file_path).name
            if isinstance(file_path, (str, Path))
            else (str(file_path) if file_path is not None else None)
        ),
        "format": file_format,
        # Legacy status retained; "partial" is the only new legacy-style value.
        "status": status,
        "extraction_status": extraction_status,
        "content": content,
        "source_references": references,
        "warnings": warnings,
        "error": error_message,
        "metadata": metadata,
        # Shape matches the Shared Context errors section.
        "errors": {
            "items": error_records,
            "warnings": warning_records,
            "limitations": limitations,
        },
    }


def _fatal_result(
    file_path: Any,
    file_format: str | None,
    message: str,
    *,
    stage: str,
    error_type: str,
    severity: str = "high",
) -> dict[str, Any]:
    result = _new_format_result()
    _add_error(
        result,
        message,
        stage=stage,
        error_type=error_type,
        recoverable=False,
        recovery_action=None,
        severity=severity,
    )
    result["metadata"] = _build_metadata(
        file_format,
        unit_type=None,
        total_units=None,
        processed_units=0,
        failed_units=1,
        iteration_complete=False,
    )
    return _finalize_result(file_path, file_format, result, forced_status="error")


def extract_pdf(path):
    result = _new_format_result()
    reader = PdfReader(str(path))
    page_count = len(reader.pages)
    pages_processed = 0
    pages_failed = 0
    pages_with_text = 0
    pages_without_text = 0

    for page_number, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception as error:
            pages_failed += 1
            _add_error(
                result,
                error,
                stage="pdf_page_extraction",
                error_type="page_extraction_error",
                recoverable=True,
                recovery_action=(
                    "Continue extracting remaining pages; this page remains unavailable."
                ),
            )
            _add_warning(
                result,
                f"Page {page_number}: Extraction failed; remaining pages were processed where possible.",
                stage="pdf_page_extraction",
                category="partial_page_extraction",
                impact="Content from this page is unavailable; other pages may still be usable.",
            )
            continue

        pages_processed += 1
        cleaned_text = text.strip()
        result["source_references"].append(
            {"page": page_number, "text": cleaned_text}
        )
        if cleaned_text:
            pages_with_text += 1
            result["content_parts"].append(cleaned_text)
        else:
            pages_without_text += 1
            warning = (
                f"Page {page_number}: No extractable text found. "
                "The page may be blank or image-based. OCR is not implemented."
            )
            _add_warning(
                result,
                warning,
                stage="pdf_page_extraction",
                category="text_not_available",
                impact="Text on this page may be absent from the extracted content.",
            )
            result["limitations"].append(
                f"Page {page_number} contains no extractable text; OCR is unsupported."
            )

    result["metadata"] = _build_metadata(
        "pdf",
        unit_type="page",
        total_units=page_count,
        processed_units=pages_processed,
        failed_units=pages_failed,
        page_count=page_count,
        pages_processed=pages_processed,
        pages_failed=pages_failed,
        pages_with_text=pages_with_text,
        pages_without_text=pages_without_text,
        content_completeness=(
            "unverified" if pages_without_text or pages_failed else "text_available"
        ),
    )
    return result


def extract_table_content(table):
    content_parts = []
    rows = []

    for row_number, row in enumerate(table.rows, start=1):
        cells = []
        seen_cells = set()
        for cell in row.cells:
            if cell._tc in seen_cells:
                continue
            seen_cells.add(cell._tc)
            cell_parts = []
            for block in cell.iter_inner_content():
                if isinstance(block, Paragraph):
                    text = block.text.strip()
                    if text:
                        cell_parts.append(text)
                elif isinstance(block, Table):
                    nested_content = extract_table_content(block)
                    if nested_content["content"]:
                        cell_parts.append(nested_content["content"])
            cell_text = "\n".join(cell_parts)
            cells.append(cell_text)

        rows.append({"row": row_number, "cells": cells})
        content_parts.append(" | ".join(cells))

    return {"rows": rows, "content": "\n".join(content_parts)}


def extract_docx(path):
    result = _new_format_result()
    document = Document(str(path))

    sections = []
    paragraph_number = 0
    table_number = 0
    blocks_processed = 0
    blocks_failed = 0
    iteration_complete = True

    def process_block(block, reference_prefix=None, section_number=None,
                      part=None, variant=None):
        nonlocal paragraph_number, table_number
        nonlocal blocks_processed, blocks_failed

        try:
            if isinstance(block, Paragraph):
                paragraph_number += 1
                text = block.text.strip()

                if text:
                    reference = {
                        "type": "paragraph",
                        "reference": (
                            f"{reference_prefix} paragraph {paragraph_number}"
                            if reference_prefix
                            else f"paragraph {paragraph_number}"
                        ),
                        "text": text,
                    }

                    if section_number is not None:
                        reference.update({
                            "section": section_number,
                            "part": part,
                            "variant": variant,
                        })

                    sections.append(reference)
                    result["content_parts"].append(text)

            elif isinstance(block, Table):
                table_number += 1
                table_result = extract_table_content(block)

                reference = {
                    "type": "table",
                    "reference": (
                        f"{reference_prefix} table {table_number}"
                        if reference_prefix
                        else f"table {table_number}"
                    ),
                    "rows": table_result["rows"],
                }

                if section_number is not None:
                    reference.update({
                        "section": section_number,
                        "part": part,
                        "variant": variant,
                    })

                sections.append(reference)

                if table_result["content"]:
                    result["content_parts"].append(
                        table_result["content"]
                    )

            blocks_processed += 1

        except Exception as error:
            blocks_failed += 1

            _add_error(
                result,
                error,
                stage="docx_block_extraction",
                error_type="document_block_extraction_error",
                recoverable=True,
                recovery_action=(
                    "Skip the affected block and continue extracting "
                    "remaining document content."
                ),
            )

            _add_warning(
                result,
                f"A DOCX content block could not be extracted: {error}",
                stage="docx_block_extraction",
                category="partial_block_extraction",
            )

    # Extract body paragraphs and tables in document order.
    iterator = iter(document.iter_inner_content())

    while True:
        try:
            block = next(iterator)

        except StopIteration:
            break

        except Exception as error:
            iteration_complete = False
            blocks_failed += 1

            _add_error(
                result,
                error,
                stage="docx_block_iteration",
                error_type="document_block_iteration_error",
                recoverable=True,
                recovery_action=(
                    "Preserve previously extracted blocks; "
                    "remaining body traversal stopped."
                ),
            )

            _add_warning(
                result,
                "DOCX body iteration stopped unexpectedly; "
                "previously extracted content was preserved.",
                stage="docx_block_iteration",
                category="partial_document_extraction",
            )
            break

        process_block(block)

    # Extract section headers and footers.
    processed_parts = set()

    section_variants = (
        ("header", "default_header"),
        ("first_page_header", "first_page_header"),
        ("even_page_header", "even_page_header"),
        ("footer", "default_footer"),
        ("first_page_footer", "first_page_footer"),
        ("even_page_footer", "even_page_footer"),
    )

    try:
        section_iterator = iter(document.sections)
    except (AttributeError, TypeError):
        section_iterator = iter(())

    for section_number, section in enumerate(
        section_iterator,
        start=1,
    ):
        for attribute, variant in section_variants:
            part = "header" if "header" in attribute else "footer"

            try:
                container = getattr(section, attribute)

                if container.is_linked_to_previous:
                    continue

                part_identity = id(container._element)

                if part_identity in processed_parts:
                    continue

                processed_parts.add(part_identity)

                prefix = (
                    f"section {section_number} "
                    f"{variant}"
                )

                iterator = iter(container.iter_inner_content())

                while True:
                    try:
                        block = next(iterator)

                    except StopIteration:
                        break

                    except Exception as error:
                        iteration_complete = False
                        blocks_failed += 1

                        _add_error(
                            result,
                            error,
                            stage="docx_header_footer_iteration",
                            error_type="header_footer_iteration_error",
                            recoverable=True,
                            recovery_action=(
                                "Preserve previously extracted content "
                                "and continue with other document parts."
                            ),
                        )

                        _add_warning(
                            result,
                            f"DOCX {prefix} iteration failed.",
                            stage="docx_header_footer_iteration",
                            category="partial_header_footer_extraction",
                        )
                        break

                    process_block(
                        block,
                        reference_prefix=prefix,
                        section_number=section_number,
                        part=part,
                        variant=variant,
                    )

            except Exception as error:
                iteration_complete = False
                blocks_failed += 1

                _add_error(
                    result,
                    error,
                    stage="docx_header_footer_extraction",
                    error_type="header_footer_access_error",
                    recoverable=True,
                    recovery_action=(
                        "Continue extracting other document sections "
                        "and preserve available content."
                    ),
                )

                _add_warning(
                    result,
                    f"DOCX section {section_number} "
                    f"{variant} could not be inspected.",
                    stage="docx_header_footer_extraction",
                    category="partial_header_footer_extraction",
                )

    result["source_references"] = sections

    if not any(result["content_parts"]):
        _add_warning(
            result,
            "The DOCX document contains no extractable text.",
            stage="docx_extraction",
            category="empty_extracted_content",
        )

    total_blocks = (
        blocks_processed + blocks_failed
        if iteration_complete
        else None
    )

    result["metadata"] = _build_metadata(
        "docx",
        unit_type="content_block",
        total_units=total_blocks,
        processed_units=blocks_processed,
        failed_units=blocks_failed,
        iteration_complete=iteration_complete,
        blocks_processed=blocks_processed,
        blocks_failed=blocks_failed,
    )

    return result


def extract_xlsx(path):
    result = _new_format_result()
    workbook = load_workbook(
        filename=path,
        read_only=True,
        data_only=False,
    )

    sheet_names = list(workbook.sheetnames)
    sheets_processed = 0
    sheets_failed = 0
    partially_processed_sheets = 0
    rows_processed = 0
    formula_count = 0

    try:
        for worksheet in workbook.worksheets:
            sheet_content = []
            sheet_references = []
            sheet_failed = False
            iterator = iter(worksheet.iter_rows(values_only=True))
            sheet_row_number = 0
            while True:
                try:
                    row = next(iterator)
                except StopIteration:
                    break
                except Exception as error:
                    sheet_failed = True
                    _add_error(
                        result,
                        error,
                        stage="xlsx_sheet_extraction",
                        error_type="worksheet_iteration_error",
                        recoverable=True,
                        recovery_action=(
                            f"Preserve rows already read and continue with other sheets; sheet {worksheet.title!r} is incomplete."
                        ),
                    )
                    _add_warning(
                        result,
                        f"Worksheet {worksheet.title!r} could not be fully read; extracted rows were preserved.",
                        stage="xlsx_sheet_extraction",
                        category="partial_sheet_extraction",
                    )
                    break

                rows_processed += 1
                formula_count += sum(
                    isinstance(value, str) and value.startswith("=")
                    for value in row
                )
                sheet_row_number += 1
                try:
                    values = [
                        str(value).strip() if value is not None else ""
                        for value in row
                    ]
                    if not any(values):
                        continue

                    sheet_content.append(" | ".join(values))
                    sheet_references.append(
                        {
                            "sheet": worksheet.title,
                            "row": sheet_row_number,
                            "values": values,
                        }
                    )
                except Exception as error:
                    sheet_failed = True
                    _add_error(
                        result,
                        error,
                        stage="xlsx_row_extraction",
                        error_type="worksheet_row_extraction_error",
                        recoverable=True,
                        recovery_action=(
                            f"Skip the affected row and continue reading worksheet {worksheet.title!r}."
                        ),
                    )
                    _add_warning(
                        result,
                        f"A row in worksheet {worksheet.title!r} could not be converted.",
                        stage="xlsx_row_extraction",
                        category="partial_row_extraction",
                    )
                    continue

            if sheet_content:
                result["content_parts"].append(
                    f"Sheet: {worksheet.title}\n" + "\n".join(sheet_content)
                )
                result["source_references"].extend(sheet_references)

            if sheet_failed:
                if sheet_content:
                    partially_processed_sheets += 1
                else:
                    sheets_failed += 1
            else:
                sheets_processed += 1
    finally:
        workbook.close()

    if formula_count:
        _add_warning(
            result,
            "Formula cells were extracted as formula text; cached results were not read or verified and formulas were not calculated.",
            stage="xlsx_formula_handling",
            category="formula_results_not_verified",
            impact="Formula text must not be interpreted as a calculated cell value.",
        )

    if not result["content_parts"]:
        _add_warning(
            result,
            "The Excel workbook contains no extractable data.",
            stage="xlsx_extraction",
            category="empty_extracted_content",
        )

    result["metadata"] = _build_metadata(
        "xlsx",
        unit_type="sheet",
        total_units=len(sheet_names),
        processed_units=sheets_processed,
        failed_units=sheets_failed,
        partially_processed_units=partially_processed_sheets,
        sheet_names=sheet_names,
        sheets_processed=sheets_processed,
        sheets_failed=sheets_failed,
        sheets_with_errors=sheets_failed + partially_processed_sheets,
        partially_processed_sheets=partially_processed_sheets,
        rows_processed=rows_processed,
        formula_extraction="formula_text",
        formula_count=formula_count,
        formula_cells_present=formula_count > 0,
        cached_formula_results="not_read" if formula_count else "not_applicable",
        formula_calculation="not_performed",
    )
    return result



def _decode_text_bytes(path):
    raw = path.read_bytes()

    try:
        return raw.decode("utf-8-sig"), "utf-8-sig", False
    except UnicodeDecodeError:
        if raw.startswith(b"\xef\xbb\xbf"):
            raw = raw[3:]

    try:
        return raw.decode("cp1252"), "cp1252", True
    except UnicodeDecodeError:
        return raw.decode("latin-1"), "latin-1", True



def extract_csv(path):
    result = _new_format_result()
    text, encoding, encoding_fallback_used = _decode_text_bytes(path)

    if encoding_fallback_used:
        _add_warning(
            result,
            f"CSV decoded using {encoding} fallback; the original encoding could not be established.",
            stage="csv_decoding",
            category="encoding_fallback",
            impact="Some characters may differ if the fallback encoding is not the original encoding.",
        )

    try:
        dialect = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|")
        delimiter = dialect.delimiter
    except csv.Error:
        dialect = csv.excel
        delimiter = ","
        _add_warning(
            result,
            "CSV delimiter could not be reliably detected; comma was used as the fallback.",
            stage="csv_delimiter_detection",
            category="delimiter_detection_fallback",
            impact="Rows may be interpreted incorrectly if the source uses another delimiter.",
        )

    rows_seen = 0
    rows_with_data = 0
    iteration_complete = True

    reader = csv.reader(
        io.StringIO(text, newline=""),
        dialect=dialect,
        strict=True,
    )
    previous_line_number = 0

    while True:
        try:
            row = next(reader)
        except StopIteration:
            break
        except (csv.Error, OSError) as error:
            iteration_complete = False
            _add_error(
                result,
                error,
                stage="csv_row_extraction",
                error_type="csv_row_parse_error",
                recoverable=True,
                recovery_action=(
                    "Preserve rows parsed before the error; the unread remainder of this CSV was not processed."
                ),
            )
            _add_warning(
                result,
                "CSV parsing stopped before end-of-file; previously parsed rows were preserved.",
                stage="csv_row_extraction",
                category="partial_csv_extraction",
            )
            break

        rows_seen += 1
        row_number = previous_line_number + 1
        previous_line_number = reader.line_num
        values = [value.strip() for value in row]

        if not any(values):
            continue

        rows_with_data += 1
        result["content_parts"].append(" | ".join(values))
        result["source_references"].append(
            {"row": row_number, "values": values}
        )

    if not result["content_parts"]:
        _add_warning(
            result,
            "The CSV file contains no extractable data.",
            stage="csv_extraction",
            category="empty_extracted_content",
        )

    result["metadata"] = _build_metadata(
        "csv",
        unit_type="row",
        total_units=rows_seen if iteration_complete else None,
        processed_units=rows_seen,
        failed_units=0 if iteration_complete else 1,
        iteration_complete=iteration_complete,
        rows_seen=rows_seen,
        rows_with_data=rows_with_data,
        delimiter=delimiter,
        encoding=encoding,
        encoding_fallback_used=encoding_fallback_used,
    )
    return result



def extract_pptx(path):
    result = _new_format_result()
    presentation = Presentation(str(path))

    slide_count = len(presentation.slides)
    slides_processed = 0
    slides_failed = 0
    partially_processed_slides = 0
    shapes_processed = 0
    shapes_failed = 0

    unsupported_shapes = 0
    unsupported_shape_types = {}

    unsupported_types = {
        "PICTURE",
        "CHART",
        "DIAGRAM",
        "EMBEDDED_OLE_OBJECT",
        "LINKED_OLE_OBJECT",
        "LINKED_PICTURE",
        "MEDIA",
        "WEB_VIDEO",
        "IGX_GRAPHIC",
        "GROUP",
        "CANVAS",
        "INK",
    }

    for slide_number, slide in enumerate(
        presentation.slides,
        start=1,
    ):
        slide_content = []
        slide_references = []
        slide_had_error = False

        try:
            shapes = list(slide.shapes)

        except Exception as error:
            slides_failed += 1

            _add_error(
                result,
                error,
                stage="pptx_slide_extraction",
                error_type="slide_shape_iteration_error",
                recoverable=True,
                recovery_action=(
                    "Skip the affected slide and continue "
                    "with remaining slides."
                ),
            )

            _add_warning(
                result,
                f"Slide {slide_number} could not be fully inspected.",
                stage="pptx_slide_extraction",
                category="partial_slide_extraction",
            )
            continue

        for shape_index, shape in enumerate(shapes, start=1):
            try:
                shape_type = getattr(
                    shape.shape_type,
                    "name",
                    str(shape.shape_type),
                )

                shape_name = getattr(
                    shape,
                    "name",
                    None,
                )

                shape_details = {
                    "slide": slide_number,
                    "shape_index": shape_index,
                    "shape_name": shape_name,
                    "shape_type": shape_type,
                }

                has_text = shape.has_text_frame
                has_table = shape.has_table

                if has_text:
                    text = shape.text.strip()

                    if text:
                        slide_content.append(text)

                        slide_references.append({
                            **shape_details,
                            "type": "text",
                            "text": text,
                        })

                if has_table:
                    table_rows = [
                        [
                            cell.text.strip()
                            for cell in row.cells
                        ]
                        for row in shape.table.rows
                    ]

                    table_content = "\n".join(
                        " | ".join(row)
                        for row in table_rows
                    )

                    if table_content.strip():
                        slide_content.append(table_content)

                        slide_references.append({
                            **shape_details,
                            "type": "table",
                            "rows": table_rows,
                        })

                elif (
                    shape_type in unsupported_types
                    and not has_text
                ):
                    unsupported_shapes += 1

                    unsupported_shape_types[shape_type] = (
                        unsupported_shape_types.get(
                            shape_type,
                            0,
                        ) + 1
                    )

                    slide_references.append({
                        **shape_details,
                        "type": "unsupported",
                    })

                shapes_processed += 1

            except Exception as error:
                slide_had_error = True
                shapes_failed += 1

                _add_error(
                    result,
                    error,
                    stage="pptx_shape_extraction",
                    error_type="slide_shape_extraction_error",
                    recoverable=True,
                    recovery_action=(
                        "Skip the affected shape and continue "
                        "with other shapes and slides."
                    ),
                )

                _add_warning(
                    result,
                    f"A shape on slide {slide_number} "
                    "could not be extracted.",
                    stage="pptx_shape_extraction",
                    category="partial_shape_extraction",
                )

        if slide_content:
            result["content_parts"].append(
                f"Slide {slide_number}:\n"
                + "\n".join(slide_content)
            )

        result["source_references"].extend(
            slide_references
        )

        if slide_had_error:
            if slide_content:
                partially_processed_slides += 1
            else:
                slides_failed += 1
        else:
            slides_processed += 1

    if unsupported_shapes:
        unsupported_summary = ", ".join(
            f"{shape_type}: {count}"
            for shape_type, count
            in sorted(unsupported_shape_types.items())
        )

        _add_warning(
            result,
            (
                f"{unsupported_shapes} unsupported PowerPoint "
                f"shape(s) were identified but not extracted: "
                f"{unsupported_summary}."
            ),
            stage="pptx_shape_extraction",
            category="unsupported_content",
            impact=(
                "Some visual, embedded or non-text content "
                "may be absent from extracted content."
            ),
        )

        result["limitations"].append(
            "Images, charts, diagrams and other unsupported "
            "PowerPoint objects are identified but their "
            "content is not interpreted."
        )

    if not result["content_parts"]:
        _add_warning(
            result,
            "The PowerPoint presentation contains no extractable text.",
            stage="pptx_extraction",
            category="empty_extracted_content",
        )

    result["metadata"] = _build_metadata(
        "pptx",
        unit_type="slide",
        total_units=slide_count,
        processed_units=slides_processed,
        failed_units=slides_failed,
        partially_processed_units=partially_processed_slides,
        slide_count=slide_count,
        slides_processed=slides_processed,
        slides_failed=slides_failed,
        partially_processed_slides=partially_processed_slides,
        shapes_processed=shapes_processed,
        shapes_failed=shapes_failed,
        unsupported_shapes=unsupported_shapes,
        unsupported_shape_types=unsupported_shape_types,
    )

    return result



def extract_text_file(path):
    result = _new_format_result()
    text, encoding, encoding_fallback_used = _decode_text_bytes(path)

    if encoding_fallback_used:
        _add_warning(
            result,
            f"Text decoded using {encoding} fallback; the original encoding could not be established.",
            stage="text_decoding",
            category="encoding_fallback",
            impact="Some characters may differ if the fallback encoding is not the original encoding.",
        )

    is_markdown = path.suffix.lower() == ".md"
    current_heading = None
    lines = []

    for line_number, line in enumerate(text.splitlines(), start=1):
        stripped = line.lstrip()
        if is_markdown and stripped.startswith("#"):
            heading = stripped.lstrip("#").strip()
            if heading:
                current_heading = heading

        reference = {"line": line_number, "text": line}
        if is_markdown:
            reference["heading"] = current_heading
        lines.append(reference)

    if not text.strip():
        _add_warning(
            result,
            "The document is empty.",
            stage="text_extraction",
            category="empty_extracted_content",
        )

    if text:
        result["content_parts"].append(text)

    result["source_references"] = lines
    result["metadata"] = _build_metadata(
        "txt" if path.suffix.lower() == ".txt" else "md",
        unit_type="line",
        total_units=len(lines),
        processed_units=len(lines),
        failed_units=0,
        line_count=len(lines),
        encoding=encoding,
        encoding_fallback_used=encoding_fallback_used,
    )
    return result



def extract_document(file_path):
    try:
        validation = validate_document(file_path)
    except Exception as error:
        return _fatal_result(
            file_path,
            None,
            f"Document validation failed: {error}",
            stage="document_validation",
            error_type="document_validation_exception",
        )

    if not validation["valid"]:
        message = validation["error"]
        lowered = message.lower()
        error_type = validation.get("error_type") or (
            "unsupported_file_format"
            if "unsupported" in lowered
            else "document_validation_error"
        )
        try:
            format_hint = detect_file_format(file_path) if file_path else None
        except (TypeError, ValueError):
            format_hint = None
        return _fatal_result(
            file_path,
            format_hint,
            message,
            stage="document_validation",
            error_type=error_type,
        )

    path = Path(file_path)
    file_format = validation["format"]

    dependency_error = _DEPENDENCY_ERRORS.get(file_format)
    if dependency_error is not None:
        error_type = (
            "missing_dependency"
            if isinstance(dependency_error, ModuleNotFoundError)
            else "dependency_import_error"
        )
        return _fatal_result(
            path,
            file_format,
            (
                f"Required dependency for {file_format.upper()} extraction "
                f"is unavailable: {dependency_error}"
            ),
            stage="dependency_loading",
            error_type=error_type,
        )

    try:
        if file_format == "pdf":
            format_result = extract_pdf(path)
        elif file_format == "docx":
            format_result = extract_docx(path)
        elif file_format in ("txt", "md"):
            format_result = extract_text_file(path)
        elif file_format == "xlsx":
            format_result = extract_xlsx(path)
        elif file_format == "csv":
            format_result = extract_csv(path)
        elif file_format == "pptx":
            format_result = extract_pptx(path)
        else:
            return _fatal_result(
                path,
                file_format,
                f"Extraction for {file_format.upper()} is not implemented yet.",
                stage="document_extraction",
                error_type="unsupported_extraction_method",
            )

        # Ensure all format handlers expose the same minimum metadata contract.
        if not format_result.get("metadata"):
            format_result["metadata"] = _build_metadata(file_format)
        return _finalize_result(path, file_format, format_result)
    except Exception as error:
        return _fatal_result(
            path,
            file_format,
            f"Extraction failed: {error}",
            stage="document_extraction",
            error_type="extraction_exception",
        )


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Extract content from supported documents."
    )
    parser.add_argument(
        "file_path",
        help="Path to the document that needs extraction.",
    )
    args = parser.parse_args(argv)
    result = extract_document(args.file_path)
    print(json.dumps(result, ensure_ascii=False, indent=2))

    # A partial result is usable and is explicitly identified in JSON. Reserve
    # non-zero exit codes for cases where extraction produced no usable result.
    if result["status"] in {"success", "partial"}:
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
