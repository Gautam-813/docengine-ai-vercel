"""
Document processing service.

Handles:
- Document type detection (digital PDF, scanned PDF, handwritten, image)
- Metadata extraction (page count, dimensions, text presence)
- Thumbnail generation for UI previews
- File validation
"""

import io
import logging
from pathlib import Path
from typing import Optional, Tuple

from app.core.storage import storage, generate_thumbnail_path

logger = logging.getLogger(__name__)

# Supported file types and their MIME mappings
SUPPORTED_EXTENSIONS = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".tiff": "image/tiff",
    ".tif": "image/tiff",
}

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB


class DocumentType(str):
    DIGITAL = "digital"
    SCANNED = "scanned"
    HANDWRITTEN = "handwritten"
    IMAGE = "image"


class DocumentAnalysisResult:
    def __init__(
        self,
        document_type: str,
        page_count: int,
        width: float = 0,
        height: float = 0,
        has_text: bool = False,
        file_size: int = 0,
    ):
        self.document_type = document_type
        self.page_count = page_count
        self.width = width
        self.height = height
        self.has_text = has_text
        self.file_size = file_size

    def to_dict(self) -> dict:
        return {
            "type": self.document_type,
            "pages": self.page_count,
            "width": self.width,
            "height": self.height,
            "has_text": self.has_text,
            "file_size": self.file_size,
        }


def validate_file(filename: str, content: bytes) -> Tuple[bool, str]:
    """Validate file extension, size, and content."""
    ext = Path(filename).suffix.lower()

    if ext not in SUPPORTED_EXTENSIONS:
        return False, f"Unsupported file type: {ext}. Supported: {', '.join(SUPPORTED_EXTENSIONS.keys())}"

    if len(content) > MAX_FILE_SIZE:
        max_mb = MAX_FILE_SIZE // (1024 * 1024)
        return False, f"File too large. Maximum size: {max_mb}MB"

    # Validate content matches extension
    if ext == ".pdf" and not content.startswith(b"%PDF"):
        return False, "Invalid PDF file"

    if ext in (".jpg", ".jpeg") and not content.startswith(b"\xff\xd8"):
        return False, "Invalid JPEG file"

    if ext == ".png" and not content.startswith(b"\x89PNG"):
        return False, "Invalid PNG file"

    return True, ""


async def analyze_document(content: bytes, filename: str) -> DocumentAnalysisResult:
    """Analyze document to determine type and extract metadata."""
    ext = Path(filename).suffix.lower()
    file_size = len(content)

    if ext == ".pdf":
        return await _analyze_pdf(content, file_size)
    else:
        return await _analyze_image(content, file_size)


async def _analyze_pdf(content: bytes, file_size: int) -> DocumentAnalysisResult:
    """Analyze a PDF document."""
    try:
        import fitz  # PyMuPDF

        doc = fitz.open(stream=content, filetype="pdf")
        page_count = doc.page_count

        # Get first page dimensions
        first_page = doc[0]
        rect = first_page.rect
        width = rect.width
        height = rect.height

        # Check if PDF has extractable text (digital) or is image-only (scanned)
        text_pages = 0
        for page_num in range(min(page_count, 5)):  # Check first 5 pages
            page = doc[page_num]
            text = page.get_text().strip()
            if len(text) > 20:  # Meaningful text exists
                text_pages += 1

        doc.close()

        # Determine document type
        has_text = text_pages > 0
        if has_text and text_pages >= min(page_count, 5) * 0.5:
            doc_type = DocumentType.DIGITAL
        else:
            doc_type = DocumentType.SCANNED

        return DocumentAnalysisResult(
            document_type=doc_type,
            page_count=page_count,
            width=width,
            height=height,
            has_text=has_text,
            file_size=file_size,
        )
    except Exception as e:
        logger.error(f"Error analyzing PDF: {e}")
        return DocumentAnalysisResult(
            document_type=DocumentType.SCANNED,
            page_count=1,
            file_size=file_size,
        )


async def _analyze_image(content: bytes, file_size: int) -> DocumentAnalysisResult:
    """Analyze an image document (will be treated as scanned)."""
    try:
        from PIL import Image

        img = Image.open(io.BytesIO(content))
        width, height = img.size

        return DocumentAnalysisResult(
            document_type=DocumentType.IMAGE,
            page_count=1,
            width=width,
            height=height,
            has_text=False,
            file_size=file_size,
        )
    except Exception as e:
        logger.error(f"Error analyzing image: {e}")
        return DocumentAnalysisResult(
            document_type=DocumentType.IMAGE,
            page_count=1,
            file_size=file_size,
        )


async def generate_thumbnail(content: bytes, document_id: str, page_num: int = 0) -> Optional[str]:
    """Generate a page thumbnail and store it. Returns the thumbnail URL."""
    try:
        # Use pdf2image for PDF, Pillow for images
        from PIL import Image

        # Check if PDF
        if content.startswith(b"%PDF"):
            try:
                from pdf2image import convert_from_bytes

                images = convert_from_bytes(
                    content,
                    first_page=page_num + 1,
                    last_page=page_num + 1,
                    size=(400, 600),
                    fmt="jpeg",
                )
                if not images:
                    return None
                img = images[0]
            except Exception:
                # Fallback: create a placeholder
                return None
        else:
            img = Image.open(io.BytesIO(content))
            img.thumbnail((400, 600))

        # Convert to JPEG bytes
        thumb_buffer = io.BytesIO()
        img.save(thumb_buffer, format="JPEG", quality=85)
        thumb_bytes = thumb_buffer.getvalue()

        # Store thumbnail
        thumb_path = generate_thumbnail_path(document_id, page_num)
        thumb_url = await storage.save(thumb_bytes, thumb_path, "image/jpeg")
        return thumb_url

    except Exception as e:
        logger.warning(f"Could not generate thumbnail: {e}")
        return None


async def get_page_count(content: bytes, filename: str) -> int:
    """Get the number of pages in a document."""
    ext = Path(filename).suffix.lower()

    if ext == ".pdf":
        try:
            import fitz
            doc = fitz.open(stream=content, filetype="pdf")
            count = doc.page_count
            doc.close()
            return count
        except Exception:
            return 1
    else:
        return 1
