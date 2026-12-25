import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from docx import Document
from openpyxl import Workbook
from pptx import Presentation
from pptx.util import Inches
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from scripts.extract_document import (
    validate_document,
    extract_document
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

    def test_missing_file(self):
        result = extract_document(
            self.test_dir / "missing.pdf"
        )

        self.assertEqual(result["status"], "error")
        self.assertIn("does not exist", result["error"])

    def test_unsupported_format(self):
        result = extract_document(
            self.test_dir / "sample.zip"
        )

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

        self.assertEqual(result["status"], "error")
        self.assertIn("Extraction failed", result["error"])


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

    def test_cli_missing_argument(self):
        result = self.run_cli()

        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("usage:", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
