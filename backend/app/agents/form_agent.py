"""
Form Agent - AI-powered form field detection and auto-fill.

Uses AI to:
- Analyze document structure to identify form fields
- Map detected fields to common profile fields
- Validate filled values against field types
- Generate smart field suggestions
"""

import json
import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class FormAgent:
    """AI agent for form field detection and auto-fill."""

    FIELD_MAPPING_PROMPT = """You are a form field mapping specialist. Given a list of detected form fields, map each one to the most appropriate standard profile field.

Common profile fields:
- full_name, first_name, last_name
- email, phone, address, city, state, zip_code, country
- company_name, job_title, department
- website, linkedin_url
- signature, date

For each detected field, determine:
1. The best matching profile field key
2. The confidence of the match (0.0-1.0)
3. Any alternative matches

Respond in this JSON format:
{
  "mappings": [
    {
      "field_label": "Full Name:",
      "profile_key": "full_name",
      "confidence": 0.95,
      "field_type": "text"
    }
  ],
  "suggested_profile_fields": ["full_name", "email", "phone"],
  "unmapped_labels": ["Custom Field 1"]
}"""

    FIELD_VALIDATION_PROMPT = """You are a form data validation specialist. Given a form field and a value to fill, validate that the value is appropriate for the field.

Consider:
1. Data type matching (text, number, email, phone, date)
2. Format requirements (e.g., email format, phone format)
3. Length constraints
4. Character restrictions

Respond in this JSON format:
{
  "valid": true/false,
  "issues": ["list of any issues found"],
  "suggested_fix": "corrected value if needed",
  "confidence": 0.95
}"""

    async def map_fields_to_profile(self, fields: list[dict]) -> dict:
        """Map detected form fields to standard profile fields using AI.

        Args:
            fields: List of detected form field dicts

        Returns:
            dict with mappings, suggested_profile_fields, unmapped_labels
        """
        if not fields:
            return {"mappings": [], "suggested_profile_fields": [], "unmapped_labels": []}

        # First try heuristic matching (fast, no API cost)
        heuristic_result = self._heuristic_map(fields)

        # If AI is available, enhance with AI mapping
        try:
            from app.core.config import settings

            if settings.OPENAI_API_KEY or settings.ANTHROPIC_API_KEY:
                enhanced = await self._ai_enhance_mapping(fields, heuristic_result)
                if enhanced:
                    return enhanced
        except Exception as e:
            logger.warning(f"AI field mapping failed, using heuristic: {e}")

        return heuristic_result

    def _heuristic_map(self, fields: list[dict]) -> dict:
        """Map fields using keyword heuristics."""
        profile_keywords = {
            "full_name": ["full name", "name", "your name", "applicant name"],
            "first_name": ["first name", "first", "given name"],
            "last_name": ["last name", "surname", "family name", "last"],
            "email": ["email", "e-mail", "email address", "mail"],
            "phone": ["phone", "telephone", "phone number", "tel", "mobile", "cell phone"],
            "address": ["address", "street", "street address", "mailing address", "residence"],
            "address_line2": ["apt", "suite", "unit", "apartment"],
            "city": ["city", "town", "city/town"],
            "state": ["state", "province", "region", "state/province"],
            "zip_code": ["zip", "zip code", "postal code", "postcode", "zip/postal"],
            "country": ["country", "nation"],
            "company_name": ["company", "organization", "employer", "business", "company name"],
            "job_title": ["title", "position", "job title", "role"],
            "department": ["department", "dept"],
            "website": ["website", "url", "web", "web page"],
            "date": ["date", "today's date", "signature date", "date signed"],
            "signature": ["signature", "sign", "sign here", "x"],
            "ssn": ["ssn", "social security", "tax id"],
            "driver_license": ["driver license", "driver's license", "drivers license", "dl"],
            "passport": ["passport", "passport number", "passport #"],
        }

        mappings = []
        suggested_fields = set()
        unmapped_labels = []

        for field in fields:
            label = field.get("label", "").lower().strip()
            matched = False

            for profile_key, keywords in profile_keywords.items():
                if any(kw in label for kw in keywords):
                    mappings.append({
                        "field_label": field.get("label", ""),
                        "profile_key": profile_key,
                        "confidence": 0.85,
                        "field_type": field.get("type", "text"),
                    })
                    suggested_fields.add(profile_key)
                    matched = True
                    break

            if not matched:
                unmapped_labels.append(field.get("label", ""))

        return {
            "mappings": mappings,
            "suggested_profile_fields": list(suggested_fields),
            "unmapped_labels": unmapped_labels,
        }

    async def _ai_enhance_mapping(self, fields: list[dict], heuristic: dict) -> Optional[dict]:
        """Use AI to enhance or validate heuristic field mappings."""
        from app.core.config import settings

        text_input = json.dumps([{
            "label": f.get("label", ""),
            "type": f.get("type", "text"),
        } for f in fields])

        if settings.OPENAI_API_KEY:
            from openai import AsyncOpenAI

            client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            response = await client.chat.completions.create(
                model=settings.OPENAI_MODEL or "gpt-4o",
                messages=[
                    {"role": "system", "content": self.FIELD_MAPPING_PROMPT},
                    {"role": "user", "content": f"Map these form fields:\n\n{text_input}"},
                ],
                max_tokens=2000,
                temperature=0.1,
            )

            content = response.choices[0].message.content or ""
            json_match = re.search(r"\{.*\}", content, re.DOTALL)
            if json_match:
                try:
                    return json.loads(json_match.group(0))
                except json.JSONDecodeError:
                    pass

        return heuristic

    async def validate_field_value(self, field_type: str, field_label: str, value: str) -> dict:
        """Validate a value against the expected field type using AI."""
        try:
            from app.core.config import settings

            if not settings.OPENAI_API_KEY and not settings.ANTHROPIC_API_KEY:
                # Basic validation without AI
                return self._basic_validate(field_type, value)

            from openai import AsyncOpenAI

            client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            response = await client.chat.completions.create(
                model=settings.OPENAI_MODEL or "gpt-4o",
                messages=[
                    {"role": "system", "content": self.FIELD_VALIDATION_PROMPT},
                    {
                        "role": "user",
                        "content": f"Validate this form field value:\n\nField Label: {field_label}\nField Type: {field_type}\nValue: {value}",
                    },
                ],
                max_tokens=500,
                temperature=0.1,
            )

            content = response.choices[0].message.content or ""
            json_match = re.search(r"\{.*\}", content, re.DOTALL)
            if json_match:
                try:
                    return json.loads(json_match.group(0))
                except json.JSONDecodeError:
                    pass

        except Exception as e:
            logger.warning(f"AI field validation failed: {e}")

        return self._basic_validate(field_type, value)

    def _basic_validate(self, field_type: str, value: str) -> dict:
        """Basic field validation without AI."""
        issues = []

        if not value.strip():
            issues.append("Value is empty")

        if field_type == "email":
            if "@" not in value or "." not in value.split("@")[-1]:
                issues.append("Invalid email format")
        elif field_type == "phone":
            digits = sum(1 for c in value if c.isdigit())
            if digits < 7 or digits > 15:
                issues.append("Invalid phone number length")
        elif field_type == "date":
            import re as regex
            if not regex.match(r"^\d{1,4}[-/]\d{1,2}[-/]\d{1,4}$", value.strip()):
                issues.append("Invalid date format (expected MM/DD/YYYY or YYYY-MM-DD)")

        return {
            "valid": len(issues) == 0,
            "issues": issues,
            "confidence": 0.8,
        }

    async def generate_field_suggestions(self, fields: list[dict], profile_data: dict) -> list[dict]:
        """Generate auto-fill suggestions by matching fields to profile data.

        Args:
            fields: Detected form fields
            profile_data: User's saved profile data (key-value pairs)

        Returns:
            List of suggested fill operations
        """
        suggestions = []

        # Get field-to-profile mappings
        mapping_result = await self.map_fields_to_profile(fields)
        mappings = mapping_result.get("mappings", [])

        # Build a reverse lookup: profile_key -> field
        profile_to_field = {}
        for m in mappings:
            profile_key = m.get("profile_key", "")
            if profile_key:
                profile_to_field[profile_key] = m

        # Match profile data to fields
        for profile_key, value in profile_data.items():
            if profile_key in profile_to_field:
                mapping = profile_to_field[profile_key]
                field = next(
                    (f for f in fields if f.get("label", "").lower().strip() == mapping.get("field_label", "").lower().strip()),
                    None,
                )
                if field and value:
                    suggestions.append({
                        "field_id": field.get("id", ""),
                        "field_label": field.get("label", ""),
                        "profile_field": profile_key,
                        "value": value,
                        "confidence": mapping.get("confidence", 0.5),
                    })

        return suggestions


# Singleton
form_agent = FormAgent()
