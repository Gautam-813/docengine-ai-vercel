"""
Form Service - detects form fields and auto-fills documents.

Supports:
- PDF form field detection (AcroForms via PyMuPDF)
- Scanned form field detection (AI vision for image-based forms)
- Auto-fill with profile data or manual field values
- Field type detection (text, checkbox, radio, dropdown, signature, date)
"""

import io
import uuid
import json
import re
import logging
from pathlib import Path
from typing import Optional

from app.core.storage import storage, to_http_url

logger = logging.getLogger(__name__)


class FormServiceError(Exception):
    """Custom exception for form service errors."""
    pass


class FormService:
    """Service for form field detection and auto-fill."""

    FIELD_DETECTION_PROMPT = """You are a form field detection specialist. Analyze this document page and identify ALL form fields.

For each form field, identify:
1. The field label/text nearby (e.g., "Name:", "Email:", "Date:")
2. The field type (text, checkbox, radio, dropdown, signature, date, textarea)
3. Whether the field appears to be required (marked with *, "required", etc.)
4. The approximate position of the field (top-left area of the field)

Look for:
- Empty boxes/lines where text should be entered
- Checkboxes (□, ☐) and radio buttons (○)
- Dropdown arrows or selection indicators
- Signature lines (___ with "Signature" label)
- Date fields with date format indicators
- Lines or underlined spaces for text input
- Multi-line text areas

Respond in this JSON format:
{
  "fields": [
    {
      "label": "Full Name",
      "type": "text",
      "required": true,
      "x": 100, "y": 200, "width": 300, "height": 30
    }
  ],
  "is_form": true/false,
  "total_fields": 0
}"""

    async def detect_fields(self, content: bytes, filename: str) -> dict:
        """Detect form fields in a document.

        First tries PyMuPDF for native PDF form fields (AcroForms).
        Falls back to AI vision for scanned/image-based forms.

        Args:
            content: Raw document bytes
            filename: Original filename for type detection

        Returns:
            dict with fields list, field_count, is_form, detected_by
        """
        ext = Path(filename).suffix.lower()

        if ext == ".pdf":
            # Try native PDF form detection first
            pdf_fields = await self._detect_pdf_form_fields(content)
            if pdf_fields.get("fields"):
                return pdf_fields

        # Fall back to AI vision detection for scanned forms
        return await self._detect_ai_form_fields(content, ext)

    async def _detect_pdf_form_fields(self, content: bytes) -> dict:
        """Detect native PDF form fields using PyMuPDF.

        Detects AcroForm fields (text, checkbox, radio, dropdown, signature).
        """
        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")
            fields = []
            field_count = 0

            # Check for AcroForm widgets
            for page_num in range(doc.page_count):
                page = doc[page_num]

                # Get all widget annotations (form fields)
                for widget in page.widgets():
                    field_type = self._map_pdf_field_type(widget.field_type_string)
                    field_rect = widget.rect

                    field = {
                        "id": str(uuid.uuid4()),
                        "page": page_num + 1,
                        "type": field_type,
                        "label": widget.field_name or "",
                        "name": widget.field_name or "",
                        "x": field_rect.x0,
                        "y": field_rect.y0,
                        "width": field_rect.width,
                        "height": field_rect.height,
                        "required": False,
                        "options": list(widget.choice_values or []),
                        "value": widget.field_value or "",
                        "detected_by": "pdf",
                    }
                    fields.append(field)
                    field_count += 1

                # Also look for text annotations that might be form labels
                # (fields without widget data but with visual form structure)

            doc.close()

            return {
                "fields": fields,
                "field_count": field_count,
                "is_form": field_count > 0,
                "detected_by": "pdf" if field_count > 0 else "none",
            }

        except Exception as e:
            logger.error(f"PDF form field detection failed: {e}")
            return {"fields": [], "field_count": 0, "is_form": False, "detected_by": "none"}

    async def _detect_ai_form_fields(self, content: bytes, ext: str) -> dict:
        """Detect form fields using AI vision (for scanned/image forms)."""
        try:
            from app.core.config import settings

            if not settings.OPENAI_API_KEY and not settings.ANTHROPIC_API_KEY:
                return {"fields": [], "field_count": 0, "is_form": False, "detected_by": "none"}

            # Convert first page to image
            image_bytes = await self._get_page_image(content, ext, page_num=0)

            if not image_bytes:
                return {"fields": [], "field_count": 0, "is_form": False, "detected_by": "none"}

            return await self._analyze_image_for_fields(image_bytes)

        except Exception as e:
            logger.error(f"AI form detection failed: {e}")
            return {"fields": [], "field_count": 0, "is_form": False, "detected_by": "none"}

    async def _analyze_image_for_fields(self, image_bytes: bytes) -> dict:
        """Use AI vision to detect form fields in a page image."""
        import base64
        from app.core.config import settings

        if settings.OPENAI_API_KEY:
            try:
                from openai import AsyncOpenAI

                client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
                b64 = base64.b64encode(image_bytes).decode("utf-8")

                response = await client.chat.completions.create(
                    model=settings.OPENAI_MODEL or "gpt-4o",
                    messages=[
                        {"role": "system", "content": self.FIELD_DETECTION_PROMPT},
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": "Identify all form fields in this document page."},
                                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}", "detail": "high"}},
                            ],
                        },
                    ],
                    max_tokens=4096,
                    temperature=0.1,
                )

                content = response.choices[0].message.content or ""
                json_match = re.search(r"\{.*\}", content, re.DOTALL)
                if json_match:
                    parsed = json.loads(json_match.group(0))
                    raw_fields = parsed.get("fields", [])
                    fields = []
                    for i, f in enumerate(raw_fields):
                        fields.append({
                            "id": str(uuid.uuid4()),
                            "page": 1,
                            "type": f.get("type", "text"),
                            "label": f.get("label", f"Field {i + 1}"),
                            "name": f.get("label", f"field_{i + 1}"),
                            "x": f.get("x", 10),
                            "y": f.get("y", 10 + i * 30),
                            "width": f.get("width", 200),
                            "height": f.get("height", 24),
                            "required": f.get("required", False),
                            "options": f.get("options", []),
                            "value": "",
                            "detected_by": "ai",
                        })

                    return {
                        "fields": fields,
                        "field_count": len(fields),
                        "is_form": len(fields) > 2,
                        "detected_by": "ai",
                    }
            except Exception as e:
                logger.warning(f"OpenAI form detection failed: {e}")

        return {"fields": [], "field_count": 0, "is_form": False, "detected_by": "none"}

    async def auto_fill(
        self,
        content: bytes,
        filename: str,
        field_values: dict[str, str],
        fields: list[dict],
    ) -> Optional[bytes]:
        """Auto-fill form fields with provided values.

        Uses PyMuPDF to fill AcroForm fields or draw text for detected fields.

        Args:
            content: Raw document bytes
            filename: Original filename
            field_values: Dict mapping field name/id to value
            fields: List of detected field definitions

        Returns:
            Modified PDF bytes, or None if filling failed
        """
        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")
            filled_count = 0

            # Try filling native AcroForm fields first
            for page_num in range(doc.page_count):
                page = doc[page_num]
                for widget in page.widgets():
                    field_name = widget.field_name or ""
                    if field_name in field_values:
                        value = field_values[field_name]
                        try:
                            widget.field_value = value
                            widget.update()
                            filled_count += 1
                        except Exception as widget_err:
                            logger.warning(f"Failed to fill widget '{field_name}': {widget_err}")

            # For non-native form fields (detected by AI), draw text at positions
            for field in fields:
                field_id = field.get("id", "")
                field_name = field.get("name", "")
                field_label = field.get("label", "")

                # Match by id, name, or label
                value = field_values.get(field_id) or field_values.get(field_name) or field_values.get(field_label)
                if not value:
                    continue

                page_num = field.get("page", 1) - 1
                if page_num < 0 or page_num >= doc.page_count:
                    continue

                page = doc[page_num]
                x = field.get("x", 10)
                y = field.get("y", 10)
                width = field.get("width", 200)
                height = field.get("height", 24)

                field_type = field.get("type", "text")

                if field_type == "checkbox":
                    # Draw a checkmark in the checkbox area
                    check_size = min(width, height) * 0.6
                    cx = x + (width - check_size) / 2
                    cy = y + (height - check_size) / 2
                    if value.lower() in ("yes", "true", "x", "✓", "1"):
                        page.insert_text(
                            fitz.Point(cx, cy + check_size),
                            "✓",
                            fontsize=check_size,
                            color=(0, 0, 0),
                        )
                        filled_count += 1
                elif field_type in ("text", "textarea", "date", "dropdown"):
                    # Draw a white background and insert text
                    rect = fitz.Rect(x, y, x + width, y + height)
                    page.draw_rect(rect, color=(1, 1, 1), fill=(1, 1, 1))
                    font_size = min(10, height * 0.6)
                    page.insert_text(
                        fitz.Point(x + 3, y + font_size + 3),
                        value,
                        fontsize=font_size,
                        color=(0, 0, 0),
                    )
                    filled_count += 1
                elif field_type == "signature":
                    # Draw a stylized signature line
                    rect = fitz.Rect(x, y, x + width, y + height)
                    page.draw_rect(rect, color=(1, 1, 1), fill=(1, 1, 1))
                    font_size = min(14, height * 0.7)
                    page.insert_text(
                        fitz.Point(x + 3, y + font_size + 3),
                        value,
                        fontsize=font_size,
                        color=(0, 0, 64),  # Dark blue like a pen
                    )
                    filled_count += 1

            if filled_count == 0:
                logger.warning("No fields were filled")
                doc.close()
                return None

            result_bytes = doc.write(garbage=4, deflate=True)
            doc.close()

            return result_bytes

        except Exception as e:
            logger.error(f"Form auto-fill failed: {e}")
            return None

    def _map_pdf_field_type(self, field_type: str) -> str:
        """Map PyMuPDF field type string to standard type."""
        mapping = {
            "Text": "text",
            "CheckBox": "checkbox",
            "RadioButton": "radio",
            "ComboBox": "dropdown",
            "ListBox": "dropdown",
            "Signature": "signature",
            "Button": "button",
        }
        return mapping.get(field_type, "text")

    async def _get_page_image(self, content: bytes, ext: str, page_num: int = 0) -> Optional[bytes]:
        """Convert a specific page to JPEG image bytes."""
        try:
            if ext == ".pdf":
                import fitz

                doc = fitz.open(stream=content, filetype="pdf")
                if page_num >= doc.page_count:
                    doc.close()
                    return None

                page = doc[page_num]
                mat = fitz.Matrix(200 / 72, 200 / 72)
                pix = page.get_pixmap(matrix=mat)
                img_bytes = pix.tobytes("jpeg")
                doc.close()
                return img_bytes
            else:
                # For images, return as-is
                return content
        except Exception as e:
            logger.error(f"Failed to get page image: {e}")
            return None


# Singleton
form_service = FormService()
