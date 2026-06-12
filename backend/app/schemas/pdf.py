from pydantic import BaseModel
from typing import Optional, List


class CompressRequest(BaseModel):
    document_id: str
    quality: str = "medium"  # low, medium, high


class MergeRequest(BaseModel):
    document_ids: List[str]


class SplitRequest(BaseModel):
    document_id: str
    pages: Optional[List[int]] = None  # pages to extract (1-indexed), None = all pages individually


class RotateRequest(BaseModel):
    document_id: str
    pages: List[int]  # pages to rotate (1-indexed)
    rotation: int = 90  # 90, 180, 270


class DeletePagesRequest(BaseModel):
    document_id: str
    pages: List[int]  # pages to delete (1-indexed)


class PdfToImageRequest(BaseModel):
    document_id: str
    dpi: int = 200


class ImageToPdfRequest(BaseModel):
    # This uses multipart upload, so no body schema needed
    pass


# Responses

class CompressResponse(BaseModel):
    document_id: str
    original_size: int
    compressed_size: int
    compression_ratio: float
    message: str = "PDF compressed successfully"


class MergeResponse(BaseModel):
    document_id: str
    page_count: int
    source_count: int
    message: str = "PDFs merged successfully"


class SplitResponse(BaseModel):
    document_ids: List[str]
    count: int
    message: str = "PDF split successfully"


class RotateResponse(BaseModel):
    document_id: str
    rotated_pages: int
    message: str = "Pages rotated successfully"


class DeletePagesResponse(BaseModel):
    document_id: str
    pages_remaining: int
    message: str = "Pages deleted successfully"


class PdfToImageResponse(BaseModel):
    images: List[dict]
    count: int
    message: str = "PDF converted to images"


class ImageToPdfResponse(BaseModel):
    document_id: str
    page_count: int
    message: str = "Images converted to PDF"
