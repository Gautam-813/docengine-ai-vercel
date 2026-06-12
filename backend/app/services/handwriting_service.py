"""
Handwriting Service - recognizes and processes handwritten text in documents.

Uses AI vision models (OpenAI GPT-4o, Anthropic Claude) for handwriting recognition,
which is fundamentally different from printed OCR. Handwriting requires:
- Understanding cursive and print variations
- Contextual disambiguation of characters
- Detecting crossed-out text and corrections
- Maintaining handwriting style information
"""

import io
import uuid
import json
import re
import logging
from pathlib import Path
from typing import Optional

from app.core.storage import storage, to_http_url, generate_storage_path

logger = logging.getLogger(__name__)


class HandwritingError(Exception):
    """Custom exception for handwriting processing errors."""
    pass


class HandwritingService:
    """Service for handwriting recognition and processing."""

    HANDWRITING_SYSTEM_PROMPT = """You are a handwriting recognition specialist. Extract all handwritten text from the provided document image.

Handwriting recognition guidelines:
1. Read carefully - cursive writing can be ambiguous
2. Use context to determine difficult characters
3. Note any crossed-out text and what it says underneath
4. Detect corrections, insertions, and margin notes
5. Identify handwriting style (cursive, print, mixed)
6. Preserve the original line breaks and paragraph structure
7. If you're unsure about a word, mark it with [unclear]
8. Note any sketches, diagrams, or non-text elements
9. Detect the writing instrument (pen, pencil, marker)

For each distinct handwriting region, provide:
- The exact text as written (with [unclear] for uncertain parts)
- Whether it's cursive, print, or mixed
- Whether text is crossed out
- Whether there are corrections/insertions
- Your confidence level (0.0-1.0)

Respond in this exact JSON format:
{
  "regions": [
    {
      "text": "the handwritten text",
      "style": "cursive|print|mixed",
      "is_crossed_out": true/false,
      "has_corrections": true/false,
      "confidence": 0.95,
      "notes": "any observations about this region"
    }
  ],
  "full_text": "the complete extracted text from all regions combined",
  "language": "detected language",
  "overall_confidence": 0.9,
  "has_sketches": true/false,
  "writing_instrument": "pen|pencil|marker|unknown"
}"""

    async def detect_handwriting(self, content: bytes, filename: str) -> dict:
        """Detect if a document contains handwritten content.

        Analyzes the document pages to find handwriting regions.
        """
        ext = Path(filename).suffix.lower()
        pages = await self._get_page_images(content, ext)

        handwritten_pages = []
        total_blocks = 0
        has_handwriting = False

        for page_num, img_bytes in pages:
            # First, use AI vision to scan for handwriting
            try:
                result = await self._detect_handwriting_on_image(img_bytes)
                if result.get("has_handwriting", False):
                    handwritten_pages.append(page_num)
                    total_blocks += result.get("block_count", 0)
                    has_handwriting = True
            except Exception as e:
                logger.warning(f"Handwriting detection on page {page_num} failed: {e}")
                continue

        return {
            "has_handwriting": has_handwriting,
            "block_count": total_blocks,
            "pages_with_handwriting": handwritten_pages,
            "message": f"Found handwriting on {len(handwritten_pages)} page(s)" if has_handwriting
            else "No handwriting detected",
        }

    async def analyze(self, content: bytes, filename: str, page: Optional[int] = None) -> dict:
        """Analyze and extract handwritten text from a document.

        Args:
            content: Raw document bytes
            filename: Original filename
            page: Optional specific page to analyze (1-indexed). None = all pages.

        Returns:
            dict with blocks of recognized handwriting, page count, and full text
        """
        ext = Path(filename).suffix.lower()
        pages = await self._get_page_images(content, ext)

        all_blocks = []
        total_text = ""

        for page_num, img_bytes in pages:
            if page is not None and page_num != page:
                continue

            try:
                result = await self._extract_handwriting(img_bytes, page_num)
                all_blocks.extend(result.get("blocks", []))
                total_text += result.get("text", "") + "\n\n"
            except Exception as e:
                logger.error(f"Handwriting extraction on page {page_num} failed: {e}")
                continue

        return {
            "blocks": all_blocks,
            "page_count": len(pages),
            "total_text": total_text.strip(),
            "engine_used": "ai_vision_handwriting",
            "message": f"Extracted {len(all_blocks)} handwriting block(s)",
        }

    async def replace_handwriting(
        self,
        content: bytes,
        filename: str,
        block: dict,
        new_text: str,
    ) -> Optional[bytes]:
        """Replace a handwriting region with digital text.

        Creates a visual representation of the replacement text
        at the position of the original handwriting.

        Returns:
            Modified PDF bytes, or None if replacement failed
        """
        try:
            import fitz

            ext = Path(filename).suffix.lower()
            if ext == ".pdf":
                doc = fitz.open(stream=content, filetype="pdf")
            else:
                # For images, create a PDF first
                doc = fitz.open()
                page = doc.new_page()
                page.insert_image(page.rect, stream=content)

            page_num = block.get("page", 1) - 1
            if page_num < 0 or page_num >= doc.page_count:
                raise HandwritingError(f"Invalid page number: {block.get('page')}")

            page = doc[page_num]
            x = block.get("x", 10)
            y = block.get("y", 10)
            width = block.get("width", 200)
            height = block.get("height", 50)

            # Draw a white background over the handwriting region
            rect = fitz.Rect(x, y, x + width, y + height)
            page.draw_rect(rect, color=(1, 1, 1), fill=(1, 1, 1))

            # Insert the replacement text
            font_size = min(12, height * 0.6)
            page.insert_text(
                fitz.Point(x + 5, y + font_size + 5),
                new_text,
                fontsize=font_size,
                color=(0, 0, 0),
            )

            result_bytes = doc.write(garbage=4, deflate=True)
            doc.close()
            return result_bytes

        except Exception as e:
            logger.error(f"Handwriting replacement failed: {e}")
            return None

    async def summarize(self, content: bytes, filename: str) -> dict:
        """Summarize handwritten document content."""
        # First analyze to get text
        analysis = await self.analyze(content, filename)

        if not analysis.get("total_text", "").strip():
            return {
                "summary": "No handwritten content found to summarize.",
                "word_count": 0,
                "key_points": [],
            }

        # Use AI to summarize the extracted handwriting
        text = analysis["total_text"]

        try:
            from app.services.ai_service import ai_service

            result = await ai_service.summarize(
                document_text=text,
                metadata={"filename": filename, "page_count": analysis["page_count"]},
            )

            word_count = len(text.split())
            summary = result.get("summary", "")

            # Extract key points from summary
            key_points = []
            for line in summary.split("\n"):
                line = line.strip()
                if line.startswith("-") or line.startswith("*") or line.startswith("•"):
                    key_points.append(line.lstrip("- *•").strip())
                elif line and line[0].isdigit() and ". " in line[:4]:
                    key_points.append(line.split(". ", 1)[1] if ". " in line else line)

            return {
                "summary": summary,
                "word_count": word_count,
                "key_points": key_points[:10],  # Top 10 points
            }

        except Exception as e:
            logger.error(f"Handwriting summarization failed: {e}")
            return {
                "summary": text[:2000] + "..." if len(text) > 2000 else text,
                "word_count": len(text.split()),
                "key_points": [],
            }

    async def _get_page_images(self, content: bytes, ext: str) -> list:
        """Convert document pages to image bytes for vision processing."""
        pages = []

        if ext == ".pdf":
            try:
                import fitz

                doc = fitz.open(stream=content, filetype="pdf")
                for page_num in range(doc.page_count):
                    page = doc[page_num]
                    # Render at 200 DPI for handwriting analysis
                    mat = fitz.Matrix(200 / 72, 200 / 72)
                    pix = page.get_pixmap(matrix=mat)
                    img_bytes = pix.tobytes("jpeg")
                    pages.append((page_num + 1, img_bytes))
                doc.close()
            except Exception as e:
                raise HandwritingError(f"Failed to process PDF: {str(e)}")
        else:
            # Image file - use as-is
            pages.append((1, content))

        return pages

    async def _detect_handwriting_on_image(self, image_bytes: bytes) -> dict:
        """Quick scan to detect if an image contains handwriting."""
        from app.core.config import settings
        import base64

        if not settings.OPENAI_API_KEY and not settings.ANTHROPIC_API_KEY:
            return {"has_handwriting": False, "block_count": 0}

        detection_prompt = """Look at this document image. Does it contain any handwritten text (not printed/typed)?

Respond with only JSON:
{
  "has_handwriting": true/false,
  "block_count": 0,
  "confidence": 0.0,
  "notes": "brief observation"
}"""

        try:
            if settings.OPENAI_API_KEY:
                from openai import AsyncOpenAI

                client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
                b64 = base64.b64encode(image_bytes).decode("utf-8")

                response = await client.chat.completions.create(
                    model=settings.OPENAI_MODEL or "gpt-4o",
                    messages=[
                        {"role": "system", "content": "You are a handwriting detector. Respond only with valid JSON."},
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": "Does this image contain handwriting?"},
                                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}", "detail": "low"}},
                            ],
                        },
                    ],
                    max_tokens=200,
                    temperature=0.1,
                )

                content = response.choices[0].message.content or ""
                json_match = re.search(r"\{.*\}", content, re.DOTALL)
                if json_match:
                    parsed = json.loads(json_match.group(0))
                    return parsed

            elif settings.ANTHROPIC_API_KEY:
                from anthropic import AsyncAnthropic

                client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
                b64 = base64.b64encode(image_bytes).decode("utf-8")

                response = await client.messages.create(
                    model=settings.ANTHROPIC_MODEL or "claude-3-5-sonnet-20240620",
                    max_tokens=200,
                    temperature=0.1,
                    system="You are a handwriting detector. Respond only with valid JSON.",
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": "Does this image contain handwriting?"},
                                {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": b64}},
                            ],
                        }
                    ],
                )

                content = ""
                for block in response.content:
                    if hasattr(block, "text"):
                        content += block.text

                json_match = re.search(r"\{.*\}", content, re.DOTALL)
                if json_match:
                    parsed = json.loads(json_match.group(0))
                    return parsed

        except Exception as e:
            logger.warning(f"Handwriting detection failed: {e}")

        return {"has_handwriting": False, "block_count": 0}

    async def _extract_handwriting(self, image_bytes: bytes, page_number: int) -> dict:
        """Extract handwritten text from a page image using AI vision."""
        from app.core.config import settings
        import base64

        if not settings.OPENAI_API_KEY and not settings.ANTHROPIC_API_KEY:
            return {"blocks": [], "text": ""}

        try:
            if settings.OPENAI_API_KEY:
                result = await self._openai_extract(image_bytes, page_number)
                if result and result.get("regions"):
                    return self._convert_result(result, page_number)

            if settings.ANTHROPIC_API_KEY:
                result = await self._anthropic_extract(image_bytes, page_number)
                if result and result.get("regions"):
                    return self._convert_result(result, page_number)

        except Exception as e:
            logger.error(f"Handwriting extraction failed: {e}")

        return {"blocks": [], "text": ""}

    async def _openai_extract(self, image_bytes: bytes, page_number: int) -> dict:
        """Use OpenAI GPT-4o Vision for handwriting recognition."""
        import base64
        from openai import AsyncOpenAI
        from app.core.config import settings

        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        b64 = base64.b64encode(image_bytes).decode("utf-8")

        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL or "gpt-4o",
            messages=[
                {"role": "system", "content": self.HANDWRITING_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Extract all handwritten text from this document page."},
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
            try:
                return json.loads(json_match.group(0))
            except json.JSONDecodeError:
                pass
        return {"regions": [], "full_text": content}

    async def _anthropic_extract(self, image_bytes: bytes, page_number: int) -> dict:
        """Use Anthropic Claude Vision for handwriting recognition."""
        import base64
        from anthropic import AsyncAnthropic
        from app.core.config import settings

        client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        b64 = base64.b64encode(image_bytes).decode("utf-8")

        # Detect MIME type
        mime = "image/jpeg"
        if image_bytes[:8] == b"\x89PNG\r\n\x1a\n":
            mime = "image/png"

        response = await client.messages.create(
            model=settings.ANTHROPIC_MODEL or "claude-3-5-sonnet-20240620",
            max_tokens=4096,
            temperature=0.1,
            system=self.HANDWRITING_SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Extract all handwritten text from this document page."},
                        {"type": "image", "source": {"type": "base64", "media_type": mime, "data": base64.b64encode(image_bytes).decode("utf-8")}},
                    ],
                }
            ],
        )

        content = ""
        for block in response.content:
            if hasattr(block, "text"):
                content += block.text

        json_match = re.search(r"\{.*\}", content, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(0))
            except json.JSONDecodeError:
                pass
        return {"regions": [], "full_text": content}

    def _convert_result(self, result: dict, page_number: int) -> dict:
        """Convert AI vision result to standardized block format."""
        blocks = []
        regions = result.get("regions", [])

        for i, region in enumerate(regions):
            text = region.get("text", "")
            if not text.strip():
                continue

            block = {
                "id": str(uuid.uuid4()),
                "page": page_number,
                "text": text,
                "corrected_text": "",
                "x": region.get("x", 10),
                "y": region.get("y", 10 + i * 30),
                "width": region.get("width", 400),
                "height": region.get("height", 24),
                "confidence": region.get("confidence", 0.5),
                "style": region.get("style", "unknown"),
                "is_crossed_out": region.get("is_crossed_out", False),
                "has_corrections": region.get("has_corrections", False),
            }
            blocks.append(block)

        return {
            "blocks": blocks,
            "text": result.get("full_text", ""),
        }


# Singleton
handwriting_service = HandwritingService()
