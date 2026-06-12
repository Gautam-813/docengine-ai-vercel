"""
Docling API — IBM Watson Docling document conversion.

Converts PDFs, DOCX, PPTX, XLSX, images, HTML into:
- Markdown (clean, LLM-ready)
- JSON (lossless structured)
- HTML (preserved layout)
"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.auth import get_current_user_optional
from app.core.storage import storage
from app.models.user import User
from app.models.document import Document, DocumentStatus
from app.schemas.docling import (
    DoclingConvertRequest,
    DoclingMarkdownResponse,
    DoclingJsonResponse,
    DoclingHtmlResponse,
    DoclingMetadata,
)
from app.agents.docling_agent import docling_agent

logger = logging.getLogger(__name__)
router = APIRouter()


async def _get_document_content(document_id: str, db: AsyncSession) -> tuple[Document, bytes]:
    """Shared helper: fetch document and its content from storage."""
    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if doc.document_status != DocumentStatus.READY:
        raise HTTPException(
            status_code=400,
            detail=f"Document is not ready (status: {doc.document_status.value})",
        )

    file_url = doc.current_file_url or doc.original_file_url
    if not file_url:
        raise HTTPException(status_code=400, detail="No file available for this document")

    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=500, detail="Failed to read document file")

    return doc, content


@router.post("/convert", response_model=DoclingMarkdownResponse)
async def convert_document(
    request: DoclingConvertRequest,
    current_user: User = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    """Convert a document to Markdown using IBM Docling.

    Supports: PDF, DOCX, PPTX, XLSX, Images (PNG/JPG/TIFF), HTML
    Outputs clean Markdown with preserved tables, lists, and structure.
    Perfect for LLM/RAG ingestion pipelines.
    """
    doc, content = await _get_document_content(request.document_id, db)

    # Check if Docling is available
    if docling_agent._docling_available is False:
        return DoclingMarkdownResponse(
            document_id=str(doc.id),
            markdown="",
            filename=doc.filename,
            message="Docling is not available. Install with: pip install docling",
        )

    md_result = await docling_agent.convert_to_markdown(content, doc.filename)
    if md_result is None:
        raise HTTPException(status_code=500, detail="Docling conversion failed")

    metadata = DoclingMetadata(
        title=md_result.get("metadata", {}).get("title", ""),
        format=md_result.get("metadata", {}).get("format", ""),
        pages=md_result.get("page_count", 0),
    )

    return DoclingMarkdownResponse(
        document_id=str(doc.id),
        markdown=md_result.get("markdown", ""),
        page_count=md_result.get("page_count", 0),
        filename=doc.filename,
        metadata=metadata,
        message=f"Document converted to Markdown using Docling ({md_result.get('page_count', 0)} pages)",
    )


@router.post("/convert-to-json", response_model=DoclingJsonResponse)
async def convert_document_to_json(
    request: DoclingConvertRequest,
    current_user: User = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    """Convert a document to structured JSON using Docling.

    Preserves tables, layout, reading order, and all document structure
    in a lossless JSON format. Also returns Markdown for convenience.
    """
    doc, content = await _get_document_content(request.document_id, db)

    if docling_agent._docling_available is False:
        return DoclingJsonResponse(
            document_id=str(doc.id),
            json={},
            filename=doc.filename,
            message="Docling is not available. Install with: pip install docling",
        )

    json_result = await docling_agent.convert_to_json(content, doc.filename)
    if json_result is None:
        raise HTTPException(status_code=500, detail="Docling JSON conversion failed")

    return DoclingJsonResponse(
        document_id=str(doc.id),
        json=json_result.get("json", {}),
        markdown=json_result.get("markdown", ""),
        filename=doc.filename,
        message="Document converted to JSON successfully",
    )


@router.post("/convert-to-html", response_model=DoclingHtmlResponse)
async def convert_document_to_html(
    request: DoclingConvertRequest,
    current_user: User = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    """Convert a document to HTML using Docling.

    Preserves document layout, tables, images, and structure in HTML format.
    """
    doc, content = await _get_document_content(request.document_id, db)

    if docling_agent._docling_available is False:
        return DoclingHtmlResponse(
            document_id=str(doc.id),
            html="",
            filename=doc.filename,
            message="Docling is not available. Install with: pip install docling",
        )

    html_result = await docling_agent.convert_to_html(content, doc.filename)
    if html_result is None:
        raise HTTPException(status_code=500, detail="Docling HTML conversion failed")

    return DoclingHtmlResponse(
        document_id=str(doc.id),
        html=html_result.get("html", ""),
        filename=doc.filename,
        message="Document converted to HTML successfully",
    )
