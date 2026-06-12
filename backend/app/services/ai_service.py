"""
AI Service - orchestrates AI operations across multiple LLM providers.

Supports:
- OpenAI (GPT-4, GPT-4o)
- Anthropic (Claude 3.5 Sonnet)
- Document context building (text extraction, metadata)
- Token usage tracking and credit consumption
"""

import json
import logging
import re
from typing import Optional
from dataclasses import dataclass

from app.core.config import settings

logger = logging.getLogger(__name__)


class AIProviderError(Exception):
    """Custom exception for AI provider errors."""
    pass


class InsufficientCreditsError(AIProviderError):
    """Raised when user has insufficient AI credits."""
    pass


@dataclass
class AIProviderResult:
    content: str
    model: str
    tokens_prompt: int = 0
    tokens_completion: int = 0
    tokens_total: int = 0


# ── Document Context ────────────────────────────────────────────────────────

class DocumentContextBuilder:
    """Builds context from document content for AI prompts."""

    MAX_TEXT_LENGTH = 50_000  # Max chars to include in context

    @staticmethod
    def build(document_text: str, metadata: dict = None) -> str:
        """Build a structured context string from document content."""
        meta = metadata or {}

        parts = ["<document_context>"]
        if meta.get("filename"):
            parts.append(f"<filename>{meta['filename']}</filename>")
        if meta.get("page_count"):
            parts.append(f"<page_count>{meta['page_count']}</page_count>")
        if meta.get("document_type"):
            parts.append(f"<type>{meta['document_type']}</type>")

        # Truncate text if needed
        text = document_text
        if len(text) > DocumentContextBuilder.MAX_TEXT_LENGTH:
            text = text[:DocumentContextBuilder.MAX_TEXT_LENGTH]
            parts.append("<text truncated='true'>")
        else:
            parts.append("<text>")
        parts.append(text)
        parts.append("</text>")
        parts.append("</document_context>")

        return "\n".join(parts)

    @staticmethod
    def build_chat_context(
        document_text: str,
        metadata: dict,
        message_history: list,
    ) -> list[dict]:
        """Build a chat message list with system prompt, context, and history."""
        context_xml = DocumentContextBuilder.build(document_text, metadata)

        system_prompt = f"""You are DocEngine AI, an intelligent document assistant integrated into a document editing platform. You help users understand, analyze, and modify their documents.

Your capabilities:
- Answer questions about document content
- Summarize documents
- Explain concepts in the document
- Rewrite and improve text
- Translate content
- Generate edit operations (replace text, insert text, delete text)

{document_text and f"Here is the current document context:\n\n{context_xml}" or "The user hasn't opened a document yet, but you can still answer general questions."}

When the user asks you to modify the document:
1. Understand what they want to change
2. Generate precise edit operations (replace, insert, delete)
3. Return operations as structured JSON within <operation> tags

Format for edit operations:
<operation type="replace_text">
  {{"page": 1, "old_text": "text to replace", "new_text": "replacement text"}}
</operation>
<operation type="insert_text">
  {{"page": 1, "after_text": "text after which to insert", "new_text": "text to insert"}}
</operation>

Always be helpful, accurate, and concise."""

        messages = [{"role": "system", "content": system_prompt}]

        # Add message history (limited to last 10)
        for msg in message_history[-10:]:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role in ("user", "assistant"):
                messages.append({"role": role, "content": content})

        return messages


# ── LLM Providers ───────────────────────────────────────────────────────────

class OpenAIProvider:
    """OpenAI (GPT-4, GPT-4o) provider."""

    def __init__(self):
        self.api_key = settings.OPENAI_API_KEY
        self.model = settings.OPENAI_MODEL or "gpt-4o"

    async def chat(self, messages: list[dict], temperature: float = 0.7) -> AIProviderResult:
        """Send a chat completion request to OpenAI."""
        if not self.api_key:
            raise AIProviderError("OpenAI API key not configured")

        try:
            from openai import AsyncOpenAI

            client = AsyncOpenAI(api_key=self.api_key)
            response = await client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
            )

            choice = response.choices[0]
            return AIProviderResult(
                content=choice.message.content or "",
                model=self.model,
                tokens_prompt=response.usage.prompt_tokens if response.usage else 0,
                tokens_completion=response.usage.completion_tokens if response.usage else 0,
                tokens_total=response.usage.total_tokens if response.usage else 0,
            )
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            raise AIProviderError(f"OpenAI request failed: {str(e)}")


