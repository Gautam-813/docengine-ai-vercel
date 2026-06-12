import logging
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.auth import get_current_user
from app.core.storage import storage, to_http_url, generate_storage_path
from app.models.user import User
from app.models.document import Document, DocumentStatus
from app.models.user_profile import UserProfile
from app.schemas.forms import (
    FormDetectRequest,
    FormDetectResponse,
    FormFillRequest,
    FormFillResponse,
    FormField,
)
from app.services.form_service import form_service, FormServiceError
from app.agents.form_agent import form_agent

logger = logging.getLogger(__name__)
router = APIRouter()


async def _get_document(document_id: str, current_user: User, db: AsyncSession) -> Document:
    """Fetch and validate a document belongs to the current user."""
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.user_id == current_user.id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.document_status != DocumentStatus.READY:
        raise HTTPException(
            status_code=400,
            detail=f"Document is not ready (status: {doc.document_status.value})",
        )
    return doc


@router.post("/detect", response_model=FormDetectResponse)
async def detect_form_fields(
    request: FormDetectRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Detect form fields in a document."""
    doc = await _get_document(request.document_id, current_user, db)

    file_url = doc.current_file_url or doc.original_file_url
    if not file_url:
        raise HTTPException(status_code=400, detail="No file available")

    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=500, detail="Failed to read document file")

    try:
        result = await form_service.detect_fields(content, doc.filename)
    except FormServiceError as e:
        raise HTTPException(status_code=500, detail=str(e))

    fields = [FormField(**f) for f in result.get("fields", [])]
    is_form = result.get("is_form", False)

    return FormDetectResponse(
        document_id=str(doc.id),
        fields=fields,
        field_count=result.get("field_count", 0),
        is_form=is_form,
        detected_by=result.get("detected_by", ""),
    )


@router.post("/fill", response_model=FormFillResponse)
async def auto_fill_form(
    request: FormFillRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Auto-fill form fields with profile data or manual values."""
    doc = await _get_document(request.document_id, current_user, db)

    file_url = doc.current_file_url or doc.original_file_url
    if not file_url:
        raise HTTPException(status_code=400, detail="No file available")

    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=500, detail="Failed to read document file")

    # Build field values from profile or manual input
    field_values = dict(request.field_values)

    # If a profile is specified, merge its data
    if request.profile_id:
        profile_result = await db.execute(
            select(UserProfile).where(
                UserProfile.id == request.profile_id,
                UserProfile.user_id == current_user.id,
            )
        )
        profile = profile_result.scalar_one_or_none()
        if not profile:
            raise HTTPException(status_code=404, detail="Profile not found")

        profile_data = profile.profile_data or {}
        field_values.update(profile_data)

    # Detect fields first
    try:
        fields_result = await form_service.detect_fields(content, doc.filename)
        fields = fields_result.get("fields", [])
    except FormServiceError as e:
        raise HTTPException(status_code=500, detail=str(e))

    if not fields:
        raise HTTPException(status_code=400, detail="No form fields detected in this document")

    # Fill the form
    try:
        result_bytes = await form_service.auto_fill(
            content=content,
            filename=doc.filename,
            field_values=field_values,
            fields=fields,
        )
    except FormServiceError as e:
        raise HTTPException(status_code=500, detail=str(e))

    if result_bytes is None:
        raise HTTPException(status_code=400, detail="No fields could be filled. Check field name mappings.")

    # Save the filled document
    storage_path = generate_storage_path(str(current_user.id), f"filled_{doc.filename}")
    storage_url = await storage.save(result_bytes, storage_path, "application/pdf")
    http_url = to_http_url(storage_url)

    filled_count = sum(1 for k in field_values if any(
        f.get("name") == k or f.get("label") == k or f.get("id") == k
        for f in fields
    ))

    return FormFillResponse(
        success=True,
        filled_count=filled_count,
        total_fields=len(fields),
        download_url=http_url,
        message=f"Filled {filled_count} of {len(fields)} field(s)",
    )


@router.post("/suggest-mapping")
async def suggest_field_mapping(
    request: FormDetectRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get AI suggestions for field-to-profile mappings."""
    doc = await _get_document(request.document_id, current_user, db)

    file_url = doc.current_file_url or doc.original_file_url
    if not file_url:
        raise HTTPException(status_code=400, detail="No file available")

    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=500, detail="Failed to read document file")

    try:
        result = await form_service.detect_fields(content, doc.filename)
        fields = result.get("fields", [])
    except FormServiceError as e:
        raise HTTPException(status_code=500, detail=str(e))

    try:
        mappings = await form_agent.map_fields_to_profile(fields)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return mappings
