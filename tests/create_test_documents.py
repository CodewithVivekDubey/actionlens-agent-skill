from pathlib import Path

from docx import Document
from docx.shared import Inches
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


TEST_DATA = Path("tests/sample_documents")
TEST_DATA.mkdir(parents=True, exist_ok=True)


def create_pdf():
    file_path = TEST_DATA / "sample.pdf"

    pdf = canvas.Canvas(str(file_path), pagesize=A4)

    pdf.drawString(72, 780, "ActionLens PDF Test Document")
    pdf.drawString(72, 740, "Document Type: Scholarship Notice")
    pdf.drawString(72, 710, "Scholarship Amount: INR 25,000")
    pdf.drawString(72, 680, "Application Deadline: 31 March 2027")

    pdf.showPage()

    pdf.drawString(72, 780, "Additional Information")
    pdf.drawString(72, 740, "Applicants must be enrolled students.")
    pdf.drawString(72, 710, "Required documents: ID proof and marksheet.")

    pdf.save()

    print(f"Created: {file_path}")


def create_docx():
    file_path = TEST_DATA / "sample.docx"

    document = Document()

    document.add_heading("ActionLens DOCX Test Document", level=1)

    document.add_paragraph(
        "Document Type: Scholarship Notice"
    )

    document.add_paragraph(
        "Scholarship Amount: INR 25,000"
    )

    document.add_paragraph(
        "Application Deadline: 31 March 2027"
    )

    document.add_heading("Eligibility Requirements", level=2)

    document.add_paragraph(
        "Applicants must be enrolled students."
    )

    document.add_paragraph(
        "Required documents: ID proof and marksheet."
    )

    table = document.add_table(rows=1, cols=2)
    table.style = "Table Grid"

    header = table.rows[0].cells
    header[0].text = "Requirement"
    header[1].text = "Details"

    row = table.add_row().cells
    row[0].text = "Scholarship Amount"
    row[1].text = "INR 25,000"

    row = table.add_row().cells
    row[0].text = "Deadline"
    row[1].text = "31 March 2027"

    document.save(file_path)

    print(f"Created: {file_path}")


if __name__ == "__main__":
    create_pdf()
    create_docx()