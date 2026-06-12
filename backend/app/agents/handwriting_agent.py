"""
Handwriting Agent - AI-powered handwriting recognition, correction, and processing.

Uses LLMs to:
- Correct common handwriting recognition errors
- Understand context to fix ambiguous characters
- Generate replacement text for handwritten sections
- Summarize handwritten notes
- Clean up [unclear] marked regions
"""

import json
import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class HandwritingAgent:
    """AI agent for handwriting recognition and processing."""

    CORRECTION_SYSTEM_PROMPT = """You are a handwriting recognition specialist. Your task is to review and correct handwriting recognition results.

The text has been extracted from handwriting. Common issues to fix:
1. Ambiguous characters (r/n, u/w, a/o, e/i, etc.)
2. Missing context that would clarify unclear words
3. Words marked as [unclear] - try to determine them from context
4. Run-on words that should be separated
5. Words that should be joined
6. Capitalization errors
7. Numbers that might be misread

For each correction:
- Use the surrounding context to determine the correct word
- Consider common handwriting patterns (looped vs unlooped letters)
- Pay attention to word boundaries
- If truly uncertain, keep the [unclear] marker

Respond in this exact JSON format:
{
  "corrected_text": "the fully corrected text",
  "corrections": [
    {"original": "word", "corrected": "word", "reason": "why this correction was made"}
  ],
  "still_unclear": ["any words that remain unclear"],
  "confidence": 0.95,
  "detected_language": "eng"
}"""

    CONTEXT_CORRECTION_PROMPT = """You are a handwriting analysis expert. Given an entire page of handwritten text, use the context of surrounding words and sentences to improve recognition accuracy.

The extracted text may contain:
- [unclear] markers where words couldn't be read
- Possible misread characters based on handwriting style
- Words that don't make sense in context

Use the full document context to:
1. Fill in [unclear] sections using surrounding context
2. Correct words that don't fit the document's topic
3. Fix character-level misreads based on word patterns
4. Identify proper names, technical terms, and specialized vocabulary

Document Topic Analysis:
- Identify the subject matter from the clear portions of text
- Use domain-specific knowledge to predict unclear words
- Consider common abbreviations and shorthand

Respond in JSON format:
{
  "corrected_text": "the corrected full text",
  "corrections_made": ["list of specific corrections"],
  "document_topic": "inferred topic",
  "confidence": 0.95
}"""

    async def correct_text(self, text: str, use_context: bool = False) -> dict:
        """Correct handwriting recognition errors using AI.

        Args:
            text: The extracted handwritten text to correct
            use_context: If True, uses broader context for correction

        Returns:
            dict with corrected_text, corrections, and metadata
        """
        if not text.strip():
            return {
                "corrected_text": text,
                "corrections": [],
                "still_unclear": [],
                "confidence": 1.0,
            }

        prompt = self.CONTEXT_CORRECTION_PROMPT if use_context else self.CORRECTION_SYSTEM_PROMPT

        try:
            from app.core.config import settings

            if settings.OPENAI_API_KEY:
                return await self._openai_correct(text, prompt)
            elif settings.ANTHROPIC_API_KEY:
                return await self._anthropic_correct(text, prompt)
        except Exception as e:
            logger.error(f"Handwriting correction failed: {e}")

        return {
            "corrected_text": text,
            "corrections": [],
            "still_unclear": [],
            "confidence": 0.5,
        }

    async def _openai_correct(self, text: str, prompt: str) -> dict:
        """Use OpenAI for handwriting correction."""
        from openai import AsyncOpenAI
        from app.core.config import settings

        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL or "gpt-4o",
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": f"Please correct this handwriting recognition output:\n\n{text}"},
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
            "corrections": [],
            "still_unclear": [],
            "confidence": 0.5,
        }

    async def _anthropic_correct(self, text: str, prompt: str) -> dict:
        """Use Anthropic Claude for handwriting correction."""
        from anthropic import AsyncAnthropic
        from app.core.config import settings

        client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        response = await client.messages.create(
            model=settings.ANTHROPIC_MODEL or "claude-3-5-sonnet-20240620",
            max_tokens=4096,
            temperature=0.1,
            system=prompt,
            messages=[
                {"role": "user", "content": f"Please correct this handwriting recognition output:\n\n{text}"},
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
            "corrections": [],
            "still_unclear": [],
            "confidence": 0.5,
        }

    async def detect_style(self, text: str) -> dict:
        """Detect handwriting style characteristics from text analysis.

        Analyzes the structure and patterns in extracted handwriting.
        """
        if not text.strip():
            return {"style": "unknown", "characteristics": []}

        characteristics = []

        # Simple heuristic analysis
        words = text.split()
        avg_word_length = sum(len(w) for w in words) / max(len(words), 1)
        sentences = text.replace("!", ".").replace("?", ".").split(".")
        avg_sentence_length = sum(len(s.split()) for s in sentences if s.strip()) / max(len([s for s in sentences if s.strip()]), 1)

        if avg_word_length > 6:
            characteristics.append("long words")
        if avg_sentence_length > 20:
            characteristics.append("complex sentences")
        if len([w for w in words if w.isupper() and len(w) > 1]) > len(words) * 0.1:
            characteristics.append("frequent capitalization")
        if len([w for w in words if len(w) == 1]) > len(words) * 0.05:
            characteristics.append("short abbreviations common")
        if "[unclear]" in text:
            characteristics.append("has unclear sections")

        return {
            "style": "mixed" if characteristics else "unknown",
            "characteristics": characteristics,
            "avg_word_length": round(avg_word_length, 1),
            "avg_sentence_length": round(avg_sentence_length, 1),
            "word_count": len(words),
        }


# Singleton
handwriting_agent = HandwritingAgent()
