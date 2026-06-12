"""
Docling Schemas — IBM Watson Docling document conversion.

Converts PDFs, DOCX, PPTX, XLSX, images, and HTML into
Markdown, JSON, or HTML for AI processing pipelines.
"""

from pydantic import BaseModel, Field
from typing import Optional, Any


class DoclingConvertRequest(BaseModel):
    """Request to convert a document using Docling."""

    document_id: str = Field(description="ID of the document to convert")
    output_format: str = Field(
        default="markdown",
        description="Output format: markdown, json, html",
    )


class DoclingMetadata(BaseModel):
    """Metadata about the converted document."""

    title: str = ""
    format: str = ""
    pages: int = 0


class DoclingMarkdownResponse(BaseModel):
    """Response from Docling Markdown conversion."""

    document_id: str
    markdown: str = ""
    page_count: int = 0
    filename: str = ""
    metadata: DoclingMetadata = Field(default_factory=DoclingMetadata)
    engine_used: str = "docling"
    message: str = ""


class DoclingJsonResponse(BaseModel):
    """Response from Docling JSON conversion."""

    document_id: str
    json: dict[str, Any] = Field(default_factory=dict)
    markdown: str = ""
    filename: str = ""
    engine_used: str = "docling"
    message: str = ""


class DoclingHtmlResponse(BaseModel):
    """Response from Docling HTML conversion."""

    document_id: str
    html: str = ""
    filename: str = ""
    engine_used: str = "docling"
    message: str = ""
