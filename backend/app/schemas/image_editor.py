from pydantic import BaseModel, Field
from typing import Optional


class TextRegion(BaseModel):
    """A detected text region in an image."""
    region_id: int
    text: str
    x: int = Field(..., description="X coordinate in pixels")
    y: int = Field(..., description="Y coordinate in pixels")
    width: int = Field(..., description="Width in pixels")
    height: int = Field(..., description="Height in pixels")
    font_size: str = "medium"
    font_style: str = "printed"
    font_name: str = Field(default="", description="AI-detected font family name")
    font_confidence: str = Field(default="low", description="AI confidence: high, medium, or low")
    text_color: str = "#000000"
    background_type: str = "solid_color"
    background_description: str = ""


class DetectTextRequest(BaseModel):
    """Upload an image file and detect text regions."""


class DetectTextResponse(BaseModel):
    has_text: bool
    text_regions: list[TextRegion] = []
    image_width: int = 0
    image_height: int = 0
    total_regions: int = 0
    message: str = ""


class TextEdit(BaseModel):
    """A single text edit operation."""
    region_id: int
    x: int = 0
    y: int = 0
    width: int = 50
    height: int = 20
    old_text: str = ""
    new_text: str = ""
    text_color: str = "#000000"
    font_family: str = "Arial"
    font_size_pt: int = 16


class EditTextRequest(BaseModel):
    """Edit detected text in an image."""
    edits: list[TextEdit] = Field(..., min_length=1)


class EditTextResponse(BaseModel):
    success: bool
    image_url: str = ""
    edited_regions: int = 0
    message: str = ""


class RemoveTextRequest(BaseModel):
    """Remove text from specified regions."""
    regions: list[TextEdit] = Field(..., min_length=1)


class RemoveTextResponse(BaseModel):
    success: bool
    image_url: str = ""
    removed_regions: int = 0
    message: str = ""


class FontSearchResult(BaseModel):
    """A single font found from Google Fonts search."""
    family: str
    category: str = ""
    variants: list[str] = []
    subsets: list[str] = []
    version: str = ""
    last_modified: str = ""
    download_urls: dict[str, str] = {}
    preview_url: str = ""


class FontSearchRequest(BaseModel):
    """Search for fonts by name."""
    query: str = Field(..., min_length=1, max_length=100)
    exact: bool = False


class FontSearchResponse(BaseModel):
    """Font search results from Google Fonts."""
    query: str
    total: int
    results: list[FontSearchResult] = []
    has_api_key: bool
    message: str = ""
