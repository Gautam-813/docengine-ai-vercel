"""
Text Editing Service - redact and insert text in PDFs.

Handles the core operations for inline PDF text editing:
- Redact (remove) existing text at specific positions
- Insert new text with font matching
- Apply all edits and generate final PDF
"""

import io
import logging
import uuid
from typing import Optional, List
from pathlib import Path

from app.core.storage import storage, generate_storage_path

logger = logging.getLogger(__name__)

# Font name mapping: PDF font names -> PyMuPDF built-in fonts
FONT_MAP = {
    "helv": "helv",      # Helvetica
    "Helvetica": "helv",
    "Arial": "helv",
    "Times": "times",    # Times Roman
    "Times-Roman": "times",
    "Courier": "cour",   # Courier
    "CourierNew": "cour",
    "Symbol": "symb",
    "ZapfDingbats": "zadb",
}

# Built-in fonts that PyMuPDF can use
BUILTIN_FONTS = ["helv", "times", "cour", "symb", "zadb"]


class TextEditingService:
    """Service for editing text within PDF documents."""

    async def apply_text_edits(
        self,
        original_content: bytes,
        edits: list[dict],
        user_id: str,
        filename: str = "document.pdf",
    ) -> dict:
        """Apply text edits (redact + insert) to a PDF.

        Args:
            original_content: Raw PDF bytes
            edits: List of edit operations, each with:
                - type: "redact" or "insert"
                - page_number: 1-indexed page
                - For redact: x, y, width, height (bounding box)
                - For insert: x, y, text, font, size, color
            user_id: User UUID for storage path
            filename: Original filename

        Returns:
            dict with file_url, page_count, file_size
        """
        try:
            import fitz

            doc = fitz.open(stream=original_content, filetype="pdf")

            # Group edits by page
            edits_by_page = {}
            for edit in edits:
                page_num = edit.get("page_number", 1)
                if page_num not in edits_by_page:
                    edits_by_page[page_num] = []
                edits_by_page[page_num].append(edit)

            # Apply edits page by page
            for page_num, page_edits in edits_by_page.items():
                if page_num < 1 or page_num > doc.page_count:
                    continue

                page = doc[page_num - 1]

                # First pass: apply all redactions
                for edit in page_edits:
                    if edit["type"] == "redact":
                        self._apply_redaction(page, edit)

                # Apply redactions (this removes the text)
                page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)

                # Second pass: insert new text
                for edit in page_edits:
                    if edit["type"] == "insert":
                        self._apply_insertion(page, edit)

            # Save optimized PDF
            result_bytes = doc.write(garbage=4, deflate=True, clean=True)
            doc.close()

            # Store result
            safe_name = Path(filename).stem or "document"
            storage_path = generate_storage_path(user_id, f"{safe_name}_edited.pdf")
            file_url = await storage.save(result_bytes, storage_path, "application/pdf")

            return {
                "file_url": file_url,
                "page_count": len(edits_by_page),
                "file_size": len(result_bytes),
                "edits_applied": len(edits),
            }

        except Exception as e:
            logger.error(f"Text editing failed: {e}")
            raise

    def _apply_redaction(self, page, edit: dict) -> None:
        """Apply a redaction annotation to remove text."""
        import fitz

        x = edit.get("x", 0)
        y = edit.get("y", 0)
        width = edit.get("width", 100)
        height = edit.get("height", 20)

        rect = fitz.Rect(x, y, x + width, y + height)

        # Add redaction annotation (white fill by default)
        page.add_redact_annot(
            rect,
            fill=(1, 1, 1),  # White fill
            text="",
            fontsize=0,
        )

    def _apply_insertion(self, page, edit: dict) -> None:
        """Insert new text at a specific position."""
        import fitz

        x = edit.get("x", 0)
        y = edit.get("y", 0)
        text = edit.get("text", "")
        font_name = edit.get("font", "helv")
        font_size = edit.get("size", 12)
        color_hex = edit.get("color", "#000000")

        if not text:
            return

        # Convert hex color to RGB tuple
        color = self._hex_to_rgb(color_hex)

        # Map font name to PyMuPDF built-in font
        pdf_font = FONT_MAP.get(font_name, "helv")

        # Insert text
        # Note: insert_text uses origin point (baseline left)
        point = fitz.Point(x, y + font_size)  # Adjust y to baseline

        page.insert_text(
            point,
            text,
            fontsize=font_size,
            fontname=pdf_font,
            color=color,
        )

    async def find_and_replace(
        self,
        original_content: bytes,
        find_text: str,
        replace_text: str,
        page_number: Optional[int] = None,
        case_sensitive: bool = True,
    ) -> dict:
        """Find and replace text in a PDF.

        Returns the list of replacements made and generates new PDF.
        """
        try:
            import fitz

            doc = fitz.open(stream=original_content, filetype="pdf")
            replacements = []

            start = (page_number - 1) if page_number else 0
            end = page_number if page_number else doc.page_count

            for page_idx in range(start, min(end, doc.page_count)):
                page = doc[page_idx]

                # Search for text instances
                flags = fitz.TEXT_PRESERVE_WHITESPACE
                if not case_sensitive:
                    flags |= fitz.TEXT_IGNORE_CASE

                text_instances = page.search_for(find_text, flags=flags)

                for inst in text_instances:
                    replacements.append({
                        "page": page_idx + 1,
                        "x": inst.x0,
                        "y": inst.y0,
                        "width": inst.width,
                        "height": inst.height,
                        "original": find_text,
                        "replacement": replace_text,
                    })

                    # Redact original text
                    page.add_redact_annot(
                        inst,
                        fill=(1, 1, 1),
                        text="",
                        fontsize=0,
                    )

                # Apply all redactions on this page
                page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)

                # Insert replacements
                for repl in replacements:
                    if repl["page"] == page_idx + 1:
                        # Estimate font size from original height
                        estimated_size = max(8, min(72, repl["height"] * 0.8))

                        point = fitz.Point(repl["x"], repl["y"] + estimated_size)
                        page.insert_text(
                            point,
                            repl["replacement"],
                            fontsize=estimated_size,
                            fontname="helv",
                            color=(0, 0, 0),
                        )

            result_bytes = doc.write(garbage=4, deflate=True, clean=True)
            doc.close()

            return {
                "replacements": replacements,
                "count": len(replacements),
                "pdf_bytes": result_bytes,
            }

        except Exception as e:
            logger.error(f"Find and replace failed: {e}")
            raise

    async def whiteout_region(
        self,
        original_content: bytes,
        page_number: int,
        x: float,
        y: float,
        width: float,
        height: float,
        user_id: str,
        filename: str = "document.pdf",
    ) -> dict:
        """Cover a region with a white rectangle (whiteout)."""
        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")

            if page_number < 1 or page_number > doc.page_count:
                doc.close()
                raise ValueError("Invalid page number")

            page = doc[page_number - 1]
            rect = fitz.Rect(x, y, x + width, y + height)

            # Draw white rectangle
            page.draw_rect(
                rect,
                color=(1, 1, 1),
                fill=(1, 1, 1),
                width=0,
            )

            result_bytes = doc.write(garbage=4, deflate=True, clean=True)
            doc.close()

            safe_name = Path(filename).stem or "document"
            storage_path = generate_storage_path(user_id, f"{safe_name}_whiteout.pdf")
            file_url = await storage.save(result_bytes, storage_path, "application/pdf")

            return {
                "file_url": file_url,
                "file_size": len(result_bytes),
            }

        except Exception as e:
            logger.error(f"Whiteout failed: {e}")
            raise

    async def apply_shape_edits(
        self,
        original_content: bytes,
        shapes: list[dict],
        user_id: str,
        filename: str = "document.pdf",
    ) -> dict:
        """Apply shape annotations (rectangles, ellipses, lines, arrows) to PDF."""
        try:
            import fitz

            doc = fitz.open(stream=original_content, filetype="pdf")

            # Group shapes by page
            shapes_by_page = {}
            for shape in shapes:
                page_num = shape.get("pageNumber", 1)
                if page_num not in shapes_by_page:
                    shapes_by_page[page_num] = []
                shapes_by_page[page_num].append(shape)

            for page_num, page_shapes in shapes_by_page.items():
                if page_num < 1 or page_num > doc.page_count:
                    continue

                page = doc[page_num - 1]

                for shape in page_shapes:
                    self._render_shape_on_page(page, shape)

            result_bytes = doc.write(garbage=4, deflate=True, clean=True)
            doc.close()

            safe_name = Path(filename).stem or "document"
            storage_path = generate_storage_path(user_id, f"{safe_name}_annotated.pdf")
            file_url = await storage.save(result_bytes, storage_path, "application/pdf")

            return {
                "file_url": file_url,
                "page_count": len(shapes_by_page),
                "file_size": len(result_bytes),
            }

        except Exception as e:
            logger.error(f"Shape editing failed: {e}")
            raise

    def _render_shape_on_page(self, page, shape: dict) -> None:
        """Render a shape annotation on a PDF page."""
        import fitz

        shape_type = shape.get("type", "rectangle")
        data = shape.get("data", {})
        color_hex = data.get("stroke", data.get("fill", "#000000"))
        color = self._hex_to_rgb(color_hex)
        stroke_width = data.get("strokeWidth", 2)

        if shape_type == "rectangle":
            x = data.get("x", 0)
            y = data.get("y", 0)
            w = data.get("width", 100)
            h = data.get("height", 100)
            fill_hex = data.get("fill", None)
            fill = self._hex_to_rgb(fill_hex) if fill_hex else None

            rect = fitz.Rect(x, y, x + w, y + h)
            page.draw_rect(
                rect,
                color=color,
                fill=fill,
                width=stroke_width,
            )

        elif shape_type == "ellipse":
            x = data.get("x", 0)
            y = data.get("y", 0)
            w = data.get("width", 100)
            h = data.get("height", 100)

            rect = fitz.Rect(x, y, x + w, y + h)
            page.draw_oval(
                rect,
                color=color,
                width=stroke_width,
            )

        elif shape_type == "line":
            x1 = data.get("x1", 0)
            y1 = data.get("y1", 0)
            x2 = data.get("x2", 100)
            y2 = data.get("y2", 100)

            page.draw_line(
                fitz.Point(x1, y1),
                fitz.Point(x2, y2),
                color=color,
                width=stroke_width,
            )

        elif shape_type == "arrow":
            x1 = data.get("x1", 0)
            y1 = data.get("y1", 0)
            x2 = data.get("x2", 100)
            y2 = data.get("y2", 100)

            # Draw line
            page.draw_line(
                fitz.Point(x1, y1),
                fitz.Point(x2, y2),
                color=color,
                width=stroke_width,
            )

            # Draw arrowhead
            import math
            angle = math.atan2(y2 - y1, x2 - x1)
            arrow_len = 10
            arrow_angle = 0.5

            ax1 = x2 - arrow_len * math.cos(angle - arrow_angle)
            ay1 = y2 - arrow_len * math.sin(angle - arrow_angle)
            ax2 = x2 - arrow_len * math.cos(angle + arrow_angle)
            ay2 = y2 - arrow_len * math.sin(angle + arrow_angle)

            page.draw_line(
                fitz.Point(x2, y2),
                fitz.Point(ax1, ay1),
                color=color,
                width=stroke_width,
            )
            page.draw_line(
                fitz.Point(x2, y2),
                fitz.Point(ax2, ay2),
                color=color,
                width=stroke_width,
            )

    def _hex_to_rgb(self, hex_color: str) -> tuple:
        """Convert hex color to RGB tuple (0-1 range)."""
        if not hex_color:
            return (0, 0, 0)
        hex_color = hex_color.lstrip("#")
        if len(hex_color) == 3:
            hex_color = "".join(c * 2 for c in hex_color)
        try:
            return tuple(int(hex_color[i:i+2], 16) / 255.0 for i in (0, 2, 4))
        except (ValueError, IndexError):
            return (0, 0, 0)


# Singleton
text_editing_service = TextEditingService()
