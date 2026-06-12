from pydantic import BaseModel, Field
from typing import Any


class OCRProcessRequest(BaseModel):
    document_id: str
    engine: str = Field(default="auto", description="OCR engine: auto, ai, paddle, tesseract")
    language: str = Field(default="eng", description="Language code for OCR (e.g., eng, fra, deu)")


class OCRTextBlock(BaseModel):
    text: str
    x: float = 0
    y: float = 0
    width: float = 0
    height: float = 0
    confidence: float = 0.0


class OCRPageResult(BaseModel):
    page: int
    text: str
    blocks: list[OCRTextBlock] = []


class OCRProcessResponse(BaseModel):
    document_id: str
    status: str = "completed"
    page_count: int = 0
    text_pages: list[OCRPageResult] = []
    engine_used: str = ""
    searchable_pdf_url: str = ""
    message: str = ""


class OCRDetectRequest(BaseModel):
    document_id: str


class OCRDetectResponse(BaseModel):
    is_scanned: bool
    has_text: bool
    page_count: int
    confidence: float = 0.0
    recommendation: str = ""


class OCRSearchableRequest(BaseModel):
    document_id: str


class OCRSearchableResponse(BaseModel):
    document_id: str
    download_url: str = ""
    page_count: int = 0
    message: str = ""
