import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.auth import get_current_user
from app.core.storage import storage, to_http_url
from app.models.user import User
from app.models.document import Document, DocumentStatus
from app.models.document_version import DocumentVersion
from app.schemas.export import ExportRequest, ExportResponse
from app.services.export_service import export_service, ExportServiceError

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/pdf", response_model=ExportResponse)
async def export_pdf(
    request: ExportRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Export a document by merging the original PDF with annotation shapes."""
    # Fetch the document
    result = await db.execute(
        select(Document).where(
            Document.id == request.document_id,
            Document.user_id == current_user.id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.document_status != DocumentStatus.READY:
        raise HTTPException(
            status_code=400,
            detail=f"Document is in status: {doc.document_status.value}",
        )

    # Get the file to use (current_file_url if available, otherwise original)
    file_url = doc.current_file_url or doc.original_file_url
    original_content = await storage.get(file_url)
    if original_content is None:
        raise HTTPException(status_code=404, detail="File not found in storage")

    # Determine output filename
    output_filename = request.filename or doc.filename

    try:
        export_result = await export_service.export_pdf(
            document_id=str(doc.id),
            original_content=original_content,
            shapes=request.shapes,
            user_id=str(current_user.id),
            filename=output_filename,
        )
    except ExportServiceError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Create a version record
    version_result = await db.execute(
        select(func.max(DocumentVersion.version_number)).where(
            DocumentVersion.document_id == doc.id
        )
    )
    max_version = version_result.scalar() or 0
    new_version_number = max_version + 1

    version = DocumentVersion(
        document_id=doc.id,
        version_number=new_version_number,
        file_url=export_result["file_url"],
    )
    db.add(version)

    logger.info(
        f"Document {doc.id} exported as version {new_version_number}: "
        f"{export_result['page_count']} pages, "
        f"{export_result['shape_count']} shapes"
    )

    # Convert storage URL to HTTP URL for frontend download
    download_url = to_http_url(export_result["file_url"])

    return ExportResponse(
        document_id=str(doc.id),
        version_number=new_version_number,
        page_count=export_result["page_count"],
        file_size=export_result["file_size"],
        shape_count=export_result["shape_count"],
        download_url=download_url,
    )
