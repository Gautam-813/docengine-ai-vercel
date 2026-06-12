from pydantic import BaseModel, Field
from typing import Any


class HandwritingBlock(BaseModel):
    id: str = ""
    page: int = 1
    text: str = ""
    corrected_text: str = ""
    x: float = 0
    y: float = 0
    width: float = 0
    height: float = 0
    confidence: float = 0.0
    style: str = "unknown"
    is_crossed_out: bool = False
    has_corrections: bool = False


class HandwritingDetectRequest(BaseModel):
    document_id: str


class HandwritingDetectResponse(BaseModel):
    has_handwriting: bool = False
    block_count: int = 0
    pages_with_handwriting: list[int] = []
    message: str = ""


class HandwritingAnalyzeRequest(BaseModel):
    document_id: str
    page: int | None = None


class HandwritingAnalyzeResponse(BaseModel):
    document_id: str = ""
    blocks: list[HandwritingBlock] = []
    page_count: int = 0
    total_text: str = ""
    engine_used: str = ""
    message: str = ""


class HandwritingCorrectRequest(BaseModel):
    document_id: str
    blocks: list[HandwritingBlock] = []


class HandwritingCorrectResponse(BaseModel):
    blocks: list[HandwritingBlock] = []
    corrections_summary: str = ""


class HandwritingReplaceRequest(BaseModel):
    document_id: str
    block_id: str = ""
    new_text: str = Field(..., description="The replacement digital text")
    page: int = 1


class HandwritingReplaceResponse(BaseModel):
    success: bool = False
    preview_url: str = ""
    message: str = ""


class HandwritingSummarizeRequest(BaseModel):
    document_id: str


class HandwritingSummarizeResponse(BaseModel):
    summary: str = ""
    word_count: int = 0
    key_points: list[str] = []
