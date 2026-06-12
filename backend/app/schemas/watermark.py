from pydantic import BaseModel, Field
from typing import Optional


class WatermarkRegion(BaseModel):
    """A detected watermark region in an image."""
    id: int
    type: str = Field(..., description="Type: text, logo, stamp, semi_transparent, pattern, full_overlay")
    label: str = ""
    x: int = Field(..., description="X coordinate in pixels")
    y: int = Field(..., description="Y coordinate in pixels")
    width: int = Field(..., description="Width in pixels")
    height: int = Field(..., description="Height in pixels")
    transparency: float = Field(default=0.5, ge=0, le=1, description="0=opaque, 1=invisible")
    background_complexity: str = "simple"
    confidence: float = Field(default=0.5, ge=0, le=1)


class DetectWatermarkResponse(BaseModel):
    has_watermarks: bool
    watermarks: list[WatermarkRegion] = []
    image_width: int = 0
    image_height: int = 0
    total_watermarks: int = 0
    message: str = ""


class WatermarkToRemove(BaseModel):
    """A single watermark to remove."""
    id: int = 0
    x: int = Field(..., description="X coordinate")
    y: int = Field(..., description="Y coordinate")
    width: int = Field(..., description="Width")
    height: int = Field(..., description="Height")
    type: str = "text"
    transparency: float = 0.5
    background_complexity: str = "simple"


class RemoveWatermarkRequest(BaseModel):
    """Request to remove watermarks from an image."""
    watermarks: list[WatermarkToRemove] = Field(..., min_length=1)
    method: str = "auto"


class RemoveWatermarkResponse(BaseModel):
    success: bool
    image_url: str = ""
    removed_count: int = 0
    message: str = ""
