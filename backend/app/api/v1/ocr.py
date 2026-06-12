import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.auth import get_current_user
from app.core.storage import storage, to_http_url
from app.models.user import User
from app.models.document import Document, DocumentStatus
from app.models.extracted_text import ExtractedText
from app.schemas.ocr import (
    OCRProcessRequest,
    OCRProcessResponse,
    OCRDetectRequest,
    OCRDetectResponse,
    OCRSearchableRequest,
    OCRSearchableResponse,
    OCRPageResult,
    OCRTextBlock,
)
from app.services.ocr_service import ocr_service, OCRError
from app.agents.ocr_agent import ocr_agent

logger = logging.getLogger(__name__)
router = APIRouter()


async def _get_document(
    document_id: str, current_user: User, db: AsyncSession
) -> Document:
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


@router.post("/process", response_model=OCRProcessResponse)
async def process_ocr(
    request: OCRProcessRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Process a document with OCR to extract text."""
    doc = await _get_document(request.document_id, current_user, db)

    # Get document content
    file_url = doc.current_file_url or doc.original_file_url
    if not file_url:
        raise HTTPException(status_code=400, detail="No file available for this document")

    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=500, detail="Failed to read document file")

    try:
        result = await ocr_service.process(
            content=content,
            filename=doc.filename,
            engine=request.engine,
            language=request.language,
        )
    except OCRError as e:
        raise HTTPException(status_code=500, detail=str(e))

    # Store extracted text in database
    text_pages = result.get("text_pages", [])
    for page_data in text_pages:
        existing = await db.execute(
            select(ExtractedText).where(
                ExtractedText.document_id == doc.id,
                ExtractedText.page_number == page_data.get("page", 1),
            )
        )
        if not existing.scalar_one_or_none():
            extracted = ExtractedText(
                document_id=doc.id,
                page_number=page_data.get("page", 1),
                content=page_data.get("text", ""),
                position_data={
                    "blocks": page_data.get("blocks", []),
                    "engine": result.get("engine_used", ""),
                },
            )
            db.add(extracted)

    await db.flush()

    # Run AI correction if text was extracted
    engine_used = result.get("engine_used", "none")
    if "ocr" in engine_used and text_pages:
        try:
            combined_text = "\n\n".join([p.get("text", "") for p in text_pages if p.get("text")])
            if combined_text.strip():
                # Correct each page individually instead of combining them
                for page_data in text_pages:
                    page_text = page_data.get("text", "")
                    if page_text.strip():
                        try:
                            correction = await ocr_agent.correct_text(page_text)
                            if correction.get("has_issues") and correction.get("corrected_text"):
                                page_data["text"] = correction["corrected_text"]
                        except Exception as page_err:
                            logger.warning(f"Page {page_data.get('page')} correction failed: {page_err}")
                            continue
        except Exception as e:
            logger.warning(f"OCR AI correction failed (non-critical): {e}")

    # Convert to response model
    page_results = []
    for p in text_pages:
        blocks = [
            OCRTextBlock(**b) for b in p.get("blocks", [])
        ]
        page_results.append(
            OCRPageResult(
                page=p.get("page", 1),
                text=p.get("text", ""),
                blocks=blocks,
            )
        )

    return OCRProcessResponse(
        document_id=str(doc.id),
        status="completed",
        page_count=result.get("page_count", 0),
        text_pages=page_results,
        engine_used=engine_used,
        searchable_pdf_url=result.get("searchable_pdf_url", ""),
        message=result.get("message", "OCR completed"),
    )


@router.post("/detect", response_model=OCRDetectResponse)
async def detect_scan(
    request: OCRDetectRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Detect if a document is scanned or has extractable text."""
    doc = await _get_document(request.document_id, current_user, db)

    file_url = doc.current_file_url or doc.original_file_url
    if not file_url:
        raise HTTPException(status_code=400, detail="No file available")

    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=500, detail="Failed to read document file")

    try:
        result = await ocr_service.detect_scan(content, doc.filename)
    except OCRError as e:
        raise HTTPException(status_code=500, detail=str(e))

    return OCRDetectResponse(
        is_scanned=result.get("is_scanned", True),
        has_text=result.get("has_text", False),
        page_count=result.get("page_count", 1),
        confidence=result.get("confidence", 0.5),
        recommendation=result.get("recommendation", ""),
    )


@router.post("/searchable-pdf", response_model=OCRSearchableResponse)
async def create_searchable_pdf(
    request: OCRSearchableRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a searchable PDF from a scanned document."""
    doc = await _get_document(request.document_id, current_user, db)

    file_url = doc.current_file_url or doc.original_file_url
    if not file_url:
        raise HTTPException(status_code=400, detail="No file available")

    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=500, detail="Failed to read document file")

    # First, run OCR if we haven't already
    try:
        ocr_result = await ocr_service.process(
            content=content,
            filename=doc.filename,
            engine="auto",
        )
    except OCRError as e:
        raise HTTPException(status_code=500, detail=str(e))

    searchable_url = ocr_result.get("searchable_pdf_url", "")

    return OCRSearchableResponse(
        document_id=str(doc.id),
        download_url=searchable_url,
        page_count=ocr_result.get("page_count", 0),
        message="Searchable PDF created" if searchable_url else "OCR completed but searchable PDF could not be generated",
    )


@router.get("/result/{document_id}")
async def get_ocr_result(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get stored OCR results for a document."""
    result = await db.execute(
        select(ExtractedText).where(
            ExtractedText.document_id == document_id,
        ).order_by(ExtractedText.page_number)
    )
    records = result.scalars().all()

    if not records:
        return {"text": "", "pages": [], "message": "No OCR results found"}

    pages = []
    for record in records:
        pages.append({
            "page": record.page_number,
            "text": record.content,
            "blocks": record.position_data.get("blocks", []) if record.position_data else [],
        })

    return {
        "text": "\n\n".join([p["text"] for p in pages]),
        "pages": pages,
        "message": f"Found results for {len(pages)} page(s)",
    }