class AnthropicProvider:
    """Anthropic (Claude) provider."""

    def __init__(self):
        self.api_key = settings.ANTHROPIC_API_KEY
        self.model = settings.ANTHROPIC_MODEL or "claude-3-5-sonnet-20240620"

    async def chat(self, messages: list[dict], temperature: float = 0.7) -> AIProviderResult:
        """Send a chat completion request to Anthropic."""
        if not self.api_key:
            raise AIProviderError("Anthropic API key not configured")

        try:
            from anthropic import AsyncAnthropic

            client = AsyncAnthropic(api_key=self.api_key)

            # Extract system message
            system_msg = None
            api_messages = []
            for msg in messages:
                if msg["role"] == "system":
                    system_msg = msg["content"]
                else:
                    api_messages.append({"role": msg["role"], "content": msg["content"]})

            create_params = {
                "model": self.model,
                "messages": api_messages,
                "max_tokens": 4096,
                "temperature": temperature,
            }
            if system_msg:
                create_params["system"] = system_msg

            response = await client.messages.create(**create_params)

            content = ""
            for block in response.content:
                if hasattr(block, "text"):
                    content += block.text

            return AIProviderResult(
                content=content,
                model=self.model,
                tokens_prompt=response.usage.input_tokens if response.usage else 0,
                tokens_completion=response.usage.output_tokens if response.usage else 0,
                tokens_total=(response.usage.input_tokens + response.usage.output_tokens) if response.usage else 0,
            )
        except Exception as e:
            logger.error(f"Anthropic API error: {e}")
            raise AIProviderError(f"Anthropic request failed: {str(e)}")


# ── Main AI Service ─────────────────────────────────────────────────────────

