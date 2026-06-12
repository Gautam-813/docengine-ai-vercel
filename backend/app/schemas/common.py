from pydantic import BaseModel
from typing import Any, Optional


class ErrorResponse(BaseModel):
    error: str
    message: str
    code: str


class JobResponse(BaseModel):
    job_id: str
    status: str = "queued"


class JobStatusResponse(BaseModel):
    status: str
    download_url: Optional[str] = None


class OperationRequest(BaseModel):
    document_id: str
    type: str
    data: dict[str, Any]


class OperationResponse(BaseModel):
    success: bool = True
