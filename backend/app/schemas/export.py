from pydantic import BaseModel
from typing import Optional, Any


class ExportRequest(BaseModel):
    document_id: str
    shapes: list[dict[str, Any]] = []  # EditorShape data from frontend
    filename: Optional[str] = None  # Override filename for export


class ExportResponse(BaseModel):
    document_id: str
    version_number: int
    page_count: int
    file_size: int
    shape_count: int
    download_url: str
    message: str = "Document exported successfully"
