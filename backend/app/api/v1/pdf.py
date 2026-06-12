import logging
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.auth import get_current_user
from app.core.storage import storage, generate_storage_path
from app.models.user import User
from app.models.document import Document, DocumentStatus
from app.schemas.pdf import (
    CompressRequest,
    CompressResponse,
    MergeRequest,
    MergeResponse,
    SplitRequest,
    SplitResponse,
    RotateRequest,
    RotateResponse,
    DeletePagesRequest,
    DeletePagesResponse,
    PdfToImageResponse,
    ImageToPdfResponse,
)
from app.services.pdf_service import pdf_service, PDFServiceError

logger = logging.getLogger(__name__)
router = APIRouter()


async def _get_document(
    document_id: str,
    current_user: User,
    db: AsyncSession,
) -> Document:
    """Fetch a document owned by the current user."""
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
        raise HTTPException(status_code=400, detail=f"Document is in status: {doc.document_status.value}")
    return doc


async def _save_result(
    content: bytes,
    original_doc: Document,
    suffix: str,
    content_type: str = "application/pdf",
) -> str:
    """Save the processed result to storage and return the URL."""
    name_base = original_doc.filename.rsplit(".", 1)[0]
    filename = f"{name_base}_{suffix}.pdf"
    if content_type != "application/pdf":
        ext = content_type.split("/")[-1]
        filename = f"{name_base}_{suffix}.{ext}"
    storage_path = generate_storage_path(str(original_doc.user_id), filename)
    return await storage.save(content, storage_path, content_type)


