import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.auth import get_current_user
from app.core.storage import storage, to_http_url
from app.models.user import User
from app.models.document import Document, DocumentStatus
from app.models.handwriting_block import HandwritingBlock as HandwritingBlockModel
from app.schemas.handwriting import (
    HandwritingDetectRequest,
    HandwritingDetectResponse,
    HandwritingAnalyzeRequest,
    HandwritingAnalyzeResponse,
    HandwritingCorrectRequest,
    HandwritingCorrectResponse,
    HandwritingReplaceRequest,
    HandwritingReplaceResponse,
    HandwritingSummarizeRequest,
    HandwritingSummarizeResponse,
    HandwritingBlock,
)
from app.services.handwriting_service import handwriting_service, HandwritingError
from app.agents.handwriting_agent import handwriting_agent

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


@router.post("/detect", response_model=HandwritingDetectResponse)
async def detect_handwriting(
    request: HandwritingDetectRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Detect if a document contains handwritten content."""
    doc = await _get_document(request.document_id, current_user, db)

    file_url = doc.current_file_url or doc.original_file_url
    if not file_url:
        raise HTTPException(status_code=400, detail="No file available")

    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=500, detail="Failed to read document file")

    try:
        result = await handwriting_service.detect_handwriting(content, doc.filename)
    except HandwritingError as e:
        raise HTTPException(status_code=500, detail=str(e))

    return HandwritingDetectResponse(
        has_handwriting=result.get("has_handwriting", False),
        block_count=result.get("block_count", 0),
        pages_with_handwriting=result.get("pages_with_handwriting", []),
        message=result.get("message", ""),
    )


@router.post("/analyze", response_model=HandwritingAnalyzeResponse)
async def analyze_handwriting(
    request: HandwritingAnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Analyze and extract handwritten text from a document."""
    doc = await _get_document(request.document_id, current_user, db)

    file_url = doc.current_file_url or doc.original_file_url
    if not file_url:
        raise HTTPException(status_code=400, detail="No file available")

    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=500, detail="Failed to read document file")

    try:
        result = await handwriting_service.analyze(
            content=content,
            filename=doc.filename,
            page=request.page,
        )
    except HandwritingError as e:
        raise HTTPException(status_code=500, detail=str(e))

    # Store detected blocks in database
    blocks = result.get("blocks", [])
    for block in blocks:
        existing = await db.execute(
            select(HandwritingBlockModel).where(
                HandwritingBlockModel.document_id == doc.id,
                HandwritingBlockModel.page_number == block.get("page", 1),
            ).limit(1)
        )
        if not existing.scalar_one_or_none():
            db_block = HandwritingBlockModel(
                document_id=doc.id,
                page_number=block.get("page", 1),
                detected_text=block.get("text", ""),
                position_data=block,
                confidence_score=block.get("confidence", 0.5),
            )
            db.add(db_block)

    await db.flush()

    return HandwritingAnalyzeResponse(
        document_id=str(doc.id),
        blocks=[HandwritingBlock(**b) for b in blocks],
        page_count=result.get("page_count", 0),
        total_text=result.get("total_text", ""),
        engine_used=result.get("engine_used", ""),
        message=result.get("message", ""),
    )


@router.post("/correct", response_model=HandwritingCorrectResponse)
async def correct_handwriting(
    request: HandwritingCorrectRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Correct handwriting recognition output using AI."""
    corrected_blocks = []
    all_corrections = []

    for block in request.blocks:
        text = block.text
        if not text.strip():
            corrected_blocks.append(block)
            continue

        try:
            result = await handwriting_agent.correct_text(text)
            block.corrected_text = result.get("corrected_text", text)
            corrections = result.get("corrections", [])
            all_corrections.extend(corrections)
        except Exception as e:
            logger.warning(f"Correction failed for block {block.id}: {e}")
            block.corrected_text = text

        corrected_blocks.append(block)

    return HandwritingCorrectResponse(
        blocks=corrected_blocks,
        corrections_summary=f"Applied {len(all_corrections)} correction(s) to {len(request.blocks)} block(s)"
        if all_corrections else "No corrections needed",
    )


@router.post("/replace", response_model=HandwritingReplaceResponse)
async def replace_handwriting(
    request: HandwritingReplaceRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Replace a handwritten section with digital text."""
    doc = await _get_document(request.document_id, current_user, db)

    file_url = doc.current_file_url or doc.original_file_url
    if not file_url:
        raise HTTPException(status_code=400, detail="No file available")

    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=500, detail="Failed to read document file")

    # Find the block to replace
    block_data = {"page": request.page}
    if request.block_id:
        result = await db.execute(
            select(HandwritingBlockModel).where(
                HandwritingBlockModel.id == request.block_id,
            )
        )
        block_record = result.scalar_one_or_none()
        if block_record and block_record.position_data:
            block_data = block_record.position_data

    try:
        result_bytes = await handwriting_service.replace_handwriting(
            content=content,
            filename=doc.filename,
            block=block_data,
            new_text=request.new_text,
        )
    except HandwritingError as e:
        raise HTTPException(status_code=500, detail=str(e))

    if result_bytes is None:
        raise HTTPException(status_code=500, detail="Failed to replace handwriting")

    # Save the modified document
    from app.core.storage import generate_storage_path
    storage_path = generate_storage_path(str(current_user.id), f"replacement_{doc.filename}")
    storage_url = await storage.save(result_bytes, storage_path, "application/pdf")
    http_url = to_http_url(storage_url)

    return HandwritingReplaceResponse(
        success=True,
        preview_url=http_url,
        message="Handwriting section replaced successfully",
    )


@router.post("/summarize", response_model=HandwritingSummarizeResponse)
async def summarize_handwriting(
    request: HandwritingSummarizeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Summarize handwritten document content."""
    doc = await _get_document(request.document_id, current_user, db)

    file_url = doc.current_file_url or doc.original_file_url
    if not file_url:
        raise HTTPException(status_code=400, detail="No file available")

    content = await storage.get(file_url)
    if content is None:
        raise HTTPException(status_code=500, detail="Failed to read document file")

    try:
        result = await handwriting_service.summarize(
            content=content,
            filename=doc.filename,
        )
    except HandwritingError as e:
        raise HTTPException(status_code=500, detail=str(e))

    return HandwritingSummarizeResponse(
        summary=result.get("summary", ""),
        word_count=result.get("word_count", 0),
        key_points=result.get("key_points", []),
    )


@router.get("/blocks/{document_id}")
async def get_handwriting_blocks(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get stored handwriting blocks for a document."""
    await _get_document(document_id, current_user, db)

    result = await db.execute(
        select(HandwritingBlockModel).where(
            HandwritingBlockModel.document_id == document_id,
        ).order_by(HandwritingBlockModel.page_number)
    )
    records = result.scalars().all()

    blocks = []
    for record in records:
        blocks.append({
            "id": str(record.id),
            "page": record.page_number,
            "text": record.detected_text or "",
            "corrected_text": "",
            "confidence": record.confidence_score or 0.0,
            "position": record.position_data,
        })

    return {"blocks": blocks, "count": len(blocks)}
