"""
OCR Service - handles text extraction from scanned documents and images.

Supports:
- AI Vision OCR (OpenAI GPT-4o / Anthropic Claude) for high accuracy
- Pytesseract (Tesseract OCR) as a local fallback
- Document scanning detection
- Searchable PDF creation by overlaying text on images
- Text block extraction with position data
"""

import io
import os
import uuid
import json
import logging
import asyncio
from pathlib import Path
from typing import Optional, List, Tuple

from app.core.storage import storage, to_http_url

logger = logging.getLogger(__name__)


class OCRError(Exception):
    """Custom exception for OCR errors."""
    pass


class OCRService:
    """Service for OCR processing of scanned documents and images.

    Supports:
    - AI Vision OCR (OpenAI GPT-4o / Anthropic Claude) for highest accuracy
    - PaddleOCR (Baidu PaddlePaddle) for high-accuracy local OCR
    - Pytesseract (Tesseract OCR) as a local fallback
    - PP-Structure for document layout analysis and table extraction
    """

    # ── Lazy-loaded PaddleOCR instances ────────────────────────────────────
    _paddle_ocr_instance = None
    _paddle_table_instance = None
    _paddle_available = None

    AI_OCR_SYSTEM_PROMPT = """You are an OCR (Optical Character Recognition) engine. Extract all text from the provided document image with high accuracy.

For each page, return:
1. The full text content preserving the original layout and structure
2. The detected language
3. Any notable formatting (tables, lists, headers, etc.)

Guidelines:
- Extract EVERY visible character - do not miss any text
- Preserve paragraph breaks and line structure
- Detect tables and maintain column alignment
- Identify headers, footers, page numbers
- Note any handwritten content vs printed content
- Report confidence level (high/medium/low)
- Keep the original spelling even if it seems wrong

Respond in this exact JSON format:
{
  "text": "full extracted text from the image",
  "language": "detected language code (e.g., eng)",
  "confidence": "high|medium|low",
  "has_tables": true/false,
  "has_handwriting": true/false,
  "formatting_notes": "any notable observations about the document layout"
}"""

    async def detect_scan(self, content: bytes, filename: str) -> dict:
        """Detect if a document is a scanned PDF (image-based) or has extractable text.

        Returns:
            dict with is_scanned, has_text, page_count, confidence
        """
        ext = Path(filename).suffix.lower()

        if ext != ".pdf":
            return {
                "is_scanned": True,
                "has_text": False,
                "page_count": 1,
                "confidence": 1.0,
                "recommendation": "Image file - OCR recommended",
            }

        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")
            page_count = doc.page_count
            total_chars = 0
            text_pages = 0

            for page_num in range(page_count):
                page = doc[page_num]
                text = page.get_text().strip()
                if len(text) > 20:
                    text_pages += 1
                    total_chars += len(text)

            doc.close()

            has_text = total_chars > 100
            is_scanned = not has_text

            # Calculate confidence based on text coverage
            text_ratio = text_pages / max(page_count, 1)

            return {
                "is_scanned": is_scanned,
                "has_text": has_text,
                "page_count": page_count,
                "confidence": round(1.0 - text_ratio if is_scanned else text_ratio, 2),
                "recommendation": "Document looks digital - no OCR needed" if has_text
                else "Document appears scanned - OCR recommended",
            }
        except Exception as e:
            logger.error(f"Scan detection failed: {e}")
            return {
                "is_scanned": True,
                "has_text": False,
                "page_count": 1,
                "confidence": 0.5,
                "recommendation": "Could not determine document type - OCR recommended",
            }

    async def process(
        self,
        content: bytes,
        filename: str,
        engine: str = "auto",
        language: str = "eng",
    ) -> dict:
        """Process a document and extract text using OCR.

        Args:
            content: Raw document bytes (PDF or image)
            filename: Original filename for type detection
            engine: 'auto', 'ai', or 'tesseract'
            language: Language code for Tesseract (e.g., 'eng', 'fra', 'deu')

        Returns:
            dict with page_count, text_pages, engine_used, searchable_pdf_url
        """
        ext = Path(filename).suffix.lower()
        is_pdf = ext == ".pdf"

        if is_pdf:
            return await self._process_pdf(content, engine, language)
        else:
            return await self._process_image(content, filename, engine, language)

    async def _process_pdf(
        self,
        content: bytes,
        engine: str = "auto",
        language: str = "eng",
    ) -> dict:
        """Process a PDF document through OCR."""
        import fitz

        doc = fitz.open(stream=content, filetype="pdf")
        page_count = doc.page_count
        text_pages = []
        engine_used = "none"
        searchable_pdf = None

        # Check if PDF already has text (digital PDF)
        has_text = False
        for pn in range(min(page_count, 3)):
            page = doc[pn]
            if len(page.get_text().strip()) > 50:
                has_text = True
                break

        if has_text and engine == "auto":
            # Digital PDF - just extract existing text
            for page_num in range(page_count):
                page = doc[page_num]
                text = page.get_text().strip()
                blocks = self._extract_text_blocks(page)
                text_pages.append({
                    "page": page_num + 1,
                    "text": text,
                    "blocks": blocks,
                })
            engine_used = "pdf_text_extraction"
        else:
            # Scanned PDF - convert pages to images and OCR
            try:
                from pdf2image import convert_from_bytes

                images = convert_from_bytes(content, dpi=300, fmt="jpeg")

                for page_num, img in enumerate(images):
                    img_buffer = io.BytesIO()
                    img.save(img_buffer, format="JPEG", quality=95)
                    img_bytes = img_buffer.getvalue()

                    page_result = await self._ocr_image_bytes(
                        img_bytes, page_num + 1, engine, language
                    )
                    text_pages.append(page_result)

                engine_used = f"ocr_{engine if engine != 'auto' else 'ai'}"

                # Generate searchable PDF from OCR results
                searchable_pdf = await self._create_searchable_pdf(
                    content, text_pages
                )
            except Exception as e:
                logger.error(f"PDF OCR processing failed: {e}")
                raise OCRError(f"Failed to OCR PDF: {str(e)}")

        doc.close()

        result = {
            "page_count": page_count,
            "text_pages": text_pages,
            "engine_used": engine_used,
            "searchable_pdf_url": "",
            "message": f"Extracted text from {len(text_pages)} page(s) using {engine_used}",
        }

        if searchable_pdf:
            result["searchable_pdf_url"] = searchable_pdf

        return result

    async def _process_image(
        self,
        content: bytes,
        filename: str,
        engine: str = "auto",
        language: str = "eng",
    ) -> dict:
        """Process an image file through OCR."""
        page_result = await self._ocr_image_bytes(
            content, 1, engine, language
        )

        return {
            "page_count": 1,
            "text_pages": [page_result],
            "engine_used": f"ocr_{engine if engine != 'auto' else 'ai'}",
            "searchable_pdf_url": "",
            "message": f"Extracted text from image using {engine if engine != 'auto' else 'ai'} OCR",
        }

    def _get_paddle_ocr(self) -> Optional[any]:
        """Lazy-load and return the PaddleOCR instance.

        Returns None if PaddleOCR is not available.
        Model files download on first invocation (~500MB on first run).
        """
        if self._paddle_available is False:
            return None

        if self._paddle_ocr_instance is not None:
            return self._paddle_ocr_instance

        logger.info("Initializing PaddleOCR (may download models on first run)...")
        try:
            from paddleocr import PaddleOCR
            self._paddle_ocr_instance = PaddleOCR(
                use_angle_cls=True,
                lang='en',
                use_gpu=False,
                show_log=False,
            )
            self._paddle_available = True
            logger.info("PaddleOCR initialized successfully")
            return self._paddle_ocr_instance
        except Exception as e:
            logger.warning(f"PaddleOCR not available: {e}")
            self._paddle_available = False
            return None

    def _get_paddle_table_engine(self) -> Optional[any]:
        """Lazy-load and return the PP-Structure table engine.

        Returns None if PP-Structure is not available.
        Model files download on first invocation.
        """
        if self._paddle_available is False:
            return None

        if self._paddle_table_instance is not None:
            return self._paddle_table_instance

        logger.info("Initializing PP-Structure (may download models on first run)...")
        try:
            from paddleocr import PPStructure
            self._paddle_table_instance = PPStructure(
                table=True,
                ocr=True,
                show_log=False,
            )
            logger.info("PP-Structure initialized successfully")
            return self._paddle_table_instance
        except Exception as e:
            logger.warning(f"PP-Structure not available: {e}")
            self._paddle_available = False
            return None

    async def preload_paddle_models(self) -> None:
        """Pre-load PaddleOCR and PP-Structure models at server startup.

        Runs initialization in a thread pool to avoid blocking the event loop.
        Call this during FastAPI startup event.
        """
        logger.info("Pre-loading PaddleOCR models in background...")

        async def _load_ocr():
            loop = asyncio.get_event_loop()
            try:
                await loop.run_in_executor(None, self._get_paddle_ocr)
            except Exception as e:
                logger.warning(f"PaddleOCR preload failed: {e}")

        async def _load_table():
            loop = asyncio.get_event_loop()
            try:
                await loop.run_in_executor(None, self._get_paddle_table_engine)
            except Exception as e:
                logger.warning(f"PP-Structure preload failed: {e}")

        # Run both in parallel
        await asyncio.gather(_load_ocr(), _load_table())
        logger.info("PaddleOCR model preload complete" + (" (models already cached)" if self._paddle_available else " (not available)"))

    async def _paddle_ocr(
        self, image_bytes: bytes, page_number: int, language: str = "en"
    ) -> dict:
        """Run OCR using PaddleOCR.

        Converts bytes -> numpy array, runs detection + recognition,
        returns results in the standard text+blocks format.
        """
        import cv2
        import numpy as np

        ocr = self._get_paddle_ocr()
        if ocr is None:
            return {"page": page_number, "text": "", "blocks": []}

        # Convert bytes to numpy array for OpenCV
        nparr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None:
            logger.warning("PaddleOCR: failed to decode image bytes")
            return {"page": page_number, "text": "", "blocks": []}

        try:
            # Run in thread pool to avoid blocking the event loop
            result = await asyncio.get_event_loop().run_in_executor(
                None, lambda: ocr.ocr(img, cls=True)
            )
        except Exception as e:
            logger.error(f"PaddleOCR failed: {e}")
            return {"page": page_number, "text": "", "blocks": []}

        if not result or not result[0]:
            return {"page": page_number, "text": "", "blocks": []}

        blocks = []
        text_parts = []

        for line in result[0]:
            bbox, (text, confidence) = line
            # bbox is [[x1,y1], [x2,y1], [x2,y2], [x1,y2]] in that order
            # x1,y1 = top-left, x2,y2 = bottom-right
            x_coords = [p[0] for p in bbox]
            y_coords = [p[1] for p in bbox]
            x_min = min(x_coords)
            x_max = max(x_coords)
            y_min = min(y_coords)
            y_max = max(y_coords)

            text = text.strip()
            if text:
                blocks.append({
                    "text": text,
                    "x": float(x_min),
                    "y": float(y_min),
                    "width": float(x_max - x_min),
                    "height": float(y_max - y_min),
                    "confidence": float(confidence),
                })
                text_parts.append(text)

        return {
            "page": page_number,
            "text": "\n".join(text_parts),
            "blocks": blocks,
        }

    async def _paddle_layout_analysis(
        self, image_bytes: bytes
    ) -> Optional[dict]:
        """Run PP-Structure layout analysis on an image.

        Returns structured document layout with tables, titles, text blocks
        and figures identified. Tables are returned as HTML.
        """
        import cv2
        import numpy as np

        engine = self._get_paddle_table_engine()
        if engine is None:
            return None

        nparr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None:
            return None

        try:
            result = await asyncio.get_event_loop().run_in_executor(
                None, lambda: engine(img)
            )
        except Exception as e:
            logger.error(f"PP-Structure layout analysis failed: {e}")
            return None

        elements = []
        full_text_parts = []

        for item in result:
            elem_type = item.get("type", "unknown")
            bbox = item.get("bbox", [])
            res = item.get("res", {})

            if elem_type == "table":
                html = res.get("html", "")
                elements.append({
                    "type": "table",
                    "html": html,
                    "bbox": bbox,
                })
                full_text_parts.append(f"[TABLE:] {html}")

            elif elem_type in ("text", "title"):
                text = ""
                # res may contain OCR results for this region
                if isinstance(res, list):
                    text_parts = []
                    for word_group in res:
                        if isinstance(word_group, list) and len(word_group) > 1:
                            text_parts.append(str(word_group[1][0]))
                        elif isinstance(word_group, dict) and "text" in word_group:
                            text_parts.append(word_group["text"])
                    text = " ".join(text_parts)
                elif isinstance(res, dict):
                    text = res.get("text", "")

                elements.append({
                    "type": elem_type,
                    "text": text,
                    "bbox": bbox,
                })
                if text.strip():
                    full_text_parts.append(text)

            elif elem_type == "figure":
                elements.append({
                    "type": "figure",
                    "bbox": bbox,
                })

        return {
            "elements": elements,
            "full_text": "\n\n".join(full_text_parts),
            "has_tables": any(e["type"] == "table" for e in elements),
            "element_count": len(elements),
        }

    async def _ocr_image_bytes(
        self,
        image_bytes: bytes,
        page_number: int,
        engine: str = "auto",
        language: str = "eng",
    ) -> dict:
        """Run OCR on a single page image.

        Engine selection:
        - 'auto':  Try AI vision → PaddleOCR → Tesseract
        - 'ai':    AI vision only
        - 'paddle': PaddleOCR only
        - 'tesseract': Tesseract only
        """
        # Explicit engine selection
        if engine == "ai":
            try:
                result = await self._ai_vision_ocr(image_bytes)
                if result and result.get("text", "").strip():
                    return {
                        "page": page_number,
                        "text": result["text"],
                        "blocks": self._simple_blocks_from_text(result["text"]),
                    }
            except Exception as e:
                logger.warning(f"AI vision OCR failed: {e}")
            return {"page": page_number, "text": "", "blocks": []}

        if engine == "paddle":
            return await self._paddle_ocr(image_bytes, page_number, language)

        if engine == "tesseract":
            return await self._tesseract_ocr(image_bytes, page_number, language)

        # Auto: try AI first, then Paddle, then Tesseract
        if engine in ("auto",):
            # 1. Try AI vision
            try:
                result = await self._ai_vision_ocr(image_bytes)
                if result and result.get("text", "").strip():
                    return {
                        "page": page_number,
                        "text": result["text"],
                        "blocks": self._simple_blocks_from_text(result["text"]),
                    }
            except Exception as e:
                logger.warning(f"AI vision OCR failed: {e}")

            # 2. Try PaddleOCR
            try:
                paddle_result = await self._paddle_ocr(image_bytes, page_number, language)
                if paddle_result and paddle_result.get("text", "").strip():
                    logger.info(f"PaddleOCR succeeded for page {page_number}")
                    return paddle_result
            except Exception as e:
                logger.warning(f"PaddleOCR failed: {e}")

            # 3. Fall back to Tesseract
            try:
                return await self._tesseract_ocr(image_bytes, page_number, language)
            except Exception as e:
                logger.error(f"Tesseract failed: {e}")

        return {
            "page": page_number,
            "text": "",
            "blocks": [],
        }

    async def _ai_vision_ocr(self, image_bytes: bytes) -> Optional[dict]:
        """Use OpenAI GPT-4o or Anthropic Claude vision for OCR."""
        from app.core.config import settings

        # Try OpenAI first
        if settings.OPENAI_API_KEY:
            try:
                return await self._openai_vision_ocr(image_bytes)
            except Exception as e:
                logger.warning(f"OpenAI vision OCR failed: {e}")

        # Try Anthropic
        if settings.ANTHROPIC_API_KEY:
            try:
                return await self._anthropic_vision_ocr(image_bytes)
            except Exception as e:
                logger.warning(f"Anthropic vision OCR failed: {e}")

        return None

    async def _openai_vision_ocr(self, image_bytes: bytes) -> dict:
        """Run OCR using OpenAI GPT-4o Vision."""
        import base64
        from openai import AsyncOpenAI

        from app.core.config import settings

        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        b64_image = base64.b64encode(image_bytes).decode("utf-8")

        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL or "gpt-4o",
            messages=[
                {"role": "system", "content": self.AI_OCR_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Extract all text from this document image. Return only valid JSON."},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{b64_image}",
                                "detail": "high",
                            },
                        },
                    ],
                },
            ],
            max_tokens=4096,
            temperature=0.1,
        )

        content = response.choices[0].message.content or ""
        import json
        import re

        json_match = re.search(r"\{.*\}", content, re.DOTALL)
        if json_match:
            try:
                parsed = json.loads(json_match.group(0))
                return {
                    "text": parsed.get("text", content),
                    "language": parsed.get("language", "eng"),
                    "confidence": parsed.get("confidence", "medium"),
                }
            except json.JSONDecodeError:
                pass

        return {"text": content, "language": "eng", "confidence": "medium"}

    async def _anthropic_vision_ocr(self, image_bytes: bytes) -> dict:
        """Run OCR using Anthropic Claude Vision."""
        import base64
        from anthropic import AsyncAnthropic

        from app.core.config import settings

        client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        b64_image = base64.b64encode(image_bytes).decode("utf-8")
        media_type = self._detect_image_mime(image_bytes)

        response = await client.messages.create(
            model=settings.ANTHROPIC_MODEL or "claude-3-5-sonnet-20240620",
            max_tokens=4096,
            temperature=0.1,
            system=self.AI_OCR_SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Extract all text from this document image. Return only valid JSON.",
                        },
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": media_type,
                                "data": b64_image,
                            },
                        },
                    ],
                }
            ],
        )

        content = ""
        for block in response.content:
            if hasattr(block, "text"):
                content += block.text

        import json
        import re

        json_match = re.search(r"\{.*\}", content, re.DOTALL)
        if json_match:
            try:
                parsed = json.loads(json_match.group(0))
                return {
                    "text": parsed.get("text", content),
                    "language": parsed.get("language", "eng"),
                    "confidence": parsed.get("confidence", "medium"),
                }
            except json.JSONDecodeError:
                pass

        return {"text": content, "language": "eng", "confidence": "medium"}

    async def _tesseract_ocr(
        self, image_bytes: bytes, page_number: int, language: str = "eng"
    ) -> dict:
        """Run OCR using Tesseract via pytesseract.

        Falls back gracefully if pytesseract or tesseract binary is not available.
        """
        try:
            from PIL import Image
            import pytesseract

            # Check if tesseract is available
            try:
                pytesseract.get_tesseract_version()
            except Exception:
                logger.warning("Tesseract not installed, returning empty result")
                return {
                    "page": page_number,
                    "text": "",
                    "blocks": [],
                }

            img = Image.open(io.BytesIO(image_bytes))

            # Get text with position data
            data = pytesseract.image_to_data(img, lang=language, output_type=pytesseract.Output.DICT)

            text = pytesseract.image_to_string(img, lang=language)
            lines = []

            # Build position-aware blocks
            current_line = ""
            current_conf = 0
            n_samples = 0

            for i in range(len(data["text"])):
                word = data["text"][i].strip()
                if word:
                    conf = int(data["conf"][i]) / 100.0 if data["conf"][i] != "-1" else 0
                    current_line += word + " "
                    current_conf += conf
                    n_samples += 1

                # New line indicator
                if data["line_num"][i] != data["line_num"][min(i + 1, len(data["text"]) - 1)] if i < len(data["text"]) - 1 else True:
                    if current_line.strip():
                        lines.append({
                            "text": current_line.strip(),
                            "x": float(data["left"][i]),
                            "y": float(data["top"][i]),
                            "width": float(data["width"][i]),
                            "height": float(data["height"][i]),
                            "confidence": round(current_conf / max(n_samples, 1), 2),
                        })
                    current_line = ""
                    current_conf = 0
                    n_samples = 0

            return {
                "page": page_number,
                "text": text.strip(),
                "blocks": lines,
            }
        except ImportError:
            logger.warning("pytesseract not installed. Install with: pip install pytesseract")
            return {
                "page": page_number,
                "text": "",
                "blocks": [],
            }

    def _detect_image_mime(self, image_bytes: bytes) -> str:
        """Detect MIME type from image bytes."""
        try:
            if image_bytes[:2] == b"\xff\xd8":
                return "image/jpeg"
            if image_bytes[:8] == b"\x89PNG\r\n\x1a\n":
                return "image/png"
            if image_bytes[:4] == b"MM\x00*" or image_bytes[:4] == b"II*\x00":
                return "image/tiff"
            if image_bytes[:6] in (b"GIF87a", b"GIF89a"):
                return "image/gif"
            if image_bytes[:4] == b"\x00\x00\x00\x0c" or image_bytes[:2] == b"\xff\xd8":
                return "image/jpeg"
            return "image/jpeg"
        except Exception:
            return "image/jpeg"

    async def _create_searchable_pdf(
        self, original_pdf: bytes, text_pages: list
    ) -> Optional[str]:
        """Create a searchable PDF by overlaying extracted text on original pages.

        This creates a new PDF with the original page images and invisible
        text layers for searchability.
        """
        try:
            import fitz

            doc = fitz.open(stream=original_pdf, filetype="pdf")
            output = fitz.open()

            for page_data in text_pages:
                page_num = page_data.get("page", 1) - 1
                if page_num < 0 or page_num >= doc.page_count:
                    continue

                # Get original page dimensions
                original_page = doc[page_num]
                rect = original_page.rect

                # Create a new page with same dimensions
                new_page = output.new_page(width=rect.width, height=rect.height)

                # Insert original page as image
                pix = original_page.get_pixmap(dpi=200)
                img_bytes = pix.tobytes("jpeg")
                new_page.insert_image(rect, stream=img_bytes)

                # Overlay invisible text blocks for searchability
                text = page_data.get("text", "")
                if text.strip():
                    # Add the text as invisible (transparent) on top of the image
                    new_page.insert_text(
                        fitz.Point(10, 30),
                        text,
                        fontsize=1,
                        color=(0, 0, 0, 0),  # Fully transparent
                        overlay=True,
                    )
                # An alternative - add text annotations at approximate positions
                for block in page_data.get("blocks", []):
                    if block.get("text", "").strip():
                        try:
                            # Create a small text annotation at the block position
                            annot_rect = fitz.Rect(
                                block.get("x", 10),
                                block.get("y", 10),
                                block.get("x", 10) + block.get("width", 100) + 10,
                                block.get("y", 10) + block.get("height", 16) + 5,
                            )
                            # Clamp to page dimensions
                            annot_rect.x0 = max(0, min(annot_rect.x0, rect.width - 10))
                            annot_rect.y0 = max(0, min(annot_rect.y0, rect.height - 10))
                            annot_rect.x1 = min(annot_rect.x1, rect.width)
                            annot_rect.y1 = min(annot_rect.y1, rect.height)

                            annot = new_page.add_freetext_annot(
                                annot_rect,
                                block["text"],
                                fontsize=8,
                                text_color=(1, 1, 1),
                                fill_color=(1, 1, 1, 0),
                                border_width=0,
                            )
                            annot.set_opacity(0.01)  # Nearly invisible but searchable
                        except Exception as block_err:
                            logger.warning(f"Could not add text block annotation: {block_err}")
                            continue

            doc.close()

            result_bytes = output.write(garbage=4, deflate=True)
            output.close()

            # Store the searchable PDF
            storage_path = f"ocr/{uuid.uuid4()}/searchable.pdf"
            storage_url = await storage.save(result_bytes, storage_path, "application/pdf")
            return to_http_url(storage_url)

        except Exception as e:
            logger.error(f"Searchable PDF creation failed: {e}")
            return None

    def _extract_text_blocks(self, page) -> list:
        """Extract text blocks with position data from a PyMuPDF page."""
        blocks = page.get_text("blocks")
        result = []
        for block in blocks:
            x0, y0, x1, y1, text = block[0], block[1], block[2], block[3], block[4]
            if text.strip():
                result.append({
                    "text": text.strip(),
                    "x": x0,
                    "y": y0,
                    "width": x1 - x0,
                    "height": y1 - y0,
                    "confidence": 1.0,
                })
        return result

    def _simple_blocks_from_text(self, text: str) -> list:
        """Create simple text blocks from extracted text when position data isn't available."""
        lines = text.strip().split("\n")
        blocks = []
        for i, line in enumerate(lines):
            if line.strip():
                blocks.append({
                    "text": line.strip(),
                    "x": 10,
                    "y": 10 + i * 16,
                    "width": 500,
                    "height": 14,
                    "confidence": 0.9,
                })
        return blocks


# Singleton
ocr_service = OCRService()
