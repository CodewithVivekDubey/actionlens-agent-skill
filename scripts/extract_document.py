import argparse
import csv
import json
import sys
import zipfile
from pathlib import Path

from docx import Document
from pypdf import PdfReader
from docx.text.paragraph import Paragraph
from docx.table import Table
from openpyxl import load_workbook
from pptx import Presentation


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
        return {
            "valid": False,
            "error": "File path is empty."
        }

    try:
        path = Path(file_path)
    except (TypeError, ValueError):
        return {
            "valid": False,
            "error": "Invalid file path."
        }

    file_format = detect_file_format(path)

    if file_format is None:
        return {
            "valid": False,
            "error": "Unsupported file format."
        }

    if not path.exists():
        return {
            "valid": False,
            "error": "File does not exist."
        }

    if not path.is_file():
        return {
            "valid": False,
            "error": "The provided path is not a file."
        }

    max_size = MAX_FILE_SIZE_MB * 1024 * 1024

    if path.stat().st_size > max_size:
        return {
            "valid": False,
            "error": f"File exceeds the {MAX_FILE_SIZE_MB} MB size limit."
        }

    try:
        if file_format == "pdf":
            with path.open("rb") as file:
                if file.read(1024).find(b"%PDF-") == -1:
                    raise ValueError("Invalid PDF file signature.")

        elif file_format in ("docx", "xlsx", "pptx"):
            if not zipfile.is_zipfile(path):
                raise ValueError("Invalid Office document structure.")

            with zipfile.ZipFile(path, "r") as archive:
                entries = archive.infolist()

                if len(entries) > MAX_ZIP_ENTRIES:
                    raise ValueError("Office document contains too many ZIP entries.")

                total_uncompressed_size = sum(
                    entry.file_size for entry in entries
                )

                max_uncompressed_size = (
                    MAX_UNCOMPRESSED_SIZE_MB * 1024 * 1024
                )

                if total_uncompressed_size > max_uncompressed_size:
                    raise ValueError("Office document exceeds the uncompressed size limit.")

                if any(entry.flag_bits & 0x1 for entry in entries):
                    raise ValueError("Encrypted Office documents are not supported.")

                if archive.testzip() is not None:
                    raise ValueError("Office document contains corrupted data.")

                required_files = {
                    "docx": "word/document.xml",
                    "xlsx": "xl/workbook.xml",
                    "pptx": "ppt/presentation.xml"
                }

                if required_files[file_format] not in archive.namelist():
                    raise ValueError("Invalid Office document structure.")

    except (OSError, ValueError, zipfile.BadZipFile) as error:
        return {
            "valid": False,
            "error": f"Invalid {file_format.upper()} file: {error}"
        }

    return {
        "valid": True,
        "filename": path.name,
        "format": file_format,
        "error": None
    }


def extract_pdf(path):
    reader = PdfReader(str(path))

    pages = []
    warnings = []

    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        cleaned_text = text.strip()

        pages.append({
            "page": page_number,
            "text": cleaned_text
        })

        if not cleaned_text:
            warnings.append(
                f"Page {page_number}: No extractable text found. "
                "The page may be blank or image-based. OCR is not implemented."
            )

    content = "\n\n".join(
        page["text"] for page in pages if page["text"]
    )

    return content, pages, warnings

def extract_table_content(table):
    content_parts = []
    rows = []

    for row_number, row in enumerate(table.rows, start=1):
        cells = []

        seen_cells = set()

        for cell in row.cells:

            # Skip cells that have already been processed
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
                    cell_parts.append(nested_content["content"])

            cell_text = "\n".join(cell_parts)
            cells.append(cell_text)

        rows.append({
            "row": row_number,
            "cells": cells
        })

        content_parts.append(" | ".join(cells))

    return {
        "rows": rows,
        "content": "\n".join(content_parts)
    }


def extract_docx(path):
    document = Document(str(path))

    sections = []
    content_parts = []
    paragraph_number = 0
    table_number = 0

    for block in document.iter_inner_content():

        if isinstance(block, Paragraph):
            paragraph_number += 1

            text = block.text.strip()

            if text:
                sections.append({
                    "type": "paragraph",
                    "reference": f"paragraph {paragraph_number}",
                    "text": text
                })

                content_parts.append(text)

        elif isinstance(block, Table):
            table_number += 1

            table_result = extract_table_content(block)

            sections.append({
                "type": "table",
                "reference": f"table {table_number}",
                "rows": table_result["rows"]
            })

            if table_result["content"]:
                content_parts.append(table_result["content"])

    content = "\n\n".join(content_parts)

    warnings = []

    if not content.strip():
        warnings.append("The DOCX document contains no extractable text.")

    return content, sections, warnings

