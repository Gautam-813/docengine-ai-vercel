"""
OCR Agent - AI-enhanced OCR processing and text correction.

Uses LLM capabilities to:
- Improve OCR accuracy by correcting common OCR errors
- Detect document structure (headings, paragraphs, tables)
- Classify document type from content
- Fill in missing text using context
"""

import json
import logging
import re
from typing import Optional

logger = logging.getLogger(__name__)


class OCRAgent:
    """AI agent for OCR processing and text enhancement."""

    CORRECTION_SYSTEM_PROMPT = """You are an OCR text correction specialist. Your task is to review and improve OCR-extracted text.

Common OCR errors to fix:
- Confusing similar characters (O/0, l/1, rn/m, etc.)
- Missing punctuation or spaces
- Broken words that should be joined
- Words that should be separated
- Numbers that are incorrectly transcribed
- Special characters that are wrong

Guidelines:
1. Fix obvious OCR errors while preserving the original meaning
2. Maintain the original document structure and formatting
3. Do NOT rewrite or rephrase content - only fix OCR mistakes
4. If the text appears correct, leave it as-is
5. Note any uncertain corrections

Respond in this JSON format:
{
  "corrected_text": "the corrected text",
  "corrections_made": [
    {"original": "w0rd", "corrected": "word", "reason": "OCR misread '0' as 'o'"}
  ],
  "uncertain_regions": ["any text you're unsure about"],
  "structure": "paragraph|list|table|mixed",
  "has_issues": true/false
}"""

    async def correct_text(self, text: str) -> dict:
        """Correct common OCR errors using AI.

        Args:
            text: Raw OCR-extracted text

        Returns:
            dict with corrected_text, corrections_made, structure
        """
        if not text.strip():
            return {
                "corrected_text": text,
                "corrections_made": [],
                "structure": "unknown",
                "has_issues": False,
            }

        try:
            from app.core.config import settings

            if not settings.OPENAI_API_KEY and not settings.ANTHROPIC_API_KEY:
                logger.warning("No AI provider configured for OCR correction")
                return {
                    "corrected_text": text,
                    "corrections_made": [],
                    "structure": "unknown",
                    "has_issues": False,
                }

            corrected = await self._call_llm_for_correction(text)
            return corrected

        except Exception as e:
            logger.error(f"OCR text correction failed: {e}")
            return {
                "corrected_text": text,
                "corrections_made": [],
                "structure": "unknown",
                "has_issues": False,
            }

    async def _call_llm_for_correction(self, text: str) -> dict:
        """Call LLM for OCR text correction."""
        from app.core.config import settings

        if settings.OPENAI_API_KEY:
            return await self._openai_correct(text)

        if settings.ANTHROPIC_API_KEY:
            return await self._anthropic_correct(text)

        return {"corrected_text": text, "corrections_made": [], "structure": "unknown", "has_issues": False}

    async def _openai_correct(self, text: str) -> dict:
        """Use OpenAI for OCR correction."""
        from openai import AsyncOpenAI
        from app.core.config import settings

        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL or "gpt-4o",
            messages=[
                {"role": "system", "content": self.CORRECTION_SYSTEM_PROMPT},
                {"role": "user", "content": f"Please correct any OCR errors in this text:\n\n{text}"},
            ],
            max_tokens=4096,
            temperature=0.1,
        )

        content = response.choices[0].message.content or ""
        json_match = re.search(r"\{.*\}", content, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(0))
            except json.JSONDecodeError:
                pass

        return {
            "corrected_text": content.replace("```json", "").replace("```", "").strip(),
            "corrections_made": [],
            "structure": "unknown",
            "has_issues": False,
        }

    async def _anthropic_correct(self, text: str) -> dict:
        """Use Anthropic for OCR correction."""
        from anthropic import AsyncAnthropic
        from app.core.config import settings

        client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        response = await client.messages.create(
            model=settings.ANTHROPIC_MODEL or "claude-3-5-sonnet-20240620",
            max_tokens=4096,
            temperature=0.1,
            system=self.CORRECTION_SYSTEM_PROMPT,
            messages=[
                {"role": "user", "content": f"Please correct any OCR errors in this text:\n\n{text}"},
            ],
        )

        content = ""
        for block in response.content:
            if hasattr(block, "text"):
                content += block.text

        json_match = re.search(r"\{.*\}", content, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(0))
            except json.JSONDecodeError:
                pass

        return {
            "corrected_text": content.replace("```json", "").replace("```", "").strip(),
            "corrections_made": [],
            "structure": "unknown",
            "has_issues": False,
        }

    async def detect_structure(self, text: str) -> dict:
        """Detect document structure from OCR text."""
        lines = text.strip().split("\n")
        lines = [l for l in lines if l.strip()]

        if not lines:
            return {"type": "empty", "has_tables": False, "has_lists": False, "heading_count": 0}

        # Simple heuristic structure detection
        heading_count = 0
        list_items = 0
        table_rows = 0

        for line in lines:
            stripped = line.strip()
            # Detect potential headings (short, no period, often all caps)
            if len(stripped) < 100 and len(stripped) > 3:
                if stripped.isupper() or (stripped[0].isupper() and not stripped.endswith(".")):
                    heading_count += 1
            # Detect list items
            if stripped.startswith("-") or stripped.startswith("*") or stripped.startswith("•"):
                list_items += 1
            elif re.match(r"^\d+[\.\)]", stripped):
                list_items += 1
            # Detect table rows (multiple pipe or tab characters)
            if stripped.count("|") >= 2 or stripped.count("\t") >= 2:
                table_rows += 1

        return {
            "type": "table" if table_rows > 2 else "list" if list_items > 2 else "paragraph",
            "has_tables": table_rows > 2,
            "has_lists": list_items > 2,
            "heading_count": heading_count,
            "total_lines": len(lines),
        }


# Singleton
ocr_agent = OCRAgent()
