"""
Form Field API - endpoints for PDF form field operations.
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
from app.services.form_field_service import form_field_service

logger = logging.getLogger(__name__)
router = APIRouter()


class DetectFieldsRequest(BaseModel):
    document_id: str


class CreateFieldRequest(BaseModel):
    document_id: str
    page_number: int
    field_type: str
    field_name: str
    x: float
    y: float
    width: float
    height: float
    options: list[str] | None = None


class FillFieldsRequest(BaseModel):
    document_id: str
    field_values: dict[str, str]


@router.post("/detect")
async def detect_form_fields(
    request: DetectFieldsRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Detect all form fields in a PDF document."""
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

    fields = await form_field_service.detect_form_fields(content)

    return {
        "document_id": request.document_id,
        "fields": fields["fields"],
        "field_count": fields["field_count"],
        "is_form": fields["is_form"],
    }


@router.post("/create")
async def create_form_field(
    request: CreateFieldRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new form field in the PDF."""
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

    field_result = await form_field_service.create_form_field(
        content=content,
        page_number=request.page_number,
        field_type=request.field_type,
        field_name=request.field_name,
        x=request.x,
        y=request.y,
        width=request.width,
        height=request.height,
        options=request.options,
    )

    # Store result
    storage_path = generate_storage_path(
        str(current_user.id), f"{doc.filename}_form.pdf"
    )
    file_url = await storage.save(
        field_result["pdf_bytes"], storage_path, "application/pdf"
    )

    # Update document
    doc.current_file_url = file_url
    await db.flush()

    return {
        "message": f"Created {request.field_type} field '{request.field_name}'",
        "file_url": file_url,
    }


@router.post("/fill")
async def fill_form_fields(
    request: FillFieldsRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Fill form fields with values."""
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

    fill_result = await form_field_service.fill_form_fields(
        content=content,
        field_values=request.field_values,
    )

    # Store result
    storage_path = generate_storage_path(
        str(current_user.id), f"{doc.filename}_filled.pdf"
    )
    file_url = await storage.save(
        fill_result["pdf_bytes"], storage_path, "application/pdf"
    )

    # Update document
    doc.current_file_url = file_url
    await db.flush()

    return {
        "message": f"Filled {fill_result['filled_count']} fields",
        "file_url": file_url,
        "filled_count": fill_result["filled_count"],
        "total_fields": fill_result["total_fields"],
    }
