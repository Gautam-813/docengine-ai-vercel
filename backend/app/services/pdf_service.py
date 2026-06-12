"""
PDF Service - handles PDF parsing, analysis, and manipulation.

Uses PyMuPDF (fitz) for core PDF operations and Pillow for image conversions.
All operations return result bytes and metadata for storage via the storage service.
"""

import io
import logging
import asyncio
from pathlib import Path
from typing import Optional, List, Tuple
from datetime import datetime

logger = logging.getLogger(__name__)


class PDFServiceError(Exception):
    """Custom exception for PDF service errors."""
    pass


class PDFService:
    """Service for PDF operations using PyMuPDF and pdf-lib."""

    async def analyze(self, content: bytes, filename: str) -> dict:
        """Analyze PDF type and structure."""
        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")
            page_count = doc.page_count
            has_text = False
            total_chars = 0
            first_page_width = 0
            first_page_height = 0

            for page_num in range(min(page_count, 5)):
                page = doc[page_num]
                text = page.get_text().strip()
                total_chars += len(text)
                if page_num == 0:
                    rect = page.rect
                    first_page_width = rect.width
                    first_page_height = rect.height

            has_text = total_chars > 100
            doc.close()

            return {
                "page_count": page_count,
                "has_text": has_text,
                "width": first_page_width,
                "height": first_page_height,
                "total_chars": total_chars,
            }
        except Exception as e:
            logger.error(f"PDF analysis failed: {e}")
            raise PDFServiceError(f"Failed to analyze PDF: {str(e)}")

    async def extract_text(self, content: bytes) -> list:
        """Extract text with positions from PDF pages."""
        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")
            pages = []

            for page_num in range(doc.page_count):
                page = doc[page_num]
                blocks = page.get_text("blocks")
                page_blocks = []

                for block in blocks:
                    # block format: (x0, y0, x1, y1, text, block_no, block_type)
                    x0, y0, x1, y1, text = block[0], block[1], block[2], block[3], block[4]
                    if text.strip():
                        page_blocks.append({
                            "text": text.strip(),
                            "x": x0,
                            "y": y0,
                            "width": x1 - x0,
                            "height": y1 - y0,
                        })

                pages.append({
                    "page": page_num + 1,
                    "blocks": page_blocks,
                })

            doc.close()
            return pages
        except Exception as e:
            logger.error(f"Text extraction failed: {e}")
            raise PDFServiceError(f"Failed to extract text: {str(e)}")

    async def compress(self, content: bytes, quality: str = "medium") -> Tuple[bytes, dict]:
        """Compress PDF by reducing file size.

        Uses PyMuPDF's built-in optimization (garbage collection, deflate,
        and image downscaling) to reduce file size without duplicating content.

        Args:
            content: Raw PDF bytes
            quality: 'low', 'medium', or 'high'

        Returns:
            Tuple of (compressed_bytes, metadata_dict)
        """
        try:
            import fitz

            original_size = len(content)
            doc = fitz.open(stream=content, filetype="pdf")

            # Quality determines image scaling
            # PyMuPDF's save() handles garbage collection and compression
            quality_settings = {
                "low": {"garbage": 4, "deflate": True, "clean": True, "linear": False},
                "medium": {"garbage": 4, "deflate": True, "clean": True, "linear": False},
                "high": {"garbage": 3, "deflate": True, "clean": False, "linear": False},
            }
            settings = quality_settings.get(quality, quality_settings["medium"])

            # Scale down images for low/medium quality
            if quality in ("low", "medium"):
                scale_factor = 0.5 if quality == "low" else 0.75
                for page_num in range(doc.page_count):
                    page = doc[page_num]
                    for img_info in page.get_images(full=True):
                        try:
                            xref = img_info[0]
                            pix = fitz.Pixmap(doc, xref)
                            if pix.n < 5:  # Not CMYK
                                # Downscale the image
                                new_pix = fitz.Pixmap(
                                    fitz.csRGB,
                                    pix,
                                    None,
                                    scale_factor,
                                )
                                # Replace the image in the PDF
                                page.replace_image(
                                    xref,
                                    stream=new_pix.tobytes("jpeg", quality=85 if quality == "medium" else 65),
                                )
                                new_pix = None
                            pix = None
                        except Exception as img_err:
                            logger.warning(f"Could not compress image on page {page_num}: {img_err}")
                            continue

            result_bytes = doc.write(**settings)
            doc.close()

            compressed_size = len(result_bytes)
            ratio = (1 - compressed_size / original_size) * 100 if original_size > 0 else 0

            logger.info(f"PDF compressed: {original_size} -> {compressed_size} bytes ({ratio:.1f}% reduction)")

            return result_bytes, {
                "original_size": original_size,
                "compressed_size": compressed_size,
                "compression_ratio": round(ratio, 1),
            }
        except Exception as e:
            logger.error(f"PDF compression failed: {e}")
            raise PDFServiceError(f"Failed to compress PDF: {str(e)}")

    async def merge(self, documents: List[Tuple[bytes, str]]) -> Tuple[bytes, dict]:
        """Merge multiple PDFs into one.

        Args:
            documents: List of (pdf_bytes, filename) tuples

        Returns:
            Tuple of (merged_bytes, metadata_dict)
        """
        try:
            import fitz

            output = fitz.open()
            total_pages = 0
            source_files = []

            for content, filename in documents:
                try:
                    src = fitz.open(stream=content, filetype="pdf")
                    source_files.append(filename)
                    pages_in_doc = src.page_count
                    total_pages += pages_in_doc

                    output.insert_pdf(src)
                    src.close()
                except Exception as doc_err:
                    logger.warning(f"Failed to merge {filename}: {doc_err}")
                    raise PDFServiceError(f"Failed to process {filename}: {str(doc_err)}")

            result_bytes = output.write(garbage=4, deflate=True)
            output.close()

            logger.info(f"Merged {len(documents)} PDFs into {total_pages} pages")

            return result_bytes, {
                "page_count": total_pages,
                "source_count": len(documents),
                "sources": source_files,
            }
        except Exception as e:
            logger.error(f"PDF merge failed: {e}")
            raise PDFServiceError(f"Failed to merge PDFs: {str(e)}")

    async def split(self, content: bytes, pages: Optional[List[int]] = None) -> List[Tuple[bytes, dict]]:
        """Split PDF into separate documents.

        Args:
            content: Raw PDF bytes
            pages: Specific page ranges to extract. If None, splits every page individually.
                   Format: list of page numbers (1-indexed). Consecutive pages form a range.

        Returns:
            List of (pdf_bytes, metadata_dict) tuples, one per split document
        """
        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")
            total_pages = doc.page_count
            results = []

            if pages:
                # Extract specific pages (1-indexed, sorted)
                pages_sorted = sorted(set(p for p in pages if 1 <= p <= total_pages))
                if not pages_sorted:
                    raise PDFServiceError("No valid page numbers specified")

                # Group consecutive pages into ranges
                ranges = []
                current_range = [pages_sorted[0]]

                for p in pages_sorted[1:]:
                    if p == current_range[-1] + 1:
                        current_range.append(p)
                    else:
                        ranges.append(current_range)
                        current_range = [p]
                ranges.append(current_range)

                for page_range in ranges:
                    output = fitz.open()
                    for p in page_range:
                        output.insert_pdf(doc, from_page=p - 1, to_page=p - 1)

                    result_bytes = output.write(garbage=4, deflate=True)
                    page_label = f"pages_{page_range[0]}-{page_range[-1]}" if len(page_range) > 1 else f"page_{page_range[0]}"
                    results.append((
                        result_bytes,
                        {"page_range": f"{page_range[0]}-{page_range[-1]}", "page_count": len(page_range), "label": page_label},
                    ))
                    output.close()
            else:
                # Split every page individually
                for page_num in range(total_pages):
                    output = fitz.open()
                    output.insert_pdf(doc, from_page=page_num, to_page=page_num)

                    result_bytes = output.write(garbage=4, deflate=True)
                    results.append((
                        result_bytes,
                        {"page_range": f"{page_num + 1}", "page_count": 1, "label": f"page_{page_num + 1}"},
                    ))
                    output.close()

            doc.close()

            logger.info(f"Split PDF: {total_pages} pages into {len(results)} document(s)")

            return results
        except Exception as e:
            logger.error(f"PDF split failed: {e}")
            raise PDFServiceError(f"Failed to split PDF: {str(e)}")

    async def rotate(self, content: bytes, pages: List[int], rotation: int = 90) -> Tuple[bytes, dict]:
        """Rotate specific pages in a PDF.

        Args:
            content: Raw PDF bytes
            pages: List of page numbers to rotate (1-indexed)
            rotation: Rotation in degrees (90, 180, 270)

        Returns:
            Tuple of (rotated_bytes, metadata_dict)
        """
        try:
            import fitz

            # Normalize rotation
            rotation = rotation % 360
            if rotation not in (0, 90, 180, 270):
                raise PDFServiceError("Rotation must be 0, 90, 180, or 270 degrees")

            doc = fitz.open(stream=content, filetype="pdf")
            total_pages = doc.page_count
            rotated_count = 0

            # Empty page list defaults to ALL pages
            pages_to_rotate = list(range(1, total_pages + 1)) if not pages else pages

            for page_num in pages_to_rotate:
                if 1 <= page_num <= total_pages:
                    page = doc[page_num - 1]
                    current_rotation = page.rotation or 0
                    page.set_rotation((current_rotation + rotation) % 360)
                    rotated_count += 1

            if rotated_count == 0:
                raise PDFServiceError("No valid pages to rotate")

            result_bytes = doc.write(garbage=4, deflate=True)
            doc.close()

            logger.info(f"Rotated {rotated_count} pages by {rotation}°")

            return result_bytes, {
                "rotated_pages": rotated_count,
                "rotation_degrees": rotation,
                "total_pages": total_pages,
            }
        except Exception as e:
            logger.error(f"PDF rotation failed: {e}")
            raise PDFServiceError(f"Failed to rotate PDF: {str(e)}")

    async def delete_pages(self, content: bytes, pages: List[int]) -> Tuple[bytes, dict]:
        """Delete specific pages from a PDF.

        Args:
            content: Raw PDF bytes
            pages: List of page numbers to delete (1-indexed)

        Returns:
            Tuple of (result_bytes, metadata_dict)
        """
        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")
            total_pages = doc.page_count

            # Validate page numbers and sort in reverse order for deletion
            pages_to_delete = sorted(set(p for p in pages if 1 <= p <= total_pages), reverse=True)
            if not pages_to_delete:
                raise PDFServiceError("No valid page numbers specified")

            if len(pages_to_delete) >= total_pages:
                raise PDFServiceError("Cannot delete all pages")

            for page_num in pages_to_delete:
                doc.delete_page(page_num - 1)

            remaining_pages = doc.page_count
            result_bytes = doc.write(garbage=4, deflate=True)
            doc.close()

            logger.info(f"Deleted {len(pages_to_delete)} pages, {remaining_pages} remaining")

            return result_bytes, {
                "pages_deleted": len(pages_to_delete),
                "pages_remaining": remaining_pages,
                "original_pages": total_pages,
            }
        except Exception as e:
            logger.error(f"Page deletion failed: {e}")
            raise PDFServiceError(f"Failed to delete pages: {str(e)}")

    async def pdf_to_images(self, content: bytes, dpi: int = 200) -> List[Tuple[bytes, dict]]:
        """Convert PDF pages to JPEG images.

        Args:
            content: Raw PDF bytes
            dpi: Output image DPI

        Returns:
            List of (image_bytes, metadata_dict) tuples, one per page
        """
        try:
            from pdf2image import convert_from_bytes

            images = convert_from_bytes(content, dpi=dpi, fmt="jpeg")
            results = []

            for page_num, img in enumerate(images):
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=92)
                img_bytes = buf.getvalue()

                results.append((
                    img_bytes,
                    {
                        "page": page_num + 1,
                        "width": img.width,
                        "height": img.height,
                        "format": "jpeg",
                        "size": len(img_bytes),
                    },
                ))

            logger.info(f"Converted PDF to {len(results)} images")

            return results
        except Exception as e:
            logger.error(f"PDF to image conversion failed: {e}")
            raise PDFServiceError(f"Failed to convert PDF to images: {str(e)}")

    async def images_to_pdf(self, images: List[Tuple[bytes, str]]) -> Tuple[bytes, dict]:
        """Convert images to a PDF.

        Args:
            images: List of (image_bytes, filename) tuples

        Returns:
            Tuple of (pdf_bytes, metadata_dict)
        """
        try:
            from PIL import Image
            import fitz

            doc = fitz.open()
            page_count = 0

            for img_bytes, filename in images:
                try:
                    # Open image with Pillow to get dimensions
                    pil_img = Image.open(io.BytesIO(img_bytes))

                    # Convert RGBA to RGB if needed
                    if pil_img.mode == "RGBA":
                        background = Image.new("RGB", pil_img.size, (255, 255, 255))
                        background.paste(pil_img, mask=pil_img.split()[3])
                        pil_img = background
                    elif pil_img.mode != "RGB":
                        pil_img = pil_img.convert("RGB")

                    # Convert to bytes for insertion
                    img_buf = io.BytesIO()
                    pil_img.save(img_buf, format="JPEG", quality=95)
                    img_buf.seek(0)

                    # Create a PDF page from the image
                    rect = fitz.paper_rect("letter")
                    # Adjust rect to match image aspect ratio
                    img_aspect = pil_img.width / pil_img.height
                    page_aspect = rect.width / rect.height

                    if img_aspect > page_aspect:
                        # Image is wider - fit to width
                        new_height = rect.width / img_aspect
                        rect.y0 = (rect.height - new_height) / 2
                        rect.y1 = rect.y0 + new_height
                    else:
                        # Image is taller - fit to height
                        new_width = rect.height * img_aspect
                        rect.x0 = (rect.width - new_width) / 2
                        rect.x1 = rect.x0 + new_width

                    page = doc.new_page(width=rect.width, height=rect.height)
                    page.insert_image(rect, stream=img_buf.read())
                    page_count += 1

                except Exception as img_err:
                    logger.warning(f"Failed to process image {filename}: {img_err}")
                    continue

            if page_count == 0:
                raise PDFServiceError("No valid images to convert")

            result_bytes = doc.write(garbage=4, deflate=True)
            doc.close()

            logger.info(f"Converted {page_count} images to PDF")

            return result_bytes, {
                "page_count": page_count,
                "source_count": len(images),
            }
        except Exception as e:
            logger.error(f"Image to PDF conversion failed: {e}")
            raise PDFServiceError(f"Failed to convert images to PDF: {str(e)}")


# Singleton
pdf_service = PDFService()
