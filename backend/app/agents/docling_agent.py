"""
Docling Agent — IBM Research's document understanding library.

Converts PDFs, DOCX, PPTX, XLSX, images, HTML into:
- Markdown (clean, LLM-ready text with tables)
- JSON (lossless structured representation)
- HTML (with preserved layout)

Docling handles complex layouts, tables, formulas, and reading order
automatically.
"""

import os
import uuid
import shutil
import logging
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class DoclingAgent:
    """Wrapper around IBM's Docling document converter.

    Converts diverse document formats into Markdown, JSON, or HTML
    for downstream AI processing (RAG, summarization, etc.).
    """

    _converter_instance = None
    _docling_available = None
    _init_lock = asyncio.Lock()

    def _get_converter(self) -> Optional[any]:
        """Lazy-load and return the Docling DocumentConverter instance.

        Thread-safe via asyncio.Lock to prevent duplicate initialization
        on concurrent requests. Model files download on first invocation
        (~2GB on first run).
        """
        if self._docling_available is False:
            return None

        if self._converter_instance is not None:
            return self._converter_instance

        logger.info("Initializing Docling DocumentConverter (may download models on first run)...")
        try:
            from docling.document_converter import DocumentConverter
            self._converter_instance = DocumentConverter()
            self._docling_available = True
            logger.info("Docling initialized successfully")
            return self._converter_instance
        except ImportError as e:
            logger.warning(f"Docling not installed: {e}. Install with: pip install docling")
            self._docling_available = False
            return None
        except Exception as e:
            logger.warning(f"Docling initialization failed: {e}")
            self._docling_available = False
            return None

    async def _get_converter_async(self) -> Optional[any]:
        """Thread-safe async version of _get_converter().

        Uses asyncio.Lock to prevent duplicate initialization when
        called concurrently from thread pool workers.
        """
        async with self._init_lock:
            return self._get_converter()

    async def preload_models(self) -> None:
        """Pre-load Docling models at server startup.

        Runs in thread pool to avoid blocking the event loop.
        """
        logger.info("Pre-loading Docling models in background...")
        loop = asyncio.get_event_loop()
        try:
            await loop.run_in_executor(None, self._get_converter)
        except Exception as e:
            logger.warning(f"Docling preload failed: {e}")

    async def convert_to_markdown(
        self, content: bytes, filename: str
    ) -> Optional[dict]:
        """Convert a document to Markdown using Docling.

        Args:
            content: Raw document bytes (PDF, DOCX, PPTX, XLSX, image, etc.)
            filename: Original filename for format detection

        Returns:
            dict with markdown_text, metadata, page_count, or None if unavailable
        """
        converter = self._get_converter()
        if converter is None:
            return None

        # Save bytes to a temp file (Docling works with file paths)
        ext = Path(filename).suffix.lower()
        tmp_dir = os.path.join("/tmp", "docling", str(uuid.uuid4()))
        os.makedirs(tmp_dir, exist_ok=True)
        tmp_path = os.path.join(tmp_dir, f"input{ext}")

    # ── Temp file helpers ──────────────────────────────────────────────────
    def _make_temp_path(self, filename: str) -> tuple[str, str]:
        """Create a temporary directory and return (dir_path, file_path)."""
        ext = Path(filename).suffix.lower()
        tmp_dir = os.path.join("/tmp", "docling", str(uuid.uuid4()))
        os.makedirs(tmp_dir, exist_ok=True)
        tmp_path = os.path.join(tmp_dir, f"input{ext}")
        return tmp_dir, tmp_path

    def _cleanup_temp(self, tmp_dir: str) -> None:
        """Remove temporary directory and all contents."""
        try:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        except Exception:
            pass

    async def convert_to_markdown(
        self, content: bytes, filename: str
    ) -> Optional[dict]:
        """Convert a document to Markdown using Docling.

        Args:
            content: Raw document bytes (PDF, DOCX, PPTX, XLSX, image, etc.)
            filename: Original filename for format detection

        Returns:
            dict with markdown_text, metadata, page_count, or None if unavailable
        """
        converter = await self._get_converter_async()
        if converter is None:
            return None

        tmp_dir, tmp_path = self._make_temp_path(filename)

        try:
            with open(tmp_path, "wb") as f:
                f.write(content)

            # Run conversion in thread pool
            result = await asyncio.get_event_loop().run_in_executor(
                None, lambda: converter.convert(tmp_path)
            )

            # Export to Markdown
            markdown_text = result.document.export_to_markdown()

            # Extract metadata
            doc = result.document
            pages = 1
            try:
                pages = len(doc.pages)
            except (AttributeError, TypeError):
                pass

            return {
                "markdown": markdown_text,
                "page_count": pages,
                "filename": filename,
                "metadata": {
                    "title": getattr(doc, "title", None) or "",
                    "format": Path(filename).suffix.lower(),
                    "pages": pages,
                },
                "converted_at": datetime.utcnow().isoformat(),
            }

        except Exception as e:
            logger.error(f"Docling conversion to Markdown failed: {e}")
            return None
        finally:
            self._cleanup_temp(tmp_dir)

    async def convert_to_json(
        self, content: bytes, filename: str
    ) -> Optional[dict]:
        """Convert a document to structured JSON using Docling.

        Returns the full DoclingDocument as a serializable dict,
        preserving tables, layout, and reading order.
        """
        converter = await self._get_converter_async()
        if converter is None:
            return None

        tmp_dir, tmp_path = self._make_temp_path(filename)

        try:
            with open(tmp_path, "wb") as f:
                f.write(content)

            result = await asyncio.get_event_loop().run_in_executor(
                None, lambda: converter.convert(tmp_path)
            )

            # Export to JSON (lossless structured format)
            json_output = result.document.export_to_dict()

            # Also get Markdown for convenience
            markdown = result.document.export_to_markdown()

            return {
                "json": json_output,
                "markdown": markdown,
                "filename": filename,
                "converted_at": datetime.utcnow().isoformat(),
            }

        except Exception as e:
            logger.error(f"Docling conversion to JSON failed: {e}")
            return None
        finally:
            self._cleanup_temp(tmp_dir)

    async def convert_to_html(
        self, content: bytes, filename: str
    ) -> Optional[dict]:
        """Convert a document to HTML using Docling."""
        converter = await self._get_converter_async()
        if converter is None:
            return None

        tmp_dir, tmp_path = self._make_temp_path(filename)

        try:
            with open(tmp_path, "wb") as f:
                f.write(content)

            result = await asyncio.get_event_loop().run_in_executor(
                None, lambda: converter.convert(tmp_path)
            )

            html_output = result.document.export_to_html()

            return {
                "html": html_output,
                "filename": filename,
                "converted_at": datetime.utcnow().isoformat(),
            }

        except Exception as e:
            logger.error(f"Docling conversion to HTML failed: {e}")
            return None
        finally:
            self._cleanup_temp(tmp_dir)


# Singleton
docling_agent = DoclingAgent()
