import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.auth import get_current_user
from app.core.storage import storage
from app.models.user import User
from app.models.document import Document, DocumentStatus
from app.models.ai_request import AIRequest
from app.schemas.ai import (
    AICommandRequest,
    AICommandResponse,
    AIChatRequest,
    AIChatResponse,
    AISummarizeRequest,
    AISummarizeResponse,
    AIExplainRequest,
    AIExplainResponse,
    AIRewriteRequest,
    AIRewriteResponse,
    AITranslateRequest,
    AITranslateResponse,
    AIFindRequest,
    AIFindResponse,
)
from app.services.ai_service import ai_service, AIProviderError, DocumentContextBuilder

logger = logging.getLogger(__name__)
router = APIRouter()


async def _get_document_text(document_id: str, current_user: User, db: AsyncSession) -> tuple[str, dict]:
    """Extract text and metadata from a document for AI context."""
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.user_id == current_user.id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    metadata = {
        "filename": doc.filename,
        "page_count": doc.page_count or 0,
        "document_type": doc.file_type or "",
        "file_size": doc.file_size or 0,
    }

    file_url = doc.current_file_url or doc.original_file_url
    if not file_url:
        return "", metadata

    content = await storage.get(file_url)
    if content is None:
        return "", metadata

    text = await ai_service.extract_text(content, doc.filename)
    return text, metadata


async def _log_ai_request(
    db: AsyncSession,
    user_id: str,
    document_id: str | None,
    agent_type: str,
    prompt: str | None,
    tokens_used: int,    ):
        """Log an AI request for tracking and billing."""
        request = AIRequest(
            user_id=user_id,
            document_id=document_id,
            agent_type=agent_type,
            prompt=prompt,
            tokens_used=tokens_used,
            credits_used=max(1, tokens_used // 1000),  # ~1 credit per 1K tokens
        )
        db.add(request)
        await db.flush()


@router.post("/command", response_model=AICommandResponse)
async def ai_command(
    request: AICommandRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Execute an AI command on a document and return edit operations."""
    document_text, metadata = await _get_document_text(
        request.document_id, current_user, db
    )

    try:
        result = await ai_service.execute_command(
            prompt=request.prompt,
            document_text=document_text,
            metadata=metadata,
        )
    except AIProviderError as e:
        raise HTTPException(status_code=503, detail=str(e))

    await _log_ai_request(
        db, str(current_user.id), request.document_id,
        "command", request.prompt, result.get("tokens", 0),
    )

    return AICommandResponse(
        operations=result.get("operations", []),
    )


@router.post("/chat", response_model=AIChatResponse)
async def ai_chat(
    request: AIChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Chat with a document."""
    document_text, metadata = await _get_document_text(
        request.document_id, current_user, db
    )

    try:
        result = await ai_service.chat(
            message=request.message,
            document_text=document_text,
            metadata=metadata,
        )
    except AIProviderError as e:
        raise HTTPException(status_code=503, detail=str(e))

    await _log_ai_request(
        db, str(current_user.id), request.document_id,
        "chat", request.message, result.get("tokens", 0),
    )

    return AIChatResponse(
        answer=result.get("answer", ""),
        sources=[],  # Source tracking can be added later
        operations=result.get("operations", []),
    )


@router.post("/summarize", response_model=AISummarizeResponse)
async def ai_summarize(
    request: AISummarizeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Summarize a document."""
    document_text, metadata = await _get_document_text(
        request.document_id, current_user, db
    )

    if not document_text:
        raise HTTPException(
            status_code=400,
            detail="No extractable text found in this document. It may be a scanned image.",
        )

    try:
        result = await ai_service.summarize(
            document_text=document_text,
            metadata=metadata,
        )
    except AIProviderError as e:
        raise HTTPException(status_code=503, detail=str(e))

    await _log_ai_request(
        db, str(current_user.id), request.document_id,
        "summarize", None, result.get("tokens", 0),
    )

    return AISummarizeResponse(
        summary=result.get("summary", ""),
    )


@router.post("/explain", response_model=AIExplainResponse)
async def ai_explain(
    request: AIExplainRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Explain a document or specific section."""
    document_text, metadata = await _get_document_text(
        request.document_id, current_user, db
    )

    if not document_text:
        raise HTTPException(
            status_code=400,
            detail="No extractable text found in this document.",
        )

    try:
        result = await ai_service.explain(
            document_text=document_text,
            metadata=metadata,
            query=request.query,
        )
    except AIProviderError as e:
        raise HTTPException(status_code=503, detail=str(e))

    await _log_ai_request(
        db, str(current_user.id), request.document_id,
        "explain", request.query or "full", result.get("tokens", 0),
    )

    return AIExplainResponse(
        explanation=result.get("explanation", ""),
        key_points=result.get("key_points", []),
        related_topics=result.get("related_topics", []),
    )


@router.post("/rewrite", response_model=AIRewriteResponse)
async def ai_rewrite(
    request: AIRewriteRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Rewrite text in a different style."""
    document_text, metadata = await _get_document_text(
        request.document_id, current_user, db
    )

    # If no specific text provided, extract page text from document
    target_text = request.text or document_text

    try:
        result = await ai_service.rewrite(
            text=target_text,
            style=request.style,
            document_text=document_text,
            metadata=metadata,
        )
    except AIProviderError as e:
        raise HTTPException(status_code=503, detail=str(e))

    await _log_ai_request(
        db, str(current_user.id), request.document_id,
        f"rewrite_{request.style}", request.text,
        result.get("tokens", 0),
    )

    return AIRewriteResponse(
        original=target_text[:500],
        rewritten=result.get("rewritten", ""),
        changes=result.get("changes", []),
    )


@router.post("/translate", response_model=AITranslateResponse)
async def ai_translate(
    request: AITranslateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Translate text to another language."""
    document_text, metadata = await _get_document_text(
        request.document_id, current_user, db
    )

    target_text = request.text or document_text

    try:
        result = await ai_service.translate(
            text=target_text,
            target_language=request.target_language,
            document_text=document_text,
            metadata=metadata,
        )
    except AIProviderError as e:
        raise HTTPException(status_code=503, detail=str(e))

    await _log_ai_request(
        db, str(current_user.id), request.document_id,
        f"translate_{request.target_language}", request.text,
        result.get("tokens", 0),
    )

    return AITranslateResponse(
        original=target_text[:500],
        translated=result.get("translated", ""),
        source_language=result.get("source_language", ""),
    )


@router.post("/find", response_model=AIFindResponse)
async def ai_find(
    request: AIFindRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Find information in a document using AI."""
    document_text, metadata = await _get_document_text(
        request.document_id, current_user, db
    )

    if not document_text:
        raise HTTPException(
            status_code=400,
            detail="No extractable text found in this document.",
        )

    try:
        result = await ai_service.find_information(
            query=request.query,
            document_text=document_text,
            metadata=metadata,
        )
    except AIProviderError as e:
        raise HTTPException(status_code=503, detail=str(e))

    await _log_ai_request(
        db, str(current_user.id), request.document_id,
        "find", request.query, result.get("tokens", 0),
    )

    return AIFindResponse(
        results=result.get("results", []),
        summary=result.get("summary", ""),
    )
