"""
Text Extraction Service - extracts text with precise positions from PDFs.

Returns word-level and line-level position data for inline editing.
"""

import logging
from typing import Optional

logger = logging.getLogger(__name__)


class TextExtractionService:
    """Extract text from PDFs with precise position data for inline editing."""

    async def extract_text_blocks(
        self,
        content: bytes,
        page_number: Optional[int] = None,
    ) -> dict:
        """Extract text blocks with positions from a PDF.

        Args:
            content: Raw PDF bytes
            page_number: Specific page (1-indexed), or None for all pages

        Returns:
            dict with pages, each containing blocks with words and positions
        """
        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")
            pages = []

            start = (page_number - 1) if page_number else 0
            end = page_number if page_number else doc.page_count

            for page_idx in range(start, min(end, doc.page_count)):
                page = doc[page_idx]
                page_data = self._extract_page(page, page_idx + 1)
                pages.append(page_data)

            doc.close()

            return {
                "page_count": len(pages),
                "pages": pages,
            }
        except Exception as e:
            logger.error(f"Text extraction failed: {e}")
            raise

    def _extract_page(self, page, page_number: int) -> dict:
        """Extract all text blocks from a single page."""
        width = page.rect.width
        height = page.rect.height

        # Get detailed text data with positions
        blocks = []

        # Method 1: get_text("dict") for structured blocks
        text_dict = page.get_text("dict", flags=0)

        for block in text_dict.get("blocks", []):
            if block["type"] != 0:  # Skip image blocks
                continue

            block_data = {
                "block_id": f"block_{page_number}_{block['bbox'][0]:.0f}_{block['bbox'][1]:.0f}",
                "x": block["bbox"][0],
                "y": block["bbox"][1],
                "width": block["bbox"][2] - block["bbox"][0],
                "height": block["bbox"][3] - block["bbox"][1],
                "lines": [],
            }

            for line in block.get("lines", []):
                line_data = {
                    "line_id": f"line_{page_number}_{line['bbox'][0]:.0f}_{line['bbox'][1]:.0f}",
                    "x": line["bbox"][0],
                    "y": line["bbox"][1],
                    "width": line["bbox"][2] - line["bbox"][0],
                    "height": line["bbox"][3] - line["bbox"][1],
                    "spans": [],
                }

                for span in line.get("spans", []):
                    text = span.get("text", "")
                    if not text.strip():
                        continue

                    span_data = {
                        "span_id": f"span_{page_number}_{span['bbox'][0]:.0f}_{span['bbox'][1]:.0f}",
                        "text": text,
                        "x": span["bbox"][0],
                        "y": span["bbox"][1],
                        "width": span["bbox"][2] - span["bbox"][0],
                        "height": span["bbox"][3] - span["bbox"][1],
                        "font": span.get("font", "unknown"),
                        "size": span.get("size", 12),
                        "color": span.get("color", 0),
                        "flags": span.get("flags", 0),
                        "origin_x": span.get("origin", [0, 0])[0],
                        "origin_y": span.get("origin", [0, 0])[1],
                    }
                    line_data["spans"].append(span_data)

                if line_data["spans"]:
                    block_data["lines"].append(line_data)

            if block_data["lines"]:
                blocks.append(block_data)

        return {
            "page_number": page_number,
            "width": width,
            "height": height,
            "blocks": blocks,
        }

    async def extract_words(
        self,
        content: bytes,
        page_number: int,
    ) -> list[dict]:
        """Extract individual words with positions from a specific page.

        Returns a flat list of words with precise bounding boxes.
        """
        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")

            if page_number < 1 or page_number > doc.page_count:
                doc.close()
                return []

            page = doc[page_number - 1]

            # Get word-level positions
            words_raw = page.get_text("words")

            words = []
            for i, w in enumerate(words_raw):
                # w = (x0, y0, x1, y1, "word", block_no, line_no, word_no)
                words.append({
                    "word_id": f"word_{page_number}_{i}",
                    "text": w[4],
                    "x": w[0],
                    "y": w[1],
                    "width": w[2] - w[0],
                    "height": w[3] - w[1],
                    "block_no": w[5],
                    "line_no": w[6],
                    "word_no": w[7],
                })

            doc.close()
            return words

        except Exception as e:
            logger.error(f"Word extraction failed: {e}")
            return []

    async def get_text_for_ai(
        self,
        content: bytes,
        page_number: Optional[int] = None,
    ) -> str:
        """Extract plain text for AI context (same as ai_service.extract_text)."""
        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")
            text_parts = []

            start = (page_number - 1) if page_number else 0
            end = page_number if page_number else doc.page_count

            for page_num in range(start, min(end, doc.page_count)):
                page = doc[page_num]
                text = page.get_text().strip()
                if text:
                    text_parts.append(f"--- Page {page_num + 1} ---\n{text}")

            doc.close()
            return "\n\n".join(text_parts)

        except Exception as e:
            logger.warning(f"Text extraction for AI failed: {e}")
            return ""


# Singleton
text_extraction_service = TextExtractionService()
