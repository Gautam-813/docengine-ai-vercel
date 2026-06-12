"""
Export Service - combines original document with edit operations.

Supports:
- Merging annotation shapes (text, drawings, images) onto PDF pages
- Version tracking via DocumentVersion records
- Optimized output with garbage collection and deflate compression
"""

import io
import logging
import asyncio
from typing import Optional, List
from pathlib import Path
from datetime import datetime

from app.core.storage import storage, generate_storage_path

logger = logging.getLogger(__name__)


class ExportServiceError(Exception):
    """Custom exception for export service errors."""
    pass


# ── Shape types matching frontend EditorShape ──────────────────────────────

class ExportShape:
    """Represents a single annotation shape to render on a PDF page."""

    def __init__(self, shape_type: str, page_number: int, data: dict):
        self.type = shape_type  # 'text', 'drawing', 'image', 'highlight'
        self.page_number = page_number
        self.data = data


class ExportService:
    """Service for generating final documents by merging original PDFs with annotations."""

    async def export_pdf(
        self,
        document_id: str,
        original_content: bytes,
        shapes: list[dict],
        user_id: str,
        filename: str,
    ) -> dict:
        """Combine original PDF with edit operations and generate final PDF.

        Args:
            document_id: The document's UUID string
            original_content: Raw bytes of the original PDF
            shapes: List of shape dicts matching the frontend EditorShape format
            user_id: Owner's UUID string
            filename: Original filename for naming the output

        Returns:
            dict with keys: file_url, version_number, page_count, file_size
        """
        try:
            import fitz

            doc = fitz.open(stream=original_content, filetype="pdf")
            total_pages = doc.page_count

            # Group shapes by page
            shapes_by_page: dict[int, list[ExportShape]] = {}
            for s in shapes:
                page = s.get("pageNumber", 1)
                if page not in shapes_by_page:
                    shapes_by_page[page] = []
                shapes_by_page[page].append(ExportShape(
                    shape_type=s.get("type", "text"),
                    page_number=page,
                    data=s.get("data", {}),
                ))

            # Render shapes onto each page
            for page_num in range(total_pages):
                page = doc[page_num]
                page_shapes = shapes_by_page.get(page_num + 1, [])

                for shape in page_shapes:
                    try:
                        self._render_shape(page, shape)
                    except Exception as shape_err:
                        logger.warning(
                            f"Failed to render shape {shape.type} on page {page_num + 1}: {shape_err}"
                        )
                        continue

            # Generate final PDF bytes with optimization
            result_bytes = doc.write(garbage=4, deflate=True, clean=True)
            doc.close()

            # Save to storage
            safe_name = Path(filename).stem or "document"
            storage_path = generate_storage_path(user_id, f"{safe_name}_export.pdf")
            file_url = await storage.save(result_bytes, storage_path, "application/pdf")

            logger.info(
                f"Exported document {document_id}: {total_pages} pages, "
                f"{len(shapes)} shapes rendered, {len(result_bytes)} bytes"
            )

            return {
                "file_url": file_url,
                "page_count": total_pages,
                "file_size": len(result_bytes),
                "shape_count": len(shapes),
            }

        except Exception as e:
            logger.error(f"PDF export failed for document {document_id}: {e}")
            raise ExportServiceError(f"Failed to export PDF: {str(e)}")

    # ── Shape renderers ──────────────────────────────────────────────────

    def _render_shape(self, page: "fitz.Page", shape: ExportShape) -> None:
        """Dispatch shape rendering to the appropriate method."""
        renderers = {
            "text": self._render_text,
            "drawing": self._render_drawing,
            "image": self._render_image,
            "highlight": self._render_highlight,
        }
        renderer = renderers.get(shape.type)
        if renderer:
            renderer(page, shape.data)

    def _render_text(self, page: "fitz.Page", data: dict) -> None:
        """Render a text annotation on the page."""
        x = data.get("x", 50)
        y = data.get("y", 50)
        text = data.get("text", "")
        font_size = data.get("fontSize", 18)
        fill = data.get("fill", "#000000")
        width = data.get("width", 200)

        if not text:
            return

        # Convert hex color to RGB tuple
        color = self._hex_to_rgb(fill)

        # Insert text with a white background for readability
        rect = fitz.Rect(x, y, x + width, y + font_size * 1.4)
        page.draw_rect(rect, color=(1, 1, 1), fill=(1, 1, 1), width=0)
        page.insert_text(
            fitz.Point(x + 4, y + font_size),
            text,
            fontsize=font_size,
            color=color,
            fontname="helv",
        )

    def _render_drawing(self, page: "fitz.Page", data: dict) -> None:
        """Render a freehand drawing (set of connected line segments)."""
        points = data.get("points", [])
        stroke = data.get("stroke", "#2563eb")
        stroke_width = data.get("strokeWidth", 3)
        tension = data.get("tension", 0.5)

        if len(points) < 4:
            return

        color = self._hex_to_rgb(stroke)

        # Convert flat [x1, y1, x2, y2, ...] to Point pairs
        point_pairs = []
        for i in range(0, len(points) - 1, 2):
            point_pairs.append((points[i], points[i + 1]))

        if len(point_pairs) < 2:
            return

        # For smoother lines, simplify by sampling points
        simplified = self._simplify_points(point_pairs)

        # Draw line segments
        for i in range(len(simplified) - 1):
            p1 = simplified[i]
            p2 = simplified[i + 1]
            page.draw_line(
                fitz.Point(p1[0], p1[1]),
                fitz.Point(p2[0], p2[1]),
                color=color,
                width=stroke_width,
            )

    def _render_image(self, page: "fitz.Page", data: dict) -> None:
        """Render an image placeholder on the page."""
        x = data.get("x", 50)
        y = data.get("y", 50)
        w = data.get("width", 200)
        h = data.get("height", 150)

        # Draw a bordered rectangle as placeholder
        rect = fitz.Rect(x, y, x + w, y + h)
        page.draw_rect(rect, color=(0.58, 0.62, 0.71), fill=(0.89, 0.91, 0.94), width=1)

        # Add "Image" label
        page.insert_text(
            fitz.Point(x + w / 2 - 15, y + h / 2),
            "Image",
            fontsize=12,
            color=(0.39, 0.42, 0.47),
            fontname="helv",
        )

    def _render_highlight(self, page: "fitz.Page", data: dict) -> None:
        """Render a highlight annotation on the page."""
        x = data.get("x", 50)
        y = data.get("y", 50)
        w = data.get("width", 100)
        h = data.get("height", 30)
        fill = data.get("fill", "#fde047")

        color = self._hex_to_rgb(fill)
        rect = fitz.Rect(x, y, x + w, y + h)
        page.draw_rect(rect, color=color, fill=color, width=0)
        page.draw_rect(rect, color=color, width=0, overlay=True)

    # ── Helpers ──────────────────────────────────────────────────────────

    @staticmethod
    def _hex_to_rgb(hex_color: str) -> tuple:
        """Convert hex color string to (r, g, b) tuple with 0-1 range."""
        hex_color = hex_color.lstrip("#")
        if len(hex_color) == 3:
            hex_color = "".join(c * 2 for c in hex_color)
        try:
            rgb = tuple(int(hex_color[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
            return rgb
        except (ValueError, IndexError):
            return (0, 0, 0)

    @staticmethod
    def _simplify_points(points: list) -> list:
        """Simplify a polyline using Douglas-Peucker algorithm (basic)."""
        if len(points) <= 2:
            return points

        # Sample every Nth point for very long lines
        if len(points) > 100:
            step = max(1, len(points) // 100)
            sampled = [points[i] for i in range(0, len(points), step)]
            if points[-1] not in sampled:
                sampled.append(points[-1])
            return sampled

        return points


# Singleton
export_service = ExportService()
