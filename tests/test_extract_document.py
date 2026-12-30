import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

from docx import Document
from openpyxl import Workbook
from pptx import Presentation
from pptx.util import Inches
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from scripts.extract_document import (
    validate_document,
    extract_document,
    _finalize_result,
)

class TestDocumentExtraction(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.test_dir = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_valid_txt(self):
        file_path = self.test_dir / "sample.txt"
        file_path.write_text(
            "ActionLens TXT Test\nScholarship Amount: INR 25000",
            encoding="utf-8"
        )

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["format"], "txt")
        self.assertIn("Scholarship Amount", result["content"])

    def test_valid_md(self):
        file_path = self.test_dir / "sample.md"
        file_path.write_text(
            "# ActionLens\nMarkdown extraction test.",
            encoding="utf-8"
        )

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["format"], "md")
        self.assertEqual(len(result["source_references"]), 2)

    def test_valid_pdf(self):
        file_path = self.test_dir / "sample.pdf"

        pdf = canvas.Canvas(str(file_path), pagesize=A4)
        pdf.drawString(72, 780, "ActionLens PDF Test")
        pdf.drawString(72, 740, "Amount: INR 25000")
        pdf.save()

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["format"], "pdf")
        self.assertEqual(len(result["source_references"]), 1)
        self.assertIn("INR 25000", result["content"])
        self.assertEqual(result["extraction_status"], "successful")
        self.assertEqual(result["metadata"]["format"], "pdf")
        self.assertFalse(result["metadata"]["truncated"])
        self.assertEqual(result["metadata"]["completeness"]["status"], "complete")

    def test_pdf_edge_fixture_reports_pages_without_extractable_text(self):
        fixture_path = (
            Path(__file__).resolve().parent
            / "fixtures"
            / "actionlens_pdf_edge_test.pdf"
        )

        self.assertTrue(fixture_path.is_file())

        result = extract_document(fixture_path)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["metadata"]["page_count"], 3)
        self.assertEqual(result["metadata"]["pages_with_text"], 1)
        self.assertEqual(result["metadata"]["pages_without_text"], 2)
        self.assertTrue(any("Page 2" in warning for warning in result["warnings"]))
        self.assertTrue(any("Page 3" in warning for warning in result["warnings"]))
        self.assertTrue(any("OCR is unsupported" in item for item in result["errors"]["limitations"]))

    def test_partial_pdf_preserves_successful_pages(self):
        file_path = self.test_dir / "partial.pdf"
        pdf = canvas.Canvas(str(file_path), pagesize=A4)
        pdf.drawString(72, 780, "Placeholder PDF used for validation")
        pdf.save()

        first_page = Mock()
        first_page.extract_text.return_value = "First page content"
        broken_page = Mock()
        broken_page.extract_text.side_effect = RuntimeError("page stream unreadable")
        last_page = Mock()
        last_page.extract_text.return_value = "Last page content"

        with patch(
            "scripts.extract_document.PdfReader",
            return_value=Mock(pages=[first_page, broken_page, last_page]),
        ):
            result = extract_document(file_path)

        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["extraction_status"], "partially_successful")
        self.assertIn("First page content", result["content"])
        self.assertIn("Last page content", result["content"])
        self.assertEqual(result["metadata"]["page_count"], 3)
        self.assertEqual(result["metadata"]["pages_failed"], 1)
        self.assertEqual(len(result["errors"]["items"]), 1)
        self.assertEqual(result["errors"]["items"][0]["status"], "active")
        self.assertEqual(len(result["errors"]["warnings"]), len(result["warnings"]))

    def test_valid_docx(self):
        file_path = self.test_dir / "sample.docx"

        document = Document()
        document.add_paragraph("ActionLens DOCX Test")

        table = document.add_table(rows=1, cols=2)
        table.rows[0].cells[0].text = "Amount"
        table.rows[0].cells[1].text = "INR 25000"

        document.save(file_path)

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["format"], "docx")
        self.assertIn("INR 25000", result["content"])

    def test_valid_xlsx(self):
        file_path = self.test_dir / "sample.xlsx"

        workbook = Workbook()
        worksheet = workbook.active

        worksheet["A1"] = "Scholarship Name"
        worksheet["B1"] = "Amount"
        worksheet["A2"] = "ActionLens Scholarship"
        worksheet["B2"] = 25000

        workbook.save(file_path)

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["format"], "xlsx")
        self.assertIn("Scholarship Name", result["content"])
        self.assertIn("ActionLens Scholarship", result["content"])
        self.assertIn("25000", result["content"])
        self.assertIsNone(result["error"])

    def test_xlsx_multiple_sheets_and_empty_rows(self):
        file_path = self.test_dir / "multiple_sheets.xlsx"

        workbook = Workbook()

        worksheet1 = workbook.active
        worksheet1.title = "Scholarships"

        worksheet1["A1"] = "Scholarship Name"
        worksheet1["B1"] = "Amount"
        worksheet1["A2"] = "Merit Scholarship"
        worksheet1["B2"] = 25000

        worksheet1["A4"] = "Need Based Scholarship"
        worksheet1["B4"] = 30000

        worksheet2 = workbook.create_sheet("Students")

        worksheet2["A1"] = "Student Name"
        worksheet2["B1"] = "College"
        worksheet2["A2"] = "Vivek"
        worksheet2["B2"] = "JEC"

        workbook.save(file_path)

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")

        self.assertIn("Scholarships", result["content"])
        self.assertIn("Students", result["content"])
        self.assertIn("Merit Scholarship", result["content"])
        self.assertIn("Need Based Scholarship", result["content"])
        self.assertIn("Vivek", result["content"])

        self.assertEqual(len(result["source_references"]), 5)

        references = result["source_references"]

        self.assertEqual(references[2]["row"], 4)
        self.assertEqual(references[2]["sheet"], "Scholarships")

    def test_partial_xlsx_preserves_other_sheets_and_rows(self):
        file_path = self.test_dir / "partial_sheets.xlsx"
        workbook_for_validation = Workbook()
        workbook_for_validation.active["A1"] = "validation"
        workbook_for_validation.save(file_path)

        good_sheet = Mock()
        good_sheet.title = "Good"
        good_sheet.iter_rows.return_value = iter([("Name",), ("Vivek",)])

        broken_sheet = Mock()
        broken_sheet.title = "Partially Read"

        def broken_rows():
            yield ("Scholarship",)
            yield ("Merit Scholarship",)
            raise RuntimeError("worksheet stream interrupted")

        broken_sheet.iter_rows.return_value = broken_rows()
        mocked_workbook = Mock()
        mocked_workbook.sheetnames = ["Good", "Partially Read"]
        mocked_workbook.worksheets = [good_sheet, broken_sheet]

        with patch(
            "scripts.extract_document.load_workbook",
            return_value=mocked_workbook,
        ):
            result = extract_document(file_path)

        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["extraction_status"], "partially_successful")
        self.assertIn("Vivek", result["content"])
        self.assertIn("Merit Scholarship", result["content"])
        self.assertEqual(result["metadata"]["sheet_names"], ["Good", "Partially Read"])
        self.assertEqual(result["metadata"]["partially_processed_sheets"], 1)
        self.assertEqual(result["metadata"]["completeness"]["status"], "partial")
        mocked_workbook.close.assert_called_once()

    def test_empty_xlsx(self):
        file_path = self.test_dir / "empty.xlsx"

        workbook = Workbook()
        workbook.save(file_path)

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["content"], "")
        self.assertEqual(result["source_references"], [])
        self.assertTrue(result["warnings"])
        self.assertIn("no extractable data", result["warnings"][0])

    def test_xlsx_formulas_and_data_types(self):
        file_path = self.test_dir / "formulas.xlsx"

        workbook = Workbook()
        worksheet = workbook.active

        worksheet["A1"] = 100
        worksheet["A2"] = 200
        worksheet["A3"] = "=SUM(A1:A2)"
        worksheet["B1"] = True

        workbook.save(file_path)

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertIn("100", result["content"])
        self.assertIn("200", result["content"])
        self.assertIn("=SUM(A1:A2)", result["content"])
        self.assertIn("True", result["content"])

    def test_valid_pptx(self):
        file_path = self.test_dir / "sample.pptx"

        presentation = Presentation()

        # Slide 1
        slide1 = presentation.slides.add_slide(
            presentation.slide_layouts[1]
        )

        slide1.shapes.title.text = "Introduction"

        slide1.placeholders[1].text = (
            "Welcome to ActionLens."
        )

        # Slide 2
        slide2 = presentation.slides.add_slide(
            presentation.slide_layouts[1]
        )

        slide2.shapes.title.text = "Important Dates"

        slide2.placeholders[1].text = (
            "Application deadline: March 2027"
        )

        presentation.save(file_path)

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["format"], "pptx")

        self.assertIn("Introduction", result["content"])
        self.assertIn("Welcome to ActionLens", result["content"])
        self.assertIn("Important Dates", result["content"])
        self.assertIn("March 2027", result["content"])

        references = result["source_references"]

        self.assertTrue(
            all("slide" in reference for reference in references)
        )

        self.assertEqual(result["error"], None)

    def test_pptx_table_extraction(self):
        file_path = self.test_dir / "table.pptx"

        presentation = Presentation()

        slide = presentation.slides.add_slide(
            presentation.slide_layouts[6]
        )

        table = slide.shapes.add_table(
            rows=3,
            cols=2,
            left=0,
            top=0,
            width=Inches(6),
            height=Inches(2)
        ).table

        table.cell(0, 0).text = "Scholarship"
        table.cell(0, 1).text = "Amount"

        table.cell(1, 0).text = "Merit Scholarship"
        table.cell(1, 1).text = "25000"

        table.cell(2, 0).text = "Research Scholarship"
        table.cell(2, 1).text = "50000"

        presentation.save(file_path)

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")

        self.assertIn("Scholarship", result["content"])
        self.assertIn("25000", result["content"])
        self.assertIn("Research Scholarship", result["content"])

        references = result["source_references"]

        table_references = [
            reference
            for reference in references
            if reference["type"] == "table"
        ]

        self.assertEqual(len(table_references), 1)
        self.assertEqual(table_references[0]["slide"], 1)
        self.assertEqual(len(table_references[0]["rows"]), 3)

    def test_pptx_shape_metadata_and_unsupported_content(self):
        file_path = self.test_dir / "shape_metadata.pptx"

        presentation = Presentation()
        presentation.slides.add_slide(
            presentation.slide_layouts[6]
        )
        presentation.save(file_path)

        chart_shape_type = type(
            "ShapeType",
            (),
            {"name": "CHART"},
        )()

        chart_shape = Mock(
            shape_type=chart_shape_type,
            has_text_frame=False,
            has_table=False,
        )
        chart_shape.name = "Revenue Chart"

        text_shape_type = type(
            "ShapeType",
            (),
            {"name": "TEXT_BOX"},
        )()

        text_shape = Mock(
            shape_type=text_shape_type,
            has_text_frame=True,
            has_table=False,
            text="Quarterly Revenue",
        )
        text_shape.name = "Revenue Title"

        fake_slide = Mock()
        fake_slide.shapes = [text_shape, chart_shape]

        fake_presentation = Mock()
        fake_presentation.slides = [fake_slide]

        with patch(
            "scripts.extract_document.Presentation",
            return_value=fake_presentation,
        ):
            result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertIn("Quarterly Revenue", result["content"])

        text_reference = next(
            reference
            for reference in result["source_references"]
            if reference["type"] == "text"
        )

        self.assertEqual(text_reference["slide"], 1)
        self.assertEqual(text_reference["shape_index"], 1)
        self.assertEqual(text_reference["shape_name"], "Revenue Title")
        self.assertEqual(text_reference["shape_type"], "TEXT_BOX")

        self.assertEqual(
            result["metadata"]["unsupported_shapes"],
            1,
        )
        self.assertEqual(
            result["metadata"]["unsupported_shape_types"],
            {"CHART": 1},
        )

        self.assertTrue(
            any(
                "unsupported" in warning.lower()
                for warning in result["warnings"]
            )
        )

        unsupported_reference = next(
            reference
            for reference in result["source_references"]
            if reference["type"] == "unsupported"
        )

        self.assertEqual(
            unsupported_reference["shape_name"],
            "Revenue Chart",
        )

    def test_empty_pptx(self):
        file_path = self.test_dir / "empty.pptx"

        presentation = Presentation()
        presentation.save(file_path)

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["format"], "pptx")
        self.assertEqual(result["content"], "")
        self.assertEqual(result["source_references"], [])

        self.assertTrue(result["warnings"])
        self.assertIn(
            "no extractable text",
            result["warnings"][0]
        )

    def test_malformed_pptx(self):
        file_path = self.test_dir / "malformed.pptx"

        file_path.write_text(
            "This is not a valid PowerPoint file.",
            encoding="utf-8"
        )

        result = extract_document(file_path)

        self.assertEqual(result["status"], "error")
        self.assertIn("Invalid PPTX file", result["error"])

    def test_xlsx_date_values(self):
        file_path = self.test_dir / "dates.xlsx"

        workbook = Workbook()
        worksheet = workbook.active

        worksheet["A1"] = "Application Deadline"
        worksheet["B1"] = datetime(2026, 12, 25)

        workbook.save(file_path)

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertIn("Application Deadline", result["content"])
        self.assertIn("2026-12-25", result["content"])

    def test_missing_format_dependency_returns_structured_error(self):
        file_path = self.test_dir / "dependency_test.docx"
        Document().save(file_path)

        scenarios = [
            (
                ModuleNotFoundError("No module named 'docx'"),
                "missing_dependency",
            ),
            (
                ImportError("Simulated dependency import failure"),
                "dependency_import_error",
            ),
        ]

        for import_error, expected_type in scenarios:
            with self.subTest(error_type=expected_type):
                with patch.dict(
                    "scripts.extract_document._DEPENDENCY_ERRORS",
                    {"docx": import_error},
                ):
                    result = extract_document(file_path)

                self.assertEqual(result["status"], "error")
                self.assertEqual(
                    result["errors"]["items"][0]["error_type"],
                    expected_type,
                )
                self.assertEqual(
                    result["errors"]["items"][0]["stage"],
                    "dependency_loading",
                )

    def test_missing_file(self):
        result = extract_document(
            self.test_dir / "missing.pdf"
        )

        self.assertEqual(result["status"], "error")
        self.assertIn("does not exist", result["error"])

    def test_validation_classifies_file_not_found(self):
        file_path = self.test_dir / "missing_classification.pdf"

        with patch(
            "scripts.extract_document.Path.stat",
            side_effect=FileNotFoundError("simulated missing file"),
        ):
            result = validate_document(file_path)

        self.assertFalse(result["valid"])
        self.assertEqual(result["error_type"], "file_not_found")

    def test_validation_classifies_permission_denied(self):
        file_path = self.test_dir / "permission.pdf"
        file_path.write_bytes(b"%PDF-1.4\\n")

        with patch(
            "scripts.extract_document.Path.stat",
            side_effect=PermissionError("simulated permission denial"),
        ):
            result = validate_document(file_path)

        self.assertFalse(result["valid"])
        self.assertEqual(result["error_type"], "permission_denied")
        self.assertIn("Permission denied", result["error"])

    def test_extraction_preserves_filesystem_error_classification(self):
        file_path = self.test_dir / "permission_propagation.pdf"
        file_path.write_bytes(b"%PDF-1.4\\n")

        with patch(
            "scripts.extract_document.Path.stat",
            side_effect=PermissionError("simulated permission denial"),
        ):
            result = extract_document(file_path)

        self.assertEqual(result["status"], "error")
        self.assertEqual(
            result["errors"]["items"][0]["error_type"],
            "permission_denied",
        )
        self.assertEqual(
            result["errors"]["items"][0]["stage"],
            "document_validation",
        )

    def test_validation_classifies_filesystem_error(self):
        file_path = self.test_dir / "filesystem_error.pdf"
        file_path.write_bytes(b"%PDF-1.4\\n")

        with patch(
            "scripts.extract_document.Path.stat",
            side_effect=OSError("simulated filesystem failure"),
        ):
            result = validate_document(file_path)

        self.assertFalse(result["valid"])
        self.assertEqual(result["error_type"], "filesystem_access_error")
        self.assertIn("Unable to access", result["error"])

    def test_unsupported_format(self):
        result = extract_document(
            self.test_dir / "sample.zip"
        )

        self.assertEqual(result["status"], "error")
        self.assertIn("Unsupported", result["error"])

    def test_json_input_format_is_not_supported(self):
        file_path = self.test_dir / "sample.json"
        file_path.write_text(
            '{"document": "ActionLens test"}',
            encoding="utf-8",
        )

        result = extract_document(file_path)

        self.assertEqual(result["status"], "error")
        self.assertIn("Unsupported", result["error"])

    def test_invalid_file_path_type(self):
        result = extract_document(123)

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["error"], "Invalid file path.")

    def test_empty_file(self):
        file_path = self.test_dir / "empty.txt"
        file_path.write_text("", encoding="utf-8")

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["content"], "")
        self.assertTrue(result["warnings"])

    def test_corrupted_pdf(self):
        file_path = self.test_dir / "corrupted.pdf"
        file_path.write_text(
            "This is not a valid PDF file.",
            encoding="utf-8"
        )

        result = extract_document(file_path)

        self.assertEqual(result["status"], "error")
        self.assertIn("Invalid PDF", result["error"])

    def test_malformed_pdf(self):
        file_path = self.test_dir / "malformed.pdf"

        file_path.write_bytes(
            b"%PDF-1.7\nThis is not a valid PDF structure."
        )

        result = extract_document(file_path)

        self.assertEqual(result["status"], "error")

    def test_file_extension_content_mismatch(self):
        file_path = self.test_dir / "fake.pdf"
        file_path.write_text(
            "This is actually a text file.",
            encoding="utf-8"
        )

        result = extract_document(file_path)

        self.assertEqual(result["status"], "error")
        self.assertIn("Invalid PDF", result["error"])

    def test_corrupted_docx(self):
        file_path = self.test_dir / "corrupted.docx"
        file_path.write_text(
            "This is not a valid DOCX file.",
            encoding="utf-8"
        )

        result = extract_document(file_path)

        self.assertEqual(result["status"], "error")

    def test_empty_pdf(self):
        file_path = self.test_dir / "empty.pdf"
        file_path.touch()

        result = extract_document(file_path)

        self.assertEqual(result["status"], "error")

    def test_directory_instead_of_file(self):
        directory = self.test_dir / "sample.txt"
        directory.mkdir()

        result = extract_document(directory)

        self.assertEqual(result["status"], "error")

    def test_file_size_limit(self):
        file_path = self.test_dir / "large.txt"
        file_path.write_text(
            "ActionLens size test",
            encoding="utf-8"
        )

        with patch(
            "scripts.extract_document.MAX_FILE_SIZE_MB",
            0
        ):
            result = extract_document(file_path)

        self.assertEqual(result["status"], "error")
        self.assertIn("size limit", result["error"])

    def test_too_many_zip_entries(self):
        file_path = self.test_dir / "many_entries.docx"

        with zipfile.ZipFile(file_path, "w") as archive:
            for number in range(2001):
                archive.writestr(
                    f"file_{number}.txt",
                    "test"
                )

            archive.writestr(
                "word/document.xml",
                "<document/>"
            )

        result = extract_document(file_path)

        self.assertEqual(result["status"], "error")
        self.assertIn("too many ZIP entries", result["error"])

    def test_uncompressed_size_limit(self):
        file_path = self.test_dir / "large_content.docx"

        with zipfile.ZipFile(file_path, "w") as archive:
            archive.writestr(
                "word/document.xml",
                "<document/>"
            )

        with patch(
            "scripts.extract_document.MAX_UNCOMPRESSED_SIZE_MB",
            0
        ):
            result = extract_document(file_path)

        self.assertEqual(result["status"], "error")
        self.assertIn("uncompressed size limit", result["error"])

    def test_encrypted_office_document(self):
        file_path = self.test_dir / "encrypted.docx"

        with zipfile.ZipFile(file_path, "w") as archive:
            info = zipfile.ZipInfo("word/document.xml")
            info.flag_bits |= 0x1
            archive.writestr(info, "<document/>")

        with patch(
            "scripts.extract_document.zipfile.ZipFile"
        ) as mocked_zip:
            mocked_archive = mocked_zip.return_value.__enter__.return_value
            mocked_archive.infolist.return_value = [
                type(
                    "Entry",
                    (),
                    {
                        "file_size": 100,
                        "flag_bits": 0x1
                    }
                )()
            ]

            result = extract_document(file_path)

        self.assertEqual(result["status"], "error")
        self.assertIn("Encrypted Office", result["error"])

    def test_corrupted_zip_entry(self):
        file_path = self.test_dir / "corrupted.docx"

        with zipfile.ZipFile(file_path, "w", zipfile.ZIP_STORED) as archive:
            archive.writestr(
                "word/document.xml",
                b"<document>Valid content</document>"
            )

        with zipfile.ZipFile(file_path, "r") as archive:
            info = archive.getinfo("word/document.xml")
            data_offset = (
                info.header_offset
                + 30
                + len(info.filename.encode())
                + len(info.extra)
            )

        corrupted_data = bytearray(file_path.read_bytes())
        corrupted_data[data_offset] ^= 0xFF
        file_path.write_bytes(corrupted_data)

        result = extract_document(file_path)

        self.assertEqual(result["status"], "error")
        self.assertIn("corrupted data", result["error"])

    def test_docx_header_and_footer_extraction(self):
        file_path = self.test_dir / "header_footer.docx"

        document = Document()
        section = document.sections[0]

        section.header.paragraphs[0].text = "ActionLens Header"
        section.footer.paragraphs[0].text = "ActionLens Footer"

        document.add_paragraph("Main document content")
        document.save(file_path)

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertIn("ActionLens Header", result["content"])
        self.assertIn("ActionLens Footer", result["content"])
        self.assertIn("Main document content", result["content"])

        header_references = [
            reference
            for reference in result["source_references"]
            if reference.get("part") == "header"
        ]

        footer_references = [
            reference
            for reference in result["source_references"]
            if reference.get("part") == "footer"
        ]

        self.assertTrue(header_references)
        self.assertTrue(footer_references)

        self.assertEqual(header_references[0]["section"], 1)
        self.assertEqual(footer_references[0]["section"], 1)

    def test_docx_preserves_document_order(self):
        file_path = self.test_dir / "ordered_document.docx"

        document = Document()

        document.add_paragraph("Introduction")

        table = document.add_table(rows=1, cols=1)
        table.cell(0, 0).text = "Scholarship Details"

        document.add_paragraph("Important Instructions")

        document.save(file_path)

        result = extract_document(file_path)

        sections = result["source_references"]

        self.assertEqual(
            [section["type"] for section in sections],
            ["paragraph", "table", "paragraph"]
        )

        self.assertEqual(sections[0]["text"], "Introduction")
        self.assertEqual(sections[2]["text"], "Important Instructions")

    def test_docx_table_extraction(self):
        file_path = self.test_dir / "table_document.docx"

        document = Document()

        document.add_paragraph("Scholarship Information")

        table = document.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "Scholarship"
        table.cell(0, 1).text = "Amount"
        table.cell(1, 0).text = "Merit Scholarship"
        table.cell(1, 1).text = "25000"

        document.save(file_path)

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertIn("Scholarship", result["content"])
        self.assertIn("Merit Scholarship", result["content"])
        self.assertIn("25000", result["content"])

    def test_docx_nested_table_extraction(self):
        file_path = self.test_dir / "nested_table.docx"

        document = Document()

        outer_table = document.add_table(rows=1, cols=1)

        outer_table.cell(0, 0).text = "Outer Table"

        nested_table = outer_table.cell(0, 0).add_table(
            rows=2,
            cols=2
        )

        nested_table.cell(0, 0).text = "Scholarship"
        nested_table.cell(0, 1).text = "Amount"
        nested_table.cell(1, 0).text = "Merit Scholarship"
        nested_table.cell(1, 1).text = "25000"

        document.save(file_path)

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertIn("Scholarship", result["content"])
        self.assertIn("Merit Scholarship", result["content"])
        self.assertIn("25000", result["content"])

    def test_docx_merged_cells(self):
        file_path = self.test_dir / "merged_cells.docx"

        document = Document()
        table = document.add_table(rows=1, cols=3)

        merged_cell = table.cell(0, 0).merge(table.cell(0, 1))
        merged_cell.text = "Student Details"

        table.cell(0, 2).text = "90"

        document.save(file_path)

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["content"].count("Student Details"), 1)
        self.assertIn("90", result["content"])

    def test_valid_csv(self):
        file_path = self.test_dir / "sample.csv"

        file_path.write_text(
            "Name,Age\nVivek,21\nRahul,22",
            encoding="utf-8"
        )

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["format"], "csv")
        self.assertIn("Name", result["content"])
        self.assertIn("Vivek", result["content"])
        self.assertIn("21", result["content"])
        self.assertIsNone(result["error"])

    def test_csv_quoted_values_and_empty_rows(self):
        file_path = self.test_dir / "quoted.csv"

        file_path.write_text(
            'Name,Location\n'
            'Vivek,"Delhi, India"\n'
            '\n'
            'Rahul,"Mumbai, India"\n',
            encoding="utf-8"
        )

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")

        self.assertIn("Delhi, India", result["content"])
        self.assertIn("Mumbai, India", result["content"])

        references = result["source_references"]

        self.assertEqual(len(references), 3)
        self.assertEqual(references[2]["row"], 4)

    def test_empty_csv(self):
        file_path = self.test_dir / "empty.csv"
        file_path.write_text("", encoding="utf-8")

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["content"], "")
        self.assertEqual(result["source_references"], [])
        self.assertTrue(result["warnings"])

    def test_csv_utf8_bom(self):
        file_path = self.test_dir / "bom.csv"

        file_path.write_text(
            "Name,Age\nVivek,21",
            encoding="utf-8-sig"
        )

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertIn("Name", result["content"])
        self.assertIn("Vivek", result["content"])
        self.assertNotIn("\ufeff", result["content"])

    def test_csv_multiline_quoted_values(self):
        file_path = self.test_dir / "multiline.csv"

        file_path.write_text(
            'Name,Description\n'
            'Vivek,"Learning Python\n'
            'and C++ programming"\n',
            encoding="utf-8"
        )

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertIn("Learning Python", result["content"])
        self.assertIn("and C++ programming", result["content"])
        self.assertEqual(
            result["source_references"][1]["row"],
            2
        )

    def test_malformed_csv(self):
        file_path = self.test_dir / "malformed.csv"

        file_path.write_text(
            'Name,Description\n'
            'Vivek,"Unclosed quotation',
            encoding="utf-8"
        )

        result = extract_document(file_path)

        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["extraction_status"], "partially_successful")
        self.assertIn("Name", result["content"])
        self.assertEqual(len(result["errors"]["items"]), 1)
        self.assertEqual(result["metadata"]["completeness"]["status"], "partial")




    def test_invalid_utf8_latin1_fallback_is_recorded(self):
        file_path = self.test_dir / "latin1_fallback.txt"
        file_path.write_bytes(b"Caf\xe9\x81 document")

        result = extract_document(file_path)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["metadata"]["encoding"], "latin-1")
        self.assertTrue(result["metadata"]["encoding_fallback_used"])
        self.assertIn("Café", result["content"])
        self.assertTrue(
            any("latin-1 fallback" in warning.lower() for warning in result["warnings"])
        )

    def test_mc04_txt_cp1252_fallback_is_recorded(self):
        file_path = self.test_dir / "cp1252.txt"
        file_path.write_bytes("café".encode("cp1252"))

        result = extract_document(file_path)

        self.assertEqual(result["metadata"]["encoding"], "cp1252")
        self.assertTrue(result["metadata"]["encoding_fallback_used"])
        self.assertEqual(result["source_references"][0]["text"], "café")
        self.assertTrue(any("fallback" in warning.lower() for warning in result["warnings"]))

    def test_mc04_csv_semicolon_delimiter_is_detected(self):
        file_path = self.test_dir / "semicolon.csv"
        file_path.write_text("name;city\nAda;London\n", encoding="utf-8")

        result = extract_document(file_path)

        self.assertEqual(result["metadata"]["delimiter"], ";")
        self.assertIn(["Ada", "London"], [
            reference["values"] for reference in result["source_references"]
        ])

    def test_mc04_csv_tab_and_pipe_delimiters_are_detected(self):
        test_cases = [
            (
                "tab_delimited.csv",
                "name\tcity\nAda\tLondon\n",
                "\t",
            ),
            (
                "pipe_delimited.csv",
                "name|city\nAda|London\n",
                "|",
            ),
        ]

        for filename, csv_content, expected_delimiter in test_cases:
            with self.subTest(delimiter=repr(expected_delimiter)):
                file_path = self.test_dir / filename
                file_path.write_text(csv_content, encoding="utf-8")

                result = extract_document(file_path)

                self.assertEqual(result["status"], "success")
                self.assertEqual(
                    result["metadata"]["delimiter"],
                    expected_delimiter,
                )

                extracted_rows = [
                    reference["values"]
                    for reference in result["source_references"]
                ]

                self.assertIn(["Ada", "London"], extracted_rows)

    def test_mc04_csv_cp1252_fallback_is_recorded(self):
        file_path = self.test_dir / "cp1252.csv"
        file_path.write_bytes("name,city\nAndré,Montréal\n".encode("cp1252"))

        result = extract_document(file_path)

        self.assertEqual(result["metadata"]["encoding"], "cp1252")
        self.assertTrue(result["metadata"]["encoding_fallback_used"])
        self.assertTrue(any(
            "André" in value
            for reference in result["source_references"]
            for value in reference["values"]
        ))

    def test_mc04_markdown_references_include_current_heading(self):
        file_path = self.test_dir / "headings.md"
        file_path.write_text("# Overview\nIntro\n## Details\nBody\n", encoding="utf-8")

        result = extract_document(file_path)

        self.assertEqual(result["source_references"][1]["heading"], "Overview")
        self.assertEqual(result["source_references"][3]["heading"], "Details")
        self.assertEqual(result["source_references"][3]["line"], 4)

    def test_mc04_xlsx_formula_metadata_discloses_unverified_results(self):
        from openpyxl import Workbook

        file_path = self.test_dir / "formula_metadata.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet["A1"] = "=1+2"
        workbook.save(file_path)
        workbook.close()

        result = extract_document(file_path)

        self.assertEqual(result["metadata"]["formula_count"], 1)
        self.assertTrue(result["metadata"]["formula_cells_present"])
        self.assertEqual(result["metadata"]["cached_formula_results"], "not_read")
        self.assertEqual(result["metadata"]["formula_calculation"], "not_performed")
        self.assertTrue(any(
            "cached results were not read" in warning.lower()
            for warning in result["warnings"]
        ))


    def test_validate_document_valid_file(self):
        file_path = self.test_dir / "valid.txt"
        file_path.write_text("ActionLens validation test", encoding="utf-8")

        result = validate_document(file_path)

        self.assertTrue(result["valid"])
        self.assertEqual(result["filename"], "valid.txt")
        self.assertEqual(result["format"], "txt")
        self.assertIsNone(result["error"])

    def test_validate_document_invalid_pdf(self):
        file_path = self.test_dir / "invalid.pdf"
        file_path.write_text("This is not a PDF file.", encoding="utf-8")

        result = validate_document(file_path)

        self.assertFalse(result["valid"])
        self.assertIn("Invalid PDF", result["error"])

    def test_validate_document_unsupported_format(self):
        file_path = self.test_dir / "unsupported.xyz"
        file_path.write_text("Unsupported document", encoding="utf-8")

        result = validate_document(file_path)

        self.assertFalse(result["valid"])
        self.assertEqual(result["error"], "Unsupported file format.")



    def test_all_pdf_pages_fail_returns_failed_status(self):
        file_path = self.test_dir / "all_pages_fail.pdf"

        pdf = canvas.Canvas(str(file_path), pagesize=A4)
        pdf.drawString(72, 780, "Placeholder PDF")
        pdf.save()

        broken_page_1 = Mock()
        broken_page_1.extract_text.side_effect = RuntimeError("Page 1 unreadable")

        broken_page_2 = Mock()
        broken_page_2.extract_text.side_effect = RuntimeError("Page 2 unreadable")

        with patch(
            "scripts.extract_document.PdfReader",
            return_value=Mock(pages=[broken_page_1, broken_page_2]),
        ):
            result = extract_document(file_path)

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["extraction_status"], "failed")
        self.assertEqual(result["content"], "")
        self.assertEqual(len(result["errors"]["items"]), 2)
        self.assertEqual(result["metadata"]["pages_failed"], 2)

    def test_docx_partial_extraction_preserves_previous_content(self):
        file_path = self.test_dir / "partial.docx"

        source_document = Document()
        source_document.add_paragraph("Preserved paragraph content")
        source_document.save(file_path)

        loaded_document = Document(file_path)
        paragraph = loaded_document.paragraphs[0]

        def failing_iterator():
            yield paragraph
            raise RuntimeError("DOCX iteration interrupted")

        fake_document = Mock()
        fake_document.iter_inner_content = failing_iterator

        with patch(
            "scripts.extract_document.Document",
            return_value=fake_document,
        ):
            result = extract_document(file_path)

        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["extraction_status"], "partially_successful")
        self.assertIn("Preserved paragraph content", result["content"])
        self.assertEqual(result["metadata"]["blocks_processed"], 1)
        self.assertEqual(result["metadata"]["blocks_failed"], 1)
        self.assertFalse(result["errors"]["items"][0]["recoverable"] is False)
        self.assertTrue(result["errors"]["items"])
        self.assertTrue(result["warnings"])

    def test_pptx_partial_shape_extraction_preserves_other_shapes(self):
        file_path = self.test_dir / "partial.pptx"

        presentation = Presentation()
        presentation.slides.add_slide(presentation.slide_layouts[6])
        presentation.save(file_path)

        good_shape = Mock()
        good_shape.has_text_frame = True
        good_shape.text = "Preserved slide text"
        good_shape.has_table = False

        broken_shape = Mock(
            has_text_frame=property(
                lambda self: (_ for _ in ()).throw(
                    RuntimeError("Shape extraction failed")
                )
            )
        )

        class BrokenShape:
            @property
            def has_text_frame(self):
                raise RuntimeError("Shape extraction failed")

        fake_slide = Mock()
        fake_slide.shapes = [good_shape, BrokenShape()]

        fake_presentation = Mock()
        fake_presentation.slides = [fake_slide]

        with patch(
            "scripts.extract_document.Presentation",
            return_value=fake_presentation,
        ):
            result = extract_document(file_path)

        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["extraction_status"], "partially_successful")
        self.assertIn("Preserved slide text", result["content"])
        self.assertEqual(result["metadata"]["partially_processed_slides"], 1)
        self.assertEqual(result["metadata"]["shapes_failed"], 1)
        self.assertTrue(result["errors"]["items"])
        self.assertTrue(result["warnings"])


    def _finalize_with_completeness(self, completeness, content="Sample extracted content"):
        return _finalize_result(
            "sample.txt",
            "txt",
            {
                "content_parts": [content] if content else [],
                "source_references": [],
                "warnings": [],
                "errors": [],
                "metadata": {
                    "format": "txt",
                    "completeness": {"status": completeness},
                    "truncated": False,
                },
            },
        )

    def test_partial_completeness_cannot_report_success(self):
        result = self._finalize_with_completeness("partial")

        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["extraction_status"], "partially_successful")
        self.assertIn("Sample extracted content", result["content"])
        self.assertTrue(result["warnings"])

    def test_failed_completeness_cannot_report_success(self):
        result = self._finalize_with_completeness("failed")

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["extraction_status"], "failed")
        self.assertIsNotNone(result["error"])
        self.assertTrue(result["errors"]["items"])

    def test_failed_completeness_preserves_existing_content(self):
        result = self._finalize_with_completeness(
            "failed",
            content="Previously extracted content",
        )

        self.assertEqual(result["extraction_status"], "failed")
        self.assertIn("Previously extracted content", result["content"])

    def test_unknown_completeness_with_content_is_partial(self):
        result = self._finalize_with_completeness("unknown")

        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["extraction_status"], "partially_successful")
        self.assertTrue(result["warnings"])

    def test_unknown_completeness_without_content_is_failed(self):
        result = self._finalize_with_completeness("unknown", content="")

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["extraction_status"], "failed")
        self.assertIsNotNone(result["error"])

    def test_missing_completeness_does_not_imply_success(self):
        result = _finalize_result(
            "sample.txt",
            "txt",
            {
                "content_parts": ["Some content"],
                "source_references": [],
                "warnings": [],
                "errors": [],
                "metadata": {"format": "txt", "truncated": False},
            },
        )

        self.assertEqual(result["extraction_status"], "partially_successful")
        self.assertEqual(result["metadata"]["completeness"]["status"], "unknown")

    def test_explicit_blocked_status_is_preserved(self):
        result = _finalize_result(
            "sample.txt",
            "txt",
            {
                "content_parts": [],
                "source_references": [],
                "warnings": [],
                "errors": [],
                "metadata": {
                    "format": "txt",
                    "completeness": {"status": "failed"},
                },
            },
            forced_status="blocked",
        )

        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["extraction_status"], "blocked")