def extract_xlsx(path):
    workbook = load_workbook(
        filename=path,
        read_only=True,
        data_only=False
    )

    content_parts = []
    references = []

    try:
        for worksheet in workbook.worksheets:
            sheet_content = []

            for row_number, row in enumerate(
                worksheet.iter_rows(values_only=True),
                start=1
            ):
                values = [
                    str(value).strip() if value is not None else ""
                    for value in row
                ]

                if not any(values):
                    continue

                row_content = " | ".join(values)
                sheet_content.append(row_content)

                references.append({
                    "sheet": worksheet.title,
                    "row": row_number,
                    "values": values
                })

            if sheet_content:
                content_parts.append(
                    f"Sheet: {worksheet.title}\n"
                    + "\n".join(sheet_content)
                )

    finally:
        workbook.close()

    content = "\n\n".join(content_parts)

    warnings = []

    if not content.strip():
        warnings.append(
            "The Excel workbook contains no extractable data."
        )

    return content, references, warnings

def extract_csv(path):
    content_parts = []
    references = []

    with path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.reader(file, strict=True)
        previous_line_number = 0

        for row in reader:
            row_number = previous_line_number + 1
            previous_line_number = reader.line_num
            values = [
                value.strip()
                for value in row
            ]

            # Skip empty rows
            if not any(values):
                continue

            row_content = " | ".join(values)
            content_parts.append(row_content)

            references.append({
                "row": row_number,
                "values": values
            })

    content = "\n".join(content_parts)

    warnings = []

    if not content.strip():
        warnings.append(
            "The CSV file contains no extractable data."
        )

    return content, references, warnings


def extract_pptx(path):
    presentation = Presentation(str(path))

    content_parts = []
    references = []

    for slide_number, slide in enumerate(
        presentation.slides,
        start=1
    ):
        slide_content = []

        for shape in slide.shapes:

            # Extract text from text-containing shapes
            if shape.has_text_frame:
                text = shape.text.strip()

                if text:
                    slide_content.append(text)

                    references.append({
                        "slide": slide_number,
                        "type": "text",
                        "text": text
                    })

            # Extract tables
            if shape.has_table:
                table_rows = []

                for row in shape.table.rows:
                    values = [
                        cell.text.strip()
                        for cell in row.cells
                    ]

                    table_rows.append(values)

                table_content = "\n".join(
                    " | ".join(row)
                    for row in table_rows
                )

                if table_content.strip():
                    slide_content.append(table_content)

                    references.append({
                        "slide": slide_number,
                        "type": "table",
                        "rows": table_rows
                    })

        if slide_content:
            content_parts.append(
                f"Slide {slide_number}:\n"
                + "\n".join(slide_content)
            )

    content = "\n\n".join(content_parts)

    warnings = []

    if not content.strip():
        warnings.append(
            "The PowerPoint presentation contains no extractable text."
        )

    return content, references, warnings

def extract_text_file(path):
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        text = path.read_text(encoding="utf-8", errors="replace")

    lines = []

    for line_number, line in enumerate(text.splitlines(), start=1):
        lines.append({
            "line": line_number,
            "text": line
        })

    warnings = []

    if not text.strip():
        warnings.append("The document is empty.")

    return text, lines, warnings


def extract_document(file_path):
    validation = validate_document(file_path)

    if not validation["valid"]:
        return {
            "filename": str(file_path) if file_path else None,
            "format": None,
            "status": "error",
            "content": "",
            "source_references": [],
            "warnings": [],
            "error": validation["error"]
        }

    path = Path(file_path)
    file_format = validation["format"]

    try:
        if file_format == "pdf":
            content, references, warnings = extract_pdf(path)

        elif file_format == "docx":
            content, references, warnings = extract_docx(path)

        elif file_format in ("txt", "md"):
            content, references, warnings = extract_text_file(path)

        elif file_format == "xlsx":
            content, references, warnings = extract_xlsx(path)

        elif file_format == "csv":
            content, references, warnings = extract_csv(path)

        elif file_format == "pptx":
            content, references, warnings = extract_pptx(path)

        else:
            return {
                "filename": path.name,
                "format": file_format,
                "status": "unsupported",
                "content": "",
                "source_references": [],
                "warnings": [
                    f"Extraction for {file_format.upper()} is not implemented yet."
                ],
                "error": None
            }

        return {
            "filename": path.name,
            "format": file_format,
            "status": "success",
            "content": content,
            "source_references": references,
            "warnings": warnings,
            "error": None
        }

    except Exception as error:
        return {
            "filename": path.name,
            "format": file_format,
            "status": "error",
            "content": "",
            "source_references": [],
            "warnings": [],
            "error": f"Extraction failed: {str(error)}"
        }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Extract content from supported documents."
    )

    parser.add_argument(
        "file_path",
        help="Path to the document that needs extraction."
    )

    args = parser.parse_args(argv)

    result = extract_document(args.file_path)

    print(json.dumps(result, ensure_ascii=False, indent=2))

    if result["status"] == "success":
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
