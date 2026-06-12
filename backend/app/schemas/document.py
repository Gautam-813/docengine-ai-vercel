from pydantic import BaseModel
from typing import Optional


class UploadResponse(BaseModel):
    document_id: str
    status: str = "processing"
    document_type: Optional[str] = None
    message: str = "Document uploaded successfully"


class DocumentResponse(BaseModel):
    id: str
    name: str
    created_at: str
    file_size: Optional[int] = None
    page_count: Optional[int] = None
    document_type: Optional[str] = None
    status: str = "uploaded"
    thumbnail_url: Optional[str] = None


class DocumentDetailResponse(BaseModel):
    id: str
    name: str
    pages: int
    status: str
    file_size: int
    document_type: str
    width: float = 0
    height: float = 0
    has_text: bool = False
    created_at: str
    updated_at: str


class DocumentAnalysisResponse(BaseModel):
    type: str
    pages: int
    width: float = 0
    height: float = 0
    has_text: bool = False
    file_size: int = 0
