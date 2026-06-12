from pydantic import BaseModel, Field
from typing import Any, Optional


class FormField(BaseModel):
    id: str = ""
    page: int = 1
    type: str = "text"  # text, checkbox, radio, dropdown, signature, date
    label: str = ""
    name: str = ""
    x: float = 0
    y: float = 0
    width: float = 0
    height: float = 0
    required: bool = False
    options: list[str] = []
    value: str = ""
    detected_by: str = "ai"  # ai, pdf


class FormDetectRequest(BaseModel):
    document_id: str


class FormDetectResponse(BaseModel):
    document_id: str = ""
    fields: list[FormField] = []
    field_count: int = 0
    is_form: bool = False
    detected_by: str = ""


class FormFillRequest(BaseModel):
    document_id: str
    profile_id: str = ""
    field_values: dict[str, str] = {}
    page: int = 1


class FormFillResponse(BaseModel):
    success: bool = False
    filled_count: int = 0
    total_fields: int = 0
    download_url: str = ""
    message: str = ""


class FormFieldValue(BaseModel):
    field_id: str
    value: str


class ProfileCreateRequest(BaseModel):
    name: str = Field(..., description="Profile name (e.g., 'My Info', 'Business Profile')")
    profile_data: dict[str, str] = Field(default_factory=dict)


class ProfileCreateResponse(BaseModel):
    id: str = ""


class ProfileListItem(BaseModel):
    id: str
    name: str


class ProfileDetailResponse(BaseModel):
    id: str
    name: str
    profile_data: dict[str, str] = {}
    created_at: str = ""
