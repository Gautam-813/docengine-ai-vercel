from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.events import lifespan
from app.api.v1 import (
    auth_router,
    documents_router,
    editor_router,
    export_router,
    ai_router,
    pdf_router,
    ocr_router,
    handwriting_router,
    forms_router,
    profiles_router,
    signatures_router,
    billing_router,
    credits_router,
    health_router,
    storage_router,
    image_editor_router,
    watermark_router,
    layout_router,
    docling_router,
    text_editor_router,
    form_fields_router,
    links_router,
)

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI-powered document workspace API",
    docs_url="/docs" if settings.APP_DEBUG else None,
    redoc_url="/redoc" if settings.APP_DEBUG else None,
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
    allow_headers=["Authorization", "Content-Type"],
)

# Exception handlers
register_exception_handlers(app)

# Routers - ordered by logical grouping
app.include_router(health_router, prefix="/api/v1/health", tags=["Health"])
app.include_router(auth_router, prefix="/api/v1/auth", tags=["Authentication"])
app.include_router(documents_router, prefix="/api/v1/documents", tags=["Documents"])
app.include_router(editor_router, prefix="/api/v1/editor", tags=["Editor"])
app.include_router(export_router, prefix="/api/v1/export", tags=["Export"])
app.include_router(ai_router, prefix="/api/v1/ai", tags=["AI"])
app.include_router(pdf_router, prefix="/api/v1/pdf", tags=["PDF Tools"])
app.include_router(ocr_router, prefix="/api/v1/ocr", tags=["OCR"])
app.include_router(handwriting_router, prefix="/api/v1/handwriting", tags=["Handwriting"])
app.include_router(forms_router, prefix="/api/v1/forms", tags=["Forms"])
app.include_router(profiles_router, prefix="/api/v1/profiles", tags=["Profiles"])
app.include_router(signatures_router, prefix="/api/v1/signatures", tags=["Signatures"])
app.include_router(billing_router, prefix="/api/v1/billing", tags=["Billing"])
app.include_router(credits_router, prefix="/api/v1/credits", tags=["Credits"])


# Image Editor
app.include_router(image_editor_router, prefix="/api/v1/image-text", tags=["Image Editor"])

# Watermark Removal
app.include_router(watermark_router, prefix="/api/v1/watermark", tags=["Watermark"])
app.include_router(layout_router, prefix="/api/v1/layout", tags=["Layout Analysis"])
app.include_router(docling_router, prefix="/api/v1/docling", tags=["Docling"])
app.include_router(storage_router, prefix="/api/v1/storage", tags=["Storage"], include_in_schema=False)
app.include_router(text_editor_router, prefix="/api/v1/text-editor", tags=["Text Editor"])
app.include_router(form_fields_router, prefix="/api/v1/form-fields", tags=["Form Fields"])
app.include_router(links_router, prefix="/api/v1/links", tags=["Links"])