class AIService:
    """Service for AI operations (OpenAI, Anthropic, etc.)."""

    PROVIDER_OPENAI = "openai"
    PROVIDER_ANTHROPIC = "anthropic"

    def __init__(self):
        self._openai: Optional[OpenAIProvider] = None
        self._anthropic: Optional[AnthropicProvider] = None

    def _get_provider(self, provider: str = "auto"):
        """Get the appropriate LLM provider.

        Priority: explicit provider > OpenAI > Anthropic.
        """
        if provider == self.PROVIDER_OPENAI:
            if not self._openai:
                self._openai = OpenAIProvider()
            return self._openai

        if provider == self.PROVIDER_ANTHROPIC:
            if not self._anthropic:
                self._anthropic = AnthropicProvider()
            return self._anthropic

        # Auto: prefer OpenAI, fall back to Anthropic
        if settings.OPENAI_API_KEY:
            if not self._openai:
                self._openai = OpenAIProvider()
            return self._openai

        if settings.ANTHROPIC_API_KEY:
            if not self._anthropic:
                self._anthropic = AnthropicProvider()
            return self._anthropic

        raise AIProviderError("No AI provider configured. Set OPENAI_API_KEY or ANTHROPIC_API_KEY.")

    async def execute_command(
        self,
        prompt: str,
        document_text: str,
        metadata: dict = None,
    ) -> dict:
        """Execute an AI command and return operations.

        The AI analyzes the prompt in context of the document and generates
        structured edit operations.
        """
        context = DocumentContextBuilder.build(document_text, metadata or {})

        messages = [
            {
                "role": "system",
                "content": f"""You are DocEngine AI, an intelligent document editing assistant.

Your task is to understand the user's command and generate precise edit operations.

Document context:
{context}

Respond with a JSON object containing:
- "explanation": A brief explanation of what you'll do
- "operations": An array of operation objects, each with:
  - "type": "replace_text" | "insert_text" | "delete_text" | "format_text"
  - "page": page number (1-indexed)
  - "old_text": text to find (for replace/delete)
  - "new_text": replacement text (for replace/insert)
  - "reason": why this change is needed

Only return valid JSON. No markdown formatting.""",
            },
            {"role": "user", "content": prompt},
        ]

        provider = self._get_provider()
        result = await provider.chat(messages, temperature=0.3)

        # Parse the response for operations
        try:
            parsed = json.loads(result.content)
        except json.JSONDecodeError:
            # Try to extract JSON from the response
            json_match = re.search(r"\{.*\}", result.content, re.DOTALL)
            if json_match:
                try:
                    parsed = json.loads(json_match.group(0))
                except json.JSONDecodeError:
                    parsed = {"explanation": result.content, "operations": []}
            else:
                parsed = {"explanation": result.content, "operations": []}

        return {
            "explanation": parsed.get("explanation", ""),
            "operations": parsed.get("operations", []),
            "model": result.model,
            "tokens": result.tokens_total,
        }

    async def chat(
        self,
        message: str,
        document_text: str,
        metadata: dict = None,
        message_history: list = None,
    ) -> dict:
        """Chat with document context.

        Returns the AI's response and any relevant sources.
        """
        history = message_history or []
        messages = DocumentContextBuilder.build_chat_context(
            document_text, metadata or {}, history
        )

        # Add the current user message
        messages.append({"role": "user", "content": message})

        provider = self._get_provider()
        result = await provider.chat(messages)

        # Extract operations from the response
        operations = []
        op_pattern = re.compile(
            r"<operation\s+type=[\"']([^\"']+)[\"']>\s*(.*?)\s*</operation>",
            re.DOTALL,
        )
        for match in op_pattern.finditer(result.content):
            op_type = match.group(1)
            try:
                op_data = json.loads(match.group(2))
                op_data["type"] = op_type
                operations.append(op_data)
            except json.JSONDecodeError:
                pass

        return {
            "answer": result.content,
            "operations": operations,
            "model": result.model,
            "tokens": result.tokens_total,
        }

    async def summarize(
        self,
        document_text: str,
        metadata: dict = None,
    ) -> dict:
        """Summarize a document."""
        context = DocumentContextBuilder.build(document_text, metadata or {})

        messages = [
            {
                "role": "system",
                "content": "You are a document summary assistant. Provide a clear, concise summary of the document. Include key points, main ideas, and important details. Format the summary with sections if appropriate.",
            },
            {
                "role": "user",
                "content": f"Please summarize this document:\n\n{context}",
            },
        ]

        provider = self._get_provider()
        result = await provider.chat(messages, temperature=0.5)

        return {
            "summary": result.content,
            "model": result.model,
            "tokens": result.tokens_total,
        }

    async def explain(
        self,
        document_text: str,
        metadata: dict = None,
        query: str = "",
    ) -> dict:
        """Explain a document or specific section in detail.

        Breaks down concepts, provides context, and identifies key points.
        """
        context = DocumentContextBuilder.build(document_text, metadata or {})

        if query:
            user_prompt = f"""Explain this part of the document in detail:

Query: {query}

Document context:
{context}

Provide:
1. A clear explanation
2. Key points (as a JSON array)
3. Related topics (as a JSON array)

Respond in this JSON format:
{{
  "explanation": "detailed explanation",
  "key_points": ["point 1", "point 2"],
  "related_topics": ["topic 1", "topic 2"]
}}"""
        else:
            user_prompt = f"""Explain this document in detail:

{context}

Provide:
1. A comprehensive explanation of what this document is about
2. Key points (as a JSON array)
3. Related topics (as a JSON array)

Respond in this JSON format:
{{
  "explanation": "detailed explanation",
  "key_points": ["point 1", "point 2"],
  "related_topics": ["topic 1", "topic 2"]
}}"""

        messages = [
            {
                "role": "system",
                "content": "You are a document analysis assistant. Provide clear, insightful explanations of document content. Always respond in valid JSON format with explanation, key_points, and related_topics fields.",
            },
            {"role": "user", "content": user_prompt},
        ]

        provider = self._get_provider()
        result = await provider.chat(messages, temperature=0.4)

        try:
            parsed = json.loads(result.content)
        except json.JSONDecodeError:
            json_match = re.search(r"\{.*\}", result.content, re.DOTALL)
            if json_match:
                try:
                    parsed = json.loads(json_match.group(0))
                except json.JSONDecodeError:
                    parsed = {"explanation": result.content, "key_points": [], "related_topics": []}
            else:
                parsed = {"explanation": result.content, "key_points": [], "related_topics": []}

        return {
            "explanation": parsed.get("explanation", result.content),
            "key_points": parsed.get("key_points", []),
            "related_topics": parsed.get("related_topics", []),
            "model": result.model,
            "tokens": result.tokens_total,
        }

    async def rewrite(
        self,
        text: str,
        style: str = "professional",
        document_text: str = "",
        metadata: dict = None,
    ) -> dict:
        """Rewrite text in a specified style.

        Styles: professional, simple, academic, concise, creative
        """
        style_guides = {
            "professional": "Rewrite this professionally. Use formal language, precise terminology, and maintain a business-appropriate tone.",
            "simple": "Rewrite this in simple, easy-to-understand language. Use short sentences and common words. Aim for a reading level suitable for a general audience.",
            "academic": "Rewrite this in academic style. Use formal language, appropriate terminology, and structured arguments suitable for scholarly work.",
            "concise": "Rewrite this to be as concise as possible. Cut unnecessary words while preserving all key information. Use bullet points if helpful.",
            "creative": "Rewrite this creatively. Use vivid language, metaphors, and engaging prose while preserving the original meaning.",
        }

        style_guide = style_guides.get(style, style_guides["professional"])

        context = DocumentContextBuilder.build(document_text, metadata or {}) if document_text else "No document context available."

        messages = [
            {
                "role": "system",
                "content": f"""You are a professional writing assistant. Your task is to rewrite text according to the requested style.

{style_guide}

Document context for reference:
{context}

Respond in this exact JSON format:
{{
  "rewritten": "the rewritten text here",
  "changes": ["change 1", "change 2"]
}}

In the changes array, list the key differences between the original and rewritten versions.""",
            },
            {"role": "user", "content": f"Please rewrite this text in {style} style:\n\n{text}"},
        ]

        provider = self._get_provider()
        result = await provider.chat(messages, temperature=0.7)

        try:
            parsed = json.loads(result.content)
        except json.JSONDecodeError:
            json_match = re.search(r"\{.*\}", result.content, re.DOTALL)
            if json_match:
                try:
                    parsed = json.loads(json_match.group(0))
                except json.JSONDecodeError:
                    parsed = {"rewritten": result.content, "changes": []}
            else:
                parsed = {"rewritten": result.content, "changes": []}

        return {
            "rewritten": parsed.get("rewritten", result.content),
            "changes": parsed.get("changes", []),
            "model": result.model,
            "tokens": result.tokens_total,
        }

    async def translate(
        self,
        text: str,
        target_language: str,
        document_text: str = "",
        metadata: dict = None,
    ) -> dict:
        """Translate text to a target language."""
        context = DocumentContextBuilder.build(document_text, metadata or {}) if document_text else "No document context available."

        messages = [
            {
                "role": "system",
                "content": f"""You are a professional translator. Translate the provided text to {target_language}.

Guidelines:
- Maintain the original meaning and tone
- Preserve formatting, bullet points, and structure
- Keep technical terms accurate
- Adapt idioms and cultural references appropriately
- For context, here is the document the text comes from:
{context}

Respond in this exact JSON format:
{{
  "translated": "the translated text here",
  "source_language": "detected source language"
}}""",
            },
            {"role": "user", "content": f"Translate this text to {target_language}:\n\n{text}"},
        ]

        provider = self._get_provider()
        result = await provider.chat(messages, temperature=0.3)

        try:
            parsed = json.loads(result.content)
        except json.JSONDecodeError:
            json_match = re.search(r"\{.*\}", result.content, re.DOTALL)
            if json_match:
                try:
                    parsed = json.loads(json_match.group(0))
                except json.JSONDecodeError:
                    parsed = {"translated": result.content, "source_language": ""}
            else:
                parsed = {"translated": result.content, "source_language": ""}

        return {
            "translated": parsed.get("translated", result.content),
            "source_language": parsed.get("source_language", ""),
            "model": result.model,
            "tokens": result.tokens_total,
        }

    async def find_information(
        self,
        query: str,
        document_text: str,
        metadata: dict = None,
    ) -> dict:
        """Find specific information in a document using AI."""
        context = DocumentContextBuilder.build(document_text, metadata or {})

        messages = [
            {
                "role": "system",
                "content": """You are a document search assistant. Your task is to find specific information in the document and return it with relevant context.

For each finding, include:
- The relevant text excerpt
- The page number (if available)
- A brief explanation of relevance

Respond in this exact JSON format:
{{
  "results": [
    {{
      "text": "exact relevant text",
      "page": 1,
      "relevance": "why this matches the query",
      "location": { "start": 0, "end": 100 } or null
    }}
  ],
  "summary": "brief summary of findings"
}}

If nothing relevant is found, return an empty results array with a summary saying so.""",
            },
            {"role": "user", "content": f"Find information about this query in the document:\n\nQuery: {query}\n\nDocument:\n{context}"},
        ]

        provider = self._get_provider()
        result = await provider.chat(messages, temperature=0.3)

        try:
            parsed = json.loads(result.content)
        except json.JSONDecodeError:
            json_match = re.search(r"\{.*\}", result.content, re.DOTALL)
            if json_match:
                try:
                    parsed = json.loads(json_match.group(0))
                except json.JSONDecodeError:
                    parsed = {"results": [], "summary": result.content}
            else:
                parsed = {"results": [], "summary": result.content}

        return {
            "results": parsed.get("results", []),
            "summary": parsed.get("summary", ""),
            "model": result.model,
            "tokens": result.tokens_total,
        }

    async def extract_text(
        self,
        content: bytes,
        filename: str,
    ) -> str:
        """Extract text content from a PDF for AI context."""
        try:
            import fitz

            doc = fitz.open(stream=content, filetype="pdf")
            text_parts = []

            for page_num in range(doc.page_count):
                page = doc[page_num]
                text = page.get_text().strip()
                if text:
                    text_parts.append(f"--- Page {page_num + 1} ---\n{text}")

            doc.close()
            return "\n\n".join(text_parts)

        except Exception as e:
            logger.warning(f"Text extraction failed for AI: {e}")
            return ""


# Singleton
ai_service = AIService()
