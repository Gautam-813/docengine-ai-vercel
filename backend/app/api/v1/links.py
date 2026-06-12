"""
Link API - endpoints for PDF link operations.
"""

import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.auth import get_current_user
from app.core.storage import storage, generate_storage_path
from app.models.user import User
from app.models.document import Document
from app.services.link_service import link_service

logger = logging.getLogger(__name__)
router = APIRouter()


class DetectLinksRequest(BaseModel):
    document_id: str


class AddLinkRequest(BaseModel):
    document_id: str
    page_number: int
    x: float
    y: float
    width: float
    height: float
    link_type: str
    url: str
    title: str = ""


class UpdateLinkRequest(BaseModel):
    document_id: str
    page_number: int
    x: float
    y: float
    width: float
    height: float
    link_type: str
    url: str
    title: str = ""


class DeleteLinkRequest(BaseModel):
    document_id: str
    page_number: int
    x: float
    y: float


async def _get_document_content(document_id: str, user_id: str, db: AsyncSession):
    """Helper to get document content."""
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.user_id == user_id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    file_url = doc.current_file_url or doc.original_file_url
    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=404, detail="File not found in storage")

    return doc, content


@router.post("/detect")
async def detect_links(
    request: DetectLinksRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Detect all links in a PDF document."""
    doc, content = await _get_document_content(request.document_id, current_user.id, db)

    links = await link_service.detect_links(content)

    return {
        "document_id": request.document_id,
        "links": links["links"],
        "link_count": links["link_count"],
    }


@router.post("/add")
async def add_link(
    request: AddLinkRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Add a link to a PDF page."""
    doc, content = await _get_document_content(request.document_id, current_user.id, db)

    result = await link_service.add_link(
        content=content,
        page_number=request.page_number,
        x=request.x,
        y=request.y,
        width=request.width,
        height=request.height,
        link_type=request.link_type,
        url=request.url,
        title=request.title,
    )

    # Store result
    storage_path = generate_storage_path(
        str(current_user.id), f"{doc.filename}_linked.pdf"
    )
    file_url = await storage.save(
        result["pdf_bytes"], storage_path, "application/pdf"
    )

    doc.current_file_url = file_url
    await db.flush()

    return {
        "message": f"Added {request.link_type} link",
        "file_url": file_url,
    }


@router.post("/update")
async def update_link(
    request: UpdateLinkRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update an existing link."""
    doc, content = await _get_document_content(request.document_id, current_user.id, db)

    result = await link_service.update_link(
        content=content,
        page_number=request.page_number,
        x=request.x,
        y=request.y,
        width=request.width,
        height=request.height,
        link_type=request.link_type,
        url=request.url,
        title=request.title,
    )

    storage_path = generate_storage_path(
        str(current_user.id), f"{doc.filename}_linked.pdf"
    )
    file_url = await storage.save(
        result["pdf_bytes"], storage_path, "application/pdf"
    )

    doc.current_file_url = file_url
    await db.flush()

    return {
        "message": "Link updated",
        "file_url": file_url,
    }


@router.post("/delete")
async def delete_link(
    request: DeleteLinkRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a link at a specific position."""
    doc, content = await _get_document_content(request.document_id, current_user.id, db)

    result = await link_service.delete_link(
        content=content,
        page_number=request.page_number,
        x=request.x,
        y=request.y,
    )

    storage_path = generate_storage_path(
        str(current_user.id), f"{doc.filename}_unlinked.pdf"
    )
    file_url = await storage.save(
        result["pdf_bytes"], storage_path, "application/pdf"
    )

    doc.current_file_url = file_url
    await db.flush()

    return {
        "message": "Link deleted" if result["deleted"] else "No link found at position",
        "deleted": result["deleted"],
        "file_url": file_url,
    }