@router.post("/compress", response_model=CompressResponse)
async def compress_pdf(
    request: CompressRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Compress a PDF document."""
    doc = await _get_document(request.document_id, current_user, db)

    original_content = await storage.get(doc.original_file_url)
    if original_content is None:
        raise HTTPException(status_code=404, detail="File not found in storage")

    try:
        compressed_bytes, meta = await pdf_service.compress(original_content, request.quality)
    except PDFServiceError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Save compressed version
    result_url = await _save_result(compressed_bytes, doc, "compressed")

    # Update document with new file
    doc.current_file_url = result_url
    doc.file_size = meta["compressed_size"]

    logger.info(f"Document {doc.id} compressed: {meta['compression_ratio']}% reduction")

    return CompressResponse(
        document_id=str(doc.id),
        original_size=meta["original_size"],
        compressed_size=meta["compressed_size"],
        compression_ratio=meta["compression_ratio"],
    )


@router.post("/merge", response_model=MergeResponse)
async def merge_pdfs(
    request: MergeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Merge multiple PDF documents into one."""
    if len(request.document_ids) < 2:
        raise HTTPException(status_code=400, detail="Need at least 2 documents to merge")

    documents = []
    for doc_id in request.document_ids:
        doc = await _get_document(doc_id, current_user, db)
        content = await storage.get(doc.original_file_url)
        if content is None:
            raise HTTPException(status_code=404, detail=f"File not found for document {doc_id}")
        documents.append((content, doc.filename))

    try:
        merged_bytes, meta = await pdf_service.merge(documents)
    except PDFServiceError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Create a new document record for the merged result
    merged_doc = Document(
        user_id=current_user.id,
        original_file_url="",  # Will update after save
        filename=f"merged_{len(documents)}_documents.pdf",
        file_type="application/pdf",
        file_size=len(merged_bytes),
        page_count=meta["page_count"],
        document_status=DocumentStatus.PROCESSING,
    )
    db.add(merged_doc)
    await db.flush()

    result_url = await _save_result(merged_bytes, merged_doc, "merged")
    merged_doc.original_file_url = result_url
    merged_doc.document_status = DocumentStatus.READY

    logger.info(f"Merged {meta['source_count']} documents into {merged_doc.id} ({meta['page_count']} pages)")

    return MergeResponse(
        document_id=str(merged_doc.id),
        page_count=meta["page_count"],
        source_count=meta["source_count"],
    )


@router.post("/split", response_model=SplitResponse)
async def split_pdf(
    request: SplitRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Split a PDF into separate documents."""
    doc = await _get_document(request.document_id, current_user, db)

    content = await storage.get(doc.original_file_url)
    if content is None:
        raise HTTPException(status_code=404, detail="File not found in storage")

    try:
        results = await pdf_service.split(content, request.pages)
    except PDFServiceError as e:
        raise HTTPException(status_code=400, detail=str(e))

    created_ids = []
    for idx, (split_bytes, meta) in enumerate(results):
        split_doc = Document(
            user_id=current_user.id,
            original_file_url="",
            filename=f"{doc.filename.rsplit('.', 1)[0]}_{meta['label']}.pdf",
            file_type="application/pdf",
            file_size=len(split_bytes),
            page_count=meta["page_count"],
            document_status=DocumentStatus.PROCESSING,
        )
        db.add(split_doc)
        await db.flush()

        result_url = await _save_result(split_bytes, split_doc, f"split_{idx + 1}")
        split_doc.original_file_url = result_url
        split_doc.document_status = DocumentStatus.READY
        created_ids.append(str(split_doc.id))

    logger.info(f"Split document {doc.id} into {len(results)} parts")

    return SplitResponse(
        document_ids=created_ids,
        count=len(results),
    )


@router.post("/rotate", response_model=RotateResponse)
async def rotate_pdf(
    request: RotateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Rotate pages in a PDF."""
    doc = await _get_document(request.document_id, current_user, db)

    content = await storage.get(doc.original_file_url)
    if content is None:
        raise HTTPException(status_code=404, detail="File not found in storage")

    try:
        rotated_bytes, meta = await pdf_service.rotate(content, request.pages, request.rotation)
    except PDFServiceError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Save rotated version
    result_url = await _save_result(rotated_bytes, doc, "rotated")
    doc.current_file_url = result_url

    logger.info(f"Rotated {meta['rotated_pages']} pages in document {doc.id}")

    return RotateResponse(
        document_id=str(doc.id),
        rotated_pages=meta["rotated_pages"],
    )


@router.post("/delete-pages", response_model=DeletePagesResponse)
async def delete_pages(
    request: DeletePagesRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete pages from a PDF."""
    doc = await _get_document(request.document_id, current_user, db)

    content = await storage.get(doc.original_file_url)
    if content is None:
        raise HTTPException(status_code=404, detail="File not found in storage")

    try:
        result_bytes, meta = await pdf_service.delete_pages(content, request.pages)
    except PDFServiceError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Save result
    result_url = await _save_result(result_bytes, doc, "pages_removed")
    doc.current_file_url = result_url
    doc.page_count = meta["pages_remaining"]

    logger.info(f"Deleted {meta['pages_deleted']} pages from document {doc.id}")

    return DeletePagesResponse(
        document_id=str(doc.id),
        pages_remaining=meta["pages_remaining"],
    )


@router.post("/to-image", response_model=PdfToImageResponse)
async def pdf_to_image(
    request: PdfToImageRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Convert PDF pages to images."""
    doc = await _get_document(request.document_id, current_user, db)

    content = await storage.get(doc.original_file_url)
    if content is None:
        raise HTTPException(status_code=404, detail="File not found in storage")

    try:
        results = await pdf_service.pdf_to_images(content, request.dpi)
    except PDFServiceError as e:
        raise HTTPException(status_code=400, detail=str(e))

    images_meta = []
    for img_bytes, meta in results:
        storage_path = generate_storage_path(
            str(current_user.id),
            f"{doc.filename.rsplit('.', 1)[0]}_page_{meta['page']}.jpg",
        )
        url = await storage.save(img_bytes, storage_path, "image/jpeg")
        images_meta.append({
            "page": meta["page"],
            "url": url,
            "width": meta["width"],
            "height": meta["height"],
            "size": meta["size"],
        })

    logger.info(f"Converted document {doc.id} to {len(results)} images")

    return PdfToImageResponse(
        images=images_meta,
        count=len(results),
    )


@router.post("/from-image", response_model=ImageToPdfResponse)
async def image_to_pdf(
    files: list[UploadFile] = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Convert uploaded images to a PDF document."""
    if not files:
        raise HTTPException(status_code=400, detail="No images provided")

    images = []
    for file in files:
        content = await file.read()
        images.append((content, file.filename or "image.png"))

    try:
        pdf_bytes, meta = await pdf_service.images_to_pdf(images)
    except PDFServiceError as e:
        raise HTTPException(status_code=400, detail=str(e))

    doc = Document(
        user_id=current_user.id,
        original_file_url="",
        filename=f"converted_from_images.pdf",
        file_type="application/pdf",
        file_size=len(pdf_bytes),
        page_count=meta["page_count"],
        document_status=DocumentStatus.PROCESSING,
    )
    db.add(doc)
    await db.flush()

    result_url = await _save_result(pdf_bytes, doc, "from_images")
    doc.original_file_url = result_url
    doc.document_status = DocumentStatus.READY

    logger.info(f"Created PDF {doc.id} from {meta['source_count']} images")

    return ImageToPdfResponse(
        document_id=str(doc.id),
        page_count=meta["page_count"],
    )
