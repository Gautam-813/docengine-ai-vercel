"""Generate sample PDF for E2E tests."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))


def create_sample_pdf():
    """Create a sample PDF file for testing."""
    try:
        import fitz

        doc = fitz.open()
        page = doc.new_page(width=612, height=792)

        # Add title
        page.insert_text(fitz.Point(72, 72), "Sample Test Document", fontsize=24)

        # Add body text
        page.insert_text(fitz.Point(72, 120), "This is a sample PDF for E2E testing.", fontsize=12)
        page.insert_text(fitz.Point(72, 140), "It contains multiple pages and text content.", fontsize=12)
        page.insert_text(fitz.Point(72, 160), "The AI assistant can summarize this document.", fontsize=12)

        # Add more text
        for i in range(20):
            page.insert_text(fitz.Point(72, 200 + i * 20), f"Line {i+1}: Lorem ipsum dolor sit amet.", fontsize=10)

        # Add second page
        page2 = doc.new_page(width=612, height=792)
        page2.insert_text(fitz.Point(72, 72), "Page Two", fontsize=24)
        page2.insert_text(fitz.Point(72, 120), "This is the second page of the document.", fontsize=12)

        # Add form fields on page 2
        widget = fitz.Widget()
        widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
        widget.field_name = "name_field"
        widget.rect = fitz.Rect(150, 160, 400, 180)
        widget.field_value = ""
        page2.add_widget(widget)

        # Save
        output_path = os.path.join(os.path.dirname(__file__), "sample.pdf")
        doc.save(output_path)
        doc.close()
        print(f"Created sample PDF at: {output_path}")
        return output_path

    except ImportError:
        print("PyMuPDF not installed, creating minimal PDF manually")
        # Create minimal valid PDF manually
        pdf_content = (
            b"%PDF-1.4\n"
            b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
            b"2 0 obj<</Type/Pages/Kids[3 0 R 4 0 R]/Count 2>>endobj\n"
            b"3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
            b"4 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
            b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n"
            b"xref\n0 6\n"
            b"0000000000 65535 f \n"
            b"0000000009 00000 n \n"
            b"0000000058 00000 n \n"
            b"0000000115 00000 n \n"
            b"0000000218 00000 n \n"
            b"0000000321 00000 n \n"
            b"trailer<</Size 6/Root 1 0 R>>\n"
            b"startxref\n390\n%%EOF"
        )

        output_path = os.path.join(os.path.dirname(__file__), "sample.pdf")
        with open(output_path, "wb") as f:
            f.write(pdf_content)
        print(f"Created minimal PDF at: {output_path}")
        return output_path


if __name__ == "__main__":
    create_sample_pdf()
