"""
Layout Analysis Schemas — PP-Structure document layout parsing.

Supports detection of tables, titles, text blocks, and figures
within document images, along with table-to-HTML extraction.
"""

from pydantic import BaseModel, Field
from typing import Any


class LayoutElement(BaseModel):
    """A single detected element in the document layout."""

    type: str = Field(description="Element type: table, text, title, figure")
    text: str = Field(default="", description="Extracted text content (for text/title elements)")
    html: str = Field(default="", description="HTML representation (for table elements)")
    bbox: list[float] = Field(default_factory=list, description="Bounding box [x1, y1, x2, y2]")


class LayoutAnalysisRequest(BaseModel):
    """Request to analyze a document's layout structure."""

    document_id: str = Field(description="ID of the document to analyze")
    page: int = Field(default=1, ge=1, description="Page number to analyze (for PDFs)")


class LayoutAnalysisResponse(BaseModel):
    """Response from layout analysis."""

    document_id: str
    page: int
    elements: list[LayoutElement] = []
    full_text: str = ""
    has_tables: bool = False
    element_count: int = 0
    engine_used: str = "pp_structure"
    message: str = ""
