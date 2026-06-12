import logging
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.auth import get_current_user
from app.core.storage import storage, generate_storage_path, to_http_url
from app.models.user import User
from app.models.document import Document, DocumentStatus
from app.models.document_page import DocumentPage
from app.schemas.document import (
    DocumentResponse,
    DocumentDetailResponse,
    UploadResponse,
    DocumentAnalysisResponse,
)
from app.services.document_service import (
    validate_file,
    analyze_document,
    generate_thumbnail,
    get_page_count,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/upload", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload a document (PDF, PNG, JPG, TIFF). Stores the file, analyzes it, and generates thumbnails."""
    # Read file content
    content = await file.read()
    filename = file.filename or "untitled"

    # Validate file
    is_valid, error_msg = validate_file(filename, content)
    if not is_valid:
        raise HTTPException(status_code=400, detail=error_msg)

    # Generate storage path and save file
    storage_path = generate_storage_path(str(current_user.id), filename)
    content_type = file.content_type or "application/octet-stream"
    file_url = await storage.save(content, storage_path, content_type)
    file_size = len(content)

    # Analyze document
    analysis = await analyze_document(content, filename)

    # Create document record
    document = Document(
        user_id=current_user.id,
        original_file_url=file_url,
        filename=filename,
        file_type=content_type,
        file_size=file_size,
        page_count=analysis.page_count,
        document_status=DocumentStatus.PROCESSING,
    )
    db.add(document)
    await db.flush()

    # Create document pages records
    for page_num in range(analysis.page_count):
        page = DocumentPage(
            document_id=document.id,
            page_number=page_num + 1,
            width=analysis.width,
            height=analysis.height,
        )
        db.add(page)

    # Generate thumbnail for first page (background)
    thumbnail_url = await generate_thumbnail(content, str(document.id))
    if thumbnail_url and document.page_count and document.page_count > 0:
        # Update first page thumbnail
        result = await db.execute(
            select(DocumentPage).where(
                DocumentPage.document_id == document.id,
                DocumentPage.page_number == 1,
            )
        )
        first_page = result.scalar_one_or_none()
        if first_page:
            first_page.thumbnail_url = thumbnail_url

    # Update document status to ready
    document.document_status = DocumentStatus.READY

    logger.info(f"Document uploaded: {document.id} by user {current_user.id} ({analysis.document_type}, {analysis.page_count} pages)")

    return UploadResponse(
        document_id=str(document.id),
        status="ready",
        document_type=analysis.document_type,
    )


@router.get("/{document_id}/download")
async def download_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Download the original uploaded document."""
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.user_id == current_user.id,
        )
    )
    document = result.scalar_one_or_none()

    from app.core.exceptions import NotFoundException
    if not document:
        raise NotFoundException("Document not found")

    # Try to get file from storage
    file_content = await storage.get(document.original_file_url)
    if file_content is None:
        raise NotFoundException("File not found in storage")

    return Response(
        content=file_content,
        media_type=document.file_type,
        headers={
            "Content-Disposition": f'attachment; filename="{document.filename}"',
        },
    )


@router.get("/{document_id}/preview/{page_num}")
async def get_page_preview(
    document_id: str,
    page_num: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a page thumbnail/preview image."""
    result = await db.execute(
        select(DocumentPage).where(
            DocumentPage.document_id == document_id,
            DocumentPage.page_number == page_num,
        )
    )
    page = result.scalar_one_or_none()

    from app.core.exceptions import NotFoundException
    if not page or not page.thumbnail_url:
        raise NotFoundException("Preview not available")

    thumb_content = await storage.get(page.thumbnail_url)
    if thumb_content is None:
        raise NotFoundException("Preview file not found")

    return Response(content=thumb_content, media_type="image/jpeg")


@router.get("/{document_id}/analyze", response_model=DocumentAnalysisResponse)
async def analyze_document_endpoint(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Re-analyze a document and return detailed type info."""
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.user_id == current_user.id,
        )
    )
    document = result.scalar_one_or_none()

    from app.core.exceptions import NotFoundException
    if not document:
        raise NotFoundException("Document not found")

    # Read file and analyze
    content = await storage.get(document.original_file_url)
    if content is None:
        raise NotFoundException("File not found in storage")

    analysis = await analyze_document(content, document.filename)

    return DocumentAnalysisResponse(
        type=analysis.document_type,
        pages=analysis.page_count,
        width=analysis.width,
        height=analysis.height,
        has_text=analysis.has_text,
        file_size=analysis.file_size,
    )


@router.get("", response_model=list[DocumentResponse])
async def list_documents(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all documents for the current user."""
    result = await db.execute(
        select(Document)
        .where(Document.user_id == current_user.id)
        .order_by(Document.created_at.desc())
    )
    documents = result.scalars().all()

    # Get first page thumbnail for each document
    response = []
    for doc in documents:
        thumbnail_url = None
        if doc.page_count and doc.page_count > 0:
            page_result = await db.execute(
                select(DocumentPage).where(
                    DocumentPage.document_id == doc.id,
                    DocumentPage.page_number == 1,
                )
            )
            first_page = page_result.scalar_one_or_none()
            if first_page and first_page.thumbnail_url:
                thumbnail_url = to_http_url(first_page.thumbnail_url)

        response.append(
            DocumentResponse(
                id=str(doc.id),
                name=doc.filename,
                created_at=doc.created_at.isoformat(),
                file_size=doc.file_size,
                page_count=doc.page_count,
                document_type=None,
                status=doc.document_status.value,
                thumbnail_url=thumbnail_url,
            )
        )

    return response


@router.get("/{document_id}", response_model=DocumentDetailResponse)
async def get_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get detailed document information."""
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.user_id == current_user.id,
        )
    )
    document = result.scalar_one_or_none()

    from app.core.exceptions import NotFoundException
    if not document:
        raise NotFoundException("Document not found")

    # Re-analyze for detailed info
    content = await storage.get(document.original_file_url)
    analysis = None
    if content:
        analysis = await analyze_document(content, document.filename)

    return DocumentDetailResponse(
        id=str(document.id),
        name=document.filename,
        pages=document.page_count or 0,
        status=document.document_status.value,
        file_size=document.file_size,
        document_type=analysis.document_type if analysis else "unknown",
        width=analysis.width if analysis else 0,
        height=analysis.height if analysis else 0,
        has_text=analysis.has_text if analysis else False,
        created_at=document.created_at.isoformat(),
        updated_at=document.updated_at.isoformat(),
    )


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a document and its associated files."""
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.user_id == current_user.id,
        )
    )
    document = result.scalar_one_or_none()

    from app.core.exceptions import NotFoundException
    if not document:
        raise NotFoundException("Document not found")

    # Delete file from storage
    await storage.delete(document.original_file_url)

    # Delete pages
    pages_result = await db.execute(
        select(DocumentPage).where(DocumentPage.document_id == document_id)
    )
    for page in pages_result.scalars().all():
        if page.thumbnail_url:
            await storage.delete(page.thumbnail_url)
        await db.delete(page)

    # Delete document record
    await db.delete(document)

    logger.info(f"Document deleted: {document_id}")
    return {"message": "Document deleted successfully"}
