"""
Link Service - add, edit, and detect links in PDFs.

Supports:
- Web URL links
- Email links
- Phone links
- Internal page links (go to page)
"""

import logging
from typing import Optional

logger = logging.getLogger(__name__)


class LinkService:
    """Service for PDF link operations."""

    async def detect_links(self, content: bytes) -> dict:
        """Detect all links/annotations in a PDF.

        Returns:
            dict with links list and metadata
        """
        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")
            links = []

            for page_num in range(doc.page_count):
                page = doc[page_num]
                annotations = page.annots()

                if annotations:
                    for annot in annotations:
                        link = self._parse_annotation(annot, page_num + 1)
                        if link:
                            links.append(link)

                # Also check for link annotations via get_links()
                page_links = page.get_links()
                for pl in page_links:
                    link = self._parse_page_link(pl, page_num + 1)
                    if link:
                        links.append(link)

            doc.close()

            return {
                "links": links,
                "link_count": len(links),
            }

        except Exception as e:
            logger.error(f"Link detection failed: {e}")
            return {"links": [], "link_count": 0}

    def _parse_annotation(self, annot, page_number: int) -> Optional[dict]:
        """Parse a PyMuPDF annotation into a link dict."""
        try:
            annot_type = annot.type
            if annot_type.get("name") != "Link":
                return None

            rect = annot.rect
            info = annot.info

            # Get the link URI
            uri = info.get("uri", "")

            # Determine link type
            link_type = "web"
            if uri.startswith("mailto:"):
                link_type = "email"
                uri = uri.replace("mailto:", "")
            elif uri.startswith("tel:"):
                link_type = "phone"
                uri = uri.replace("tel:", "")
            elif uri.startswith("#"):
                link_type = "page"
                uri = uri.replace("#", "")

            return {
                "link_id": f"link_{page_number}_{rect.x0:.0f}_{rect.y0:.0f}",
                "type": link_type,
                "url": uri,
                "page_number": page_number,
                "x": rect.x0,
                "y": rect.y0,
                "width": rect.width,
                "height": rect.height,
                "title": info.get("title", ""),
            }

        except Exception as e:
            logger.warning(f"Failed to parse annotation: {e}")
            return None

    def _parse_page_link(self, pl: dict, page_number: int) -> Optional[dict]:
        """Parse a page.get_links() entry."""
        try:
            from fitz import Rect

            # Skip if already captured via annotations
            uri = pl.get("uri", "")
            if not uri and "dest" not in pl:
                return None

            # Get rectangle
            rect_data = pl.get("from", pl.get("rect", None))
            if not rect_data:
                return None

            if isinstance(rect_data, (list, tuple)) and len(rect_data) == 4:
                x, y, x2, y2 = rect_data
            else:
                return None

            width = x2 - x
            height = y2 - y

            if width <= 0 or height <= 0:
                return None

            link_type = "web"
            target = uri
            if uri.startswith("mailto:"):
                link_type = "email"
                target = uri.replace("mailto:", "")
            elif uri.startswith("tel:"):
                link_type = "phone"
                target = uri.replace("tel:", "")
            elif "page" in pl.get("kind", ""):
                link_type = "page"
                target = str(pl.get("page", ""))

            return {
                "link_id": f"link_{page_number}_{x:.0f}_{y:.0f}",
                "type": link_type,
                "url": target,
                "page_number": page_number,
                "x": x,
                "y": y,
                "width": width,
                "height": height,
                "title": "",
            }

        except Exception:
            return None

    async def add_link(
        self,
        content: bytes,
        page_number: int,
        x: float,
        y: float,
        width: float,
        height: float,
        link_type: str,
        url: str,
        title: str = "",
    ) -> dict:
        """Add a link annotation to a PDF page."""
        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")

            if page_number < 1 or page_number > doc.page_count:
                doc.close()
                raise ValueError("Invalid page number")

            page = doc[page_number - 1]
            rect = fitz.Rect(x, y, x + width, y + height)

            # Build URI based on type
            uri = url
            if link_type == "email":
                uri = f"mailto:{url}"
            elif link_type == "phone":
                uri = f"tel:{url}"
            elif link_type == "page":
                uri = f"#{url}"

            # Create link annotation
            link_data = {
                "kind": fitz.LINK_URI,
                "uri": uri,
                "from": rect,
            }

            if title:
                link_data["title"] = title

            page.insert_link(link_data)

            result_bytes = doc.write(garbage=4, deflate=True)
            doc.close()

            return {
                "success": True,
                "link_type": link_type,
                "url": url,
                "pdf_bytes": result_bytes,
            }

        except Exception as e:
            logger.error(f"Add link failed: {e}")
            raise

    async def update_link(
        self,
        content: bytes,
        page_number: int,
        x: float,
        y: float,
        width: float,
        height: float,
        link_type: str,
        url: str,
        title: str = "",
    ) -> dict:
        """Update an existing link (delete old, add new)."""
        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")

            if page_number < 1 or page_number > doc.page_count:
                doc.close()
                raise ValueError("Invalid page number")

            page = doc[page_number - 1]
            rect = fitz.Rect(x, y, x + width, y + height)

            # Find and delete existing link at this position
            annotations = page.annots()
            if annotations:
                for annot in annotations:
                    if annot.type.get("name") == "Link":
                        if annot.rect.intersects(rect):
                            page.delete_annot(annot)

            # Build URI based on type
            uri = url
            if link_type == "email":
                uri = f"mailto:{url}"
            elif link_type == "phone":
                uri = f"tel:{url}"
            elif link_type == "page":
                uri = f"#{url}"

            # Insert new link
            link_data = {
                "kind": fitz.LINK_URI,
                "uri": uri,
                "from": rect,
            }

            if title:
                link_data["title"] = title

            page.insert_link(link_data)

            result_bytes = doc.write(garbage=4, deflate=True)
            doc.close()

            return {
                "success": True,
                "link_type": link_type,
                "url": url,
                "pdf_bytes": result_bytes,
            }

        except Exception as e:
            logger.error(f"Update link failed: {e}")
            raise

    async def delete_link(
        self,
        content: bytes,
        page_number: int,
        x: float,
        y: float,
    ) -> dict:
        """Delete a link at a specific position."""
        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")

            if page_number < 1 or page_number > doc.page_count:
                doc.close()
                raise ValueError("Invalid page number")

            page = doc[page_number - 1]
            deleted = False

            # Find and delete link at this position
            annotations = page.annots()
            if annotations:
                for annot in annotations:
                    if annot.type.get("name") == "Link":
                        if annot.rect.contains(fitz.Point(x, y)):
                            page.delete_annot(annot)
                            deleted = True
                            break

            result_bytes = doc.write(garbage=4, deflate=True)
            doc.close()

            return {
                "success": deleted,
                "deleted": deleted,
                "pdf_bytes": result_bytes,
            }

        except Exception as e:
            logger.error(f"Delete link failed: {e}")
            raise


# Singleton
link_service = LinkService()
