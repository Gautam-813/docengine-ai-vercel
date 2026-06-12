"""
Form Field Service - detect, create, and fill PDF form fields.

Supports:
- Detecting existing form fields in PDFs
- Creating new form fields (text, checkbox, dropdown, radio)
- Filling form fields with values
"""

import logging
from typing import Optional, List

logger = logging.getLogger(__name__)


class FormFieldService:
    """Service for PDF form field operations."""

    async def detect_form_fields(self, content: bytes) -> dict:
        """Detect all form fields in a PDF.

        Returns:
            dict with fields list and metadata
        """
        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")
            fields = []

            for page_num in range(doc.page_count):
                page = doc[page_num]
                widgets = page.widgets()

                if widgets:
                    for widget in widgets:
                        field = self._parse_widget(widget, page_num + 1)
                        if field:
                            fields.append(field)

            doc.close()

            return {
                "fields": fields,
                "field_count": len(fields),
                "is_form": len(fields) > 0,
            }

        except Exception as e:
            logger.error(f"Form field detection failed: {e}")
            return {"fields": [], "field_count": 0, "is_form": False}

    def _parse_widget(self, widget, page_number: int) -> Optional[dict]:
        """Parse a PyMuPDF widget into a form field dict."""
        try:
            field_type = widget.field_type
            field_name = widget.field_name or ""

            # Map PyMuPDF field types to our types
            type_map = {
                1: "text",       # PDF_FIELD_TEXT
                2: "checkbox",   # PDF_FIELD_CHECKBOX
                3: "radio",      # PDF_FIELD_RADIOBUTTON
                4: "dropdown",   # PDF_FIELD_LISTBOX
                5: "signature",  # PDF_FIELD_SIGNATURE
            }

            field_type_str = type_map.get(field_type, "text")

            rect = widget.rect
            result = {
                "field_id": f"field_{page_number}_{field_name}",
                "name": field_name,
                "type": field_type_str,
                "page_number": page_number,
                "x": rect.x0,
                "y": rect.y0,
                "width": rect.width,
                "height": rect.height,
                "value": widget.field_value or "",
                "is_readonly": bool(widget.field_flags & (1 << 1)),
                "is_required": bool(widget.field_flags & (1 << 2)),
            }

            # Add options for dropdown/radio
            if field_type_str in ("dropdown", "radio"):
                choices = widget.choice_values
                if choices:
                    result["options"] = list(choices)

            return result

        except Exception as e:
            logger.warning(f"Failed to parse widget: {e}")
            return None

    async def create_form_field(
        self,
        content: bytes,
        page_number: int,
        field_type: str,
        field_name: str,
        x: float,
        y: float,
        width: float,
        height: float,
        options: Optional[List[str]] = None,
    ) -> dict:
        """Create a new form field in the PDF."""
        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")

            if page_number < 1 or page_number > doc.page_count:
                doc.close()
                raise ValueError("Invalid page number")

            page = doc[page_number - 1]
            rect = fitz.Rect(x, y, x + width, y + height)

            # Create widget based on type
            widget = fitz.Widget()

            if field_type == "text":
                widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
            elif field_type == "checkbox":
                widget.field_type = fitz.PDF_WIDGET_TYPE_CHECKBOX
            elif field_type == "radio":
                widget.field_type = fitz.PDF_WIDGET_TYPE_RADIOBUTTON
            elif field_type == "dropdown":
                widget.field_type = fitz.PDF_WIDGET_TYPE_LISTBOX
                if options:
                    widget.choice_values = options
            else:
                widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT

            widget.field_name = field_name
            widget.rect = rect
            widget.field_value = ""
            widget.field_flags = 0

            # Add widget to page
            page.add_widget(widget)

            result_bytes = doc.write(garbage=4, deflate=True)
            doc.close()

            return {
                "success": True,
                "field_name": field_name,
                "field_type": field_type,
                "pdf_bytes": result_bytes,
            }

        except Exception as e:
            logger.error(f"Form field creation failed: {e}")
            raise

    async def fill_form_fields(
        self,
        content: bytes,
        field_values: dict[str, str],
    ) -> dict:
        """Fill form fields with values.

        Args:
            content: Raw PDF bytes
            field_values: Dict of field_name -> value

        Returns:
            dict with success status and PDF bytes
        """
        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")
            filled_count = 0

            for page_num in range(doc.page_count):
                page = doc[page_num]
                widgets = page.widgets()

                if widgets:
                    for widget in widgets:
                        field_name = widget.field_name
                        if field_name in field_values:
                            value = field_values[field_name]

                            # Handle different field types
                            if widget.field_type == fitz.PDF_WIDGET_TYPE_CHECKBOX:
                                widget.field_value = value.lower() in ("true", "yes", "1", "on")
                            elif widget.field_type == fitz.PDF_WIDGET_TYPE_RADIOBUTTON:
                                widget.field_value = value
                            else:
                                widget.field_value = value

                            widget.update()
                            filled_count += 1

            result_bytes = doc.write(garbage=4, deflate=True)
            doc.close()

            return {
                "success": True,
                "filled_count": filled_count,
                "total_fields": len(field_values),
                "pdf_bytes": result_bytes,
            }

        except Exception as e:
            logger.error(f"Form filling failed: {e}")
            raise


# Singleton
form_field_service = FormFieldService()
