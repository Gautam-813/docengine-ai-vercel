"""
Layout Analysis API — PP-Structure document layout parsing.

Provides endpoints for:
- Analyzing document layout (tables, titles, text blocks, figures)
- Table extraction as HTML/Markdown
"""

import io
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.auth import get_current_user_optional
from app.core.storage import storage
from app.models.user import User
from app.models.document import Document, DocumentStatus
from app.schemas.layout import (
    LayoutAnalysisRequest,
    LayoutAnalysisResponse,
    LayoutElement,
)
from app.services.ocr_service import ocr_service

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/analyze", response_model=LayoutAnalysisResponse)
async def analyze_layout(
    request: LayoutAnalysisRequest,
    current_user: User = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    """Analyze a document page's layout structure using PP-Structure.

    Detects tables, titles, text blocks, and figures within the page.
    Tables are returned as HTML for further processing.
    """
    # Fetch the document
    result = await db.execute(
        select(Document).where(Document.id == request.document_id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if doc.document_status != DocumentStatus.READY:
        raise HTTPException(
            status_code=400,
            detail=f"Document is not ready (status: {doc.document_status.value})",
        )

    # Get document content
    file_url = doc.current_file_url or doc.original_file_url
    if not file_url:
        raise HTTPException(status_code=400, detail="No file available for this document")

    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=500, detail="Failed to read document file")

    # Handle PDFs - extract the requested page as an image
    ext = doc.filename.lower().split(".")[-1] if "." in doc.filename else ""
    image_bytes = content

    if ext == "pdf":
        try:
            import fitz
            pdf_doc = fitz.open(stream=content, filetype="pdf")
            page_num = min(request.page - 1, pdf_doc.page_count - 1)
            page = pdf_doc[page_num]
            pix = page.get_pixmap(dpi=300)
            img_bytes = pix.tobytes("jpeg")
            pdf_doc.close()
            image_bytes = img_bytes
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to extract PDF page as image: {e}")

    # Run PP-Structure layout analysis
    try:
        layout_result = await ocr_service._paddle_layout_analysis(image_bytes)
    except Exception as e:
        logger.error(f"Layout analysis failed: {e}")
        raise HTTPException(status_code=500, detail=f"Layout analysis failed: {e}")

    if layout_result is None:
        return LayoutAnalysisResponse(
            document_id=str(doc.id),
            page=request.page,
            elements=[],
            full_text="",
            has_tables=False,
            element_count=0,
            engine_used="pp_structure",
            message="PP-Structure is not available. Install paddleocr to use this feature.",
        )

    elements = []
    for elem in layout_result.get("elements", []):
        elements.append(LayoutElement(
            type=elem.get("type", "unknown"),
            text=elem.get("text", ""),
            html=elem.get("html", ""),
            bbox=elem.get("bbox", []),
        ))

    return LayoutAnalysisResponse(
        document_id=str(doc.id),
        page=request.page,
        elements=elements,
        full_text=layout_result.get("full_text", ""),
        has_tables=layout_result.get("has_tables", False),
        element_count=layout_result.get("element_count", 0),
        engine_used="pp_structure",
        message=f"Found {layout_result.get('element_count', 0)} layout element(s)",
    )


@router.post("/table-to-markdown")
async def table_to_markdown(
    request: LayoutAnalysisRequest,
    current_user: User = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    """Analyze layout and convert any detected tables to Markdown format.

    First runs PP-Structure layout analysis, then converts any HTML
    tables to Markdown for easy embedding in text documents.
    """
    # Reuse the analyze endpoint logic
    result = await analyze_layout(request, current_user, db)

    tables = []
    for elem in result.elements:
        if elem.type == "table" and elem.html:
            try:
                import pandas as pd
                from io import StringIO

                dfs = pd.read_html(StringIO(elem.html))
                for df in dfs:
                    markdown = df.to_markdown(index=False)
                    tables.append({
                        "html": elem.html,
                        "markdown": markdown,
                        "bbox": elem.bbox,
                    })
            except Exception as e:
                logger.warning(f"Table-to-Markdown conversion failed: {e}")
                # Fall back to raw HTML
                tables.append({
                    "html": elem.html,
                    "markdown": elem.html,
                    "bbox": elem.bbox,
                })

    return {
        "document_id": result.document_id,
        "page": request.page,
        "full_text": result.full_text,
        "has_tables": result.has_tables,
        "tables": tables,
        "table_count": len(tables),
        "message": f"Found {len(tables)} table(s) in layout",
    }
