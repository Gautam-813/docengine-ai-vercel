from pydantic import BaseModel, Field
from typing import Any


class AICommandRequest(BaseModel):
    document_id: str
    prompt: str


class AICommandResponse(BaseModel):
    operations: list[dict[str, Any]]
    explanation: str = ""


class AIChatRequest(BaseModel):
    document_id: str
    message: str


class AIChatResponse(BaseModel):
    answer: str
    sources: list[dict[str, Any]] = []
    operations: list[dict[str, Any]] = []


class AISummarizeRequest(BaseModel):
    document_id: str


class AISummarizeResponse(BaseModel):
    summary: str


class AIExplainRequest(BaseModel):
    document_id: str
    query: str = ""


class AIExplainResponse(BaseModel):
    explanation: str
    key_points: list[str] = []
    related_topics: list[str] = []


class AIRewriteRequest(BaseModel):
    document_id: str
    text: str = Field(default="", description="The text to rewrite. Leave empty to rewrite the whole document.")
    style: str = Field(default="professional", description="Target style: professional, simple, academic, concise, creative")


class AIRewriteResponse(BaseModel):
    original: str
    rewritten: str
    changes: list[str] = []


class AITranslateRequest(BaseModel):
    document_id: str
    text: str = ""
    target_language: str = Field(..., description="Target language (e.g., Spanish, French, German)")


class AITranslateResponse(BaseModel):
    original: str
    translated: str
    source_language: str = ""


class AIFindRequest(BaseModel):
    document_id: str
    query: str


class AIFindResponse(BaseModel):
    results: list[dict[str, Any]] = []
    summary: str = ""
