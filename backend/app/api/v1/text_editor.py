"""
Text Editor API - endpoints for inline PDF text editing.

Provides:
- Text extraction with positions
- Text redaction and insertion
- Find and replace
- Whiteout
- Shape annotations
"""

import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.auth import get_current_user
from app.core.storage import storage
from app.models.user import User
from app.models.document import Document
from app.services.text_extraction_service import text_extraction_service
from app.services.text_editing_service import text_editing_service

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Request/Response Models ──────────────────────────────────────────────

class TextExtractRequest(BaseModel):
    document_id: str
    page_number: int | None = None


class TextEdit(BaseModel):
    type: str = Field(..., description="'redact' or 'insert'")
    page_number: int
    x: float | None = None
    y: float | None = None
    width: float | None = None
    height: float | None = None
    text: str | None = None
    font: str | None = "helv"
    size: float | None = 12
    color: str | None = "#000000"


class TextEditRequest(BaseModel):
    document_id: str
    edits: list[TextEdit]


class FindReplaceRequest(BaseModel):
    document_id: str
    find_text: str
    replace_text: str
    page_number: int | None = None
    case_sensitive: bool = True


class WhiteoutRequest(BaseModel):
    document_id: str
    page_number: int
    x: float
    y: float
    width: float
    height: float


class ShapeEdit(BaseModel):
    type: str
    pageNumber: int
    data: dict


class ShapeEditRequest(BaseModel):
    document_id: str
    shapes: list[ShapeEdit]


# ── Endpoints ────────────────────────────────────────────────────────────

@router.post("/extract-text")
async def extract_text(
    request: TextExtractRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Extract text with positions from a PDF document."""
    result = await db.execute(
        select(Document).where(
            Document.id == request.document_id,
            Document.user_id == current_user.id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    file_url = doc.current_file_url or doc.original_file_url
    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=404, detail="File not found in storage")

    text_data = await text_extraction_service.extract_text_blocks(
        content, request.page_number
    )

    return text_data


@router.post("/extract-words")
async def extract_words(
    request: TextExtractRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Extract individual words with positions from a specific page."""
    if not request.page_number:
        raise HTTPException(status_code=400, detail="page_number is required")

    result = await db.execute(
        select(Document).where(
            Document.id == request.document_id,
            Document.user_id == current_user.id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    file_url = doc.current_file_url or doc.original_file_url
    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=404, detail="File not found in storage")

    words = await text_extraction_service.extract_words(
        content, request.page_number
    )

    return {"words": words, "count": len(words)}


@router.post("/apply-edits")
async def apply_text_edits(
    request: TextEditRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Apply text edits (redact + insert) to a PDF."""
    result = await db.execute(
        select(Document).where(
            Document.id == request.document_id,
            Document.user_id == current_user.id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    file_url = doc.current_file_url or doc.original_file_url
    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=404, detail="File not found in storage")

    edits = [edit.model_dump() for edit in request.edits]

    edit_result = await text_editing_service.apply_text_edits(
        original_content=content,
        edits=edits,
        user_id=str(current_user.id),
        filename=doc.filename,
    )

    # Update document's current file URL
    doc.current_file_url = edit_result["file_url"]
    await db.flush()

    return {
        "message": f"Applied {edit_result['edits_applied']} edits",
        "file_url": edit_result["file_url"],
        "page_count": edit_result["page_count"],
        "file_size": edit_result["file_size"],
    }


@router.post("/find-replace")
async def find_and_replace(
    request: FindReplaceRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Find and replace text in a PDF."""
    result = await db.execute(
        select(Document).where(
            Document.id == request.document_id,
            Document.user_id == current_user.id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    file_url = doc.current_file_url or doc.original_file_url
    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=404, detail="File not found in storage")

    replace_result = await text_editing_service.find_and_replace(
        original_content=content,
        find_text=request.find_text,
        replace_text=request.replace_text,
        page_number=request.page_number,
        case_sensitive=request.case_sensitive,
    )

    # Store the result
    from app.core.storage import generate_storage_path
    storage_path = generate_storage_path(
        str(current_user.id), f"{doc.filename}_replaced.pdf"
    )
    file_url = await storage.save(
        replace_result["pdf_bytes"], storage_path, "application/pdf"
    )

    # Update document
    doc.current_file_url = file_url
    await db.flush()

    return {
        "replacements": replace_result["replacements"],
        "count": replace_result["count"],
        "file_url": file_url,
    }


@router.post("/whiteout")
async def whiteout_region(
    request: WhiteoutRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Cover a region with a white rectangle."""
    result = await db.execute(
        select(Document).where(
            Document.id == request.document_id,
            Document.user_id == current_user.id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    file_url = doc.current_file_url or doc.original_file_url
    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=404, detail="File not found in storage")

    whiteout_result = await text_editing_service.whiteout_region(
        original_content=content,
        page_number=request.page_number,
        x=request.x,
        y=request.y,
        width=request.width,
        height=request.height,
        user_id=str(current_user.id),
        filename=doc.filename,
    )

    doc.current_file_url = whiteout_result["file_url"]
    await db.flush()

    return {
        "message": "Whiteout applied",
        "file_url": whiteout_result["file_url"],
        "file_size": whiteout_result["file_size"],
    }


@router.post("/apply-shapes")
async def apply_shapes(
    request: ShapeEditRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Apply shape annotations to a PDF."""
    result = await db.execute(
        select(Document).where(
            Document.id == request.document_id,
            Document.user_id == current_user.id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    file_url = doc.current_file_url or doc.original_file_url
    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=404, detail="File not found in storage")

    shapes = [shape.model_dump() for shape in request.shapes]

    shape_result = await text_editing_service.apply_shape_edits(
        original_content=content,
        shapes=shapes,
        user_id=str(current_user.id),
        filename=doc.filename,
    )

    doc.current_file_url = shape_result["file_url"]
    await db.flush()

    return {
        "message": "Shapes applied",
        "file_url": shape_result["file_url"],
        "page_count": shape_result["page_count"],
        "file_size": shape_result["file_size"],
    }