class TestDocumentExtractionCLI(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.test_dir = Path(self.temp_dir.name)

        self.script_path = (
            Path(__file__).resolve().parents[1]
            / "scripts"
            / "extract_document.py"
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def run_cli(self, *arguments):
        return subprocess.run(
            [
                sys.executable,
                str(self.script_path),
                *map(str, arguments)
            ],
            capture_output=True,
            text=True
        )

    def test_cli_valid_txt_json_output(self):
        file_path = self.test_dir / "sample.txt"
        file_path.write_text(
            "ActionLens CLI Test\nScholarship Amount: INR 25000",
            encoding="utf-8"
        )

        result = self.run_cli(file_path)

        self.assertEqual(result.returncode, 0)

        output = json.loads(result.stdout)

        self.assertEqual(output["status"], "success")
        self.assertEqual(output["format"], "txt")
        self.assertIn("INR 25000", output["content"])
        self.assertEqual(output["extraction_status"], "successful")
        self.assertIn("completeness", output["metadata"])
        self.assertIn("errors", output)

    def test_cli_partial_csv_returns_usable_json(self):
        file_path = self.test_dir / "partial.csv"
        file_path.write_text(
            'Name,Description\nVivek,"Unclosed quotation',
            encoding="utf-8",
        )

        result = self.run_cli(file_path)

        self.assertEqual(result.returncode, 0)
        output = json.loads(result.stdout)
        self.assertEqual(output["status"], "partial")
        self.assertEqual(output["extraction_status"], "partially_successful")
        self.assertIn("Name", output["content"])

    def test_cli_missing_file(self):
        file_path = self.test_dir / "missing.txt"

        result = self.run_cli(file_path)

        self.assertEqual(result.returncode, 1)

        output = json.loads(result.stdout)

        self.assertEqual(output["status"], "error")
        self.assertIsNotNone(output["error"])

    def test_cli_unsupported_format(self):
        file_path = self.test_dir / "sample.xyz"
        file_path.write_text("Unsupported document")

        result = self.run_cli(file_path)

        self.assertEqual(result.returncode, 1)

        output = json.loads(result.stdout)

        self.assertEqual(output["status"], "error")

    def test_cli_json_input_is_not_supported(self):
        file_path = self.test_dir / "sample.json"
        file_path.write_text(
            '{"document": "ActionLens test"}',
            encoding="utf-8",
        )

        result = self.run_cli(file_path)

        self.assertEqual(result.returncode, 1)
        output = json.loads(result.stdout)
        self.assertEqual(output["status"], "error")
        self.assertIn("Unsupported", output["error"])

    def test_cli_missing_argument(self):
        result = self.run_cli()

        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("usage:", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
