"""
Watermark Agent - AI-powered watermark and logo detection and removal from images.

Uses AI vision to:
- Detect watermarks, logos, and unwanted overlays in images
- Classify watermark type (text, logo, semi-transparent, pattern)
- Remove watermarks using advanced OpenCV inpainting

Works with:
- OpenAI GPT-4o Vision (detection)
- Anthropic Claude Vision (detection)
- OpenCV inpainting (multiple algorithms) + Pillow
"""

import io
import json
import logging
import base64
import re
from typing import Optional

logger = logging.getLogger(__name__)


class WatermarkError(Exception):
    """Custom exception for watermark processing errors."""
    pass


class WatermarkAgent:
    """AI agent for detecting and removing watermarks from images."""

    DETECTION_SYSTEM_PROMPT = """You are a watermark and logo detection specialist. Analyze the provided image and identify ALL watermarks, logos, stamps, text overlays, or any unwanted elements that should be removed.

For each watermark/logo you find, return:
1. The exact coordinates as percentages of image dimensions (0-1)
2. The type of watermark (text, logo, stamp, semi_transparent, pattern, full_overlay)
3. An estimate of how transparent the watermark is (0 = fully opaque, 1 = barely visible)
4. How complex the background is behind the watermark (simple, textured, complex_scene)

Guidelines:
- Look for repeated elements (common for watermarks)
- Look for semi-transparent overlays in corners
- Look for logos or branding marks
- Look for text overlays (e.g., "SAMPLE", "DRAFT", "WATERMARK")
- Look for stamps or seals
- Report the full bounding box of each watermark
- Be precise with coordinates
- Group elements that belong to the same watermark

Respond in this exact JSON format:
{
  "watermarks": [
    {
      "id": 1,
      "type": "text|logo|stamp|semi_transparent|pattern|full_overlay",
      "label": "description of what this is",
      "x_pct": 0.75,
      "y_pct": 0.05,
      "width_pct": 0.2,
      "height_pct": 0.08,
      "transparency": 0.5,
      "background_complexity": "simple|textured|complex_scene",
      "confidence": 0.95
    }
  ],
  "image_width": 800,
  "image_height": 600,
  "total_watermarks": 1,
  "has_watermarks": true
}

If no watermarks are found, return {"has_watermarks": false, "watermarks": [], "total_watermarks": 0}.
"""

    REMOVAL_SYSTEM_PROMPT = """You are a watermark removal quality inspector. Given an image with a watermark removed, analyze the result and provide feedback on quality.

Rate the result from 1-5:
5 = Perfect - no trace of watermark, background looks natural
4 = Good - very minor artifacts, barely noticeable
3 = Acceptable - some artifacts visible but watermark is gone
2 = Poor - visible artifacts or watermark remnants
1 = Failed - watermark still clearly visible or image is damaged

Respond in this JSON format:
{
  "quality_score": 4,
  "issues": ["slight blur in top-right corner"],
  "suggestions": ["try a larger inpaint radius for transparency watermarks"]
}
"""

    async def detect_watermarks(self, image_bytes: bytes) -> dict:
        """Detect all watermarks and logos in an image using AI vision.

        Args:
            image_bytes: Raw image bytes (JPEG, PNG, etc.)

        Returns:
            dict with watermarks list, image dimensions, has_watermarks
        """
        try:
            return await self._vision_detect(image_bytes)
        except Exception as e:
            logger.error(f"Watermark detection failed: {e}")
            return {
                "has_watermarks": False,
                "watermarks": [],
                "image_width": 0,
                "image_height": 0,
                "total_watermarks": 0,
            }

    async def _vision_detect(self, image_bytes: bytes) -> dict:
        """Send image to vision AI for watermark detection."""
        from app.core.config import settings

        if settings.OPENAI_API_KEY:
            return await self._openai_detect(image_bytes)
        if settings.ANTHROPIC_API_KEY:
            return await self._anthropic_detect(image_bytes)
        raise WatermarkError(
            "No AI provider configured. Set OPENAI_API_KEY or ANTHROPIC_API_KEY."
        )

    async def _openai_detect(self, image_bytes: bytes) -> dict:
        """Use OpenAI GPT-4o Vision for watermark detection."""
        from openai import AsyncOpenAI
        from app.core.config import settings

        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        b64_image = self._bytes_to_base64(image_bytes)

        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL or "gpt-4o",
            messages=[
                {"role": "system", "content": self.DETECTION_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Detect all watermarks in this image. Return only valid JSON.",
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{b64_image}",
                                "detail": "high",
                            },
                        },
                    ],
                },
            ],
            max_tokens=4096,
            temperature=0.1,
        )

        content = response.choices[0].message.content or ""
        return self._parse_detection_response(content, image_bytes)

    async def _anthropic_detect(self, image_bytes: bytes) -> dict:
        """Use Anthropic Claude Vision for watermark detection."""
        from anthropic import AsyncAnthropic
        from app.core.config import settings

        client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        b64_image = self._bytes_to_base64(image_bytes)
        media_type = self._detect_mime(image_bytes)

        response = await client.messages.create(
            model=settings.ANTHROPIC_MODEL or "claude-3-5-sonnet-20240620",
            max_tokens=4096,
            temperature=0.1,
            system=self.DETECTION_SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Detect all watermarks in this image. Return only valid JSON.",
                        },
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": media_type,
                                "data": b64_image,
                            },
                        },
                    ],
                }
            ],
        )

        content = ""
        for block in response.content:
            if hasattr(block, "text"):
                content += block.text
        return self._parse_detection_response(content, image_bytes)

    def _parse_detection_response(self, content: str, image_bytes: bytes) -> dict:
        """Parse AI vision response and convert percentage to pixel coordinates."""
        json_match = re.search(r"\{.*\}", content, re.DOTALL)
        if json_match:
            try:
                parsed = json.loads(json_match.group(0))
                img_width, img_height = self._get_image_dimensions(image_bytes)

                watermarks = []
                for wm in parsed.get("watermarks", []):
                    x = int(wm.get("x_pct", 0) * img_width)
                    y = int(wm.get("y_pct", 0) * img_height)
                    w = int(wm.get("width_pct", 0) * img_width)
                    h = int(wm.get("height_pct", 0) * img_height)

                    watermarks.append({
                        "id": wm.get("id", len(watermarks) + 1),
                        "type": wm.get("type", "unknown"),
                        "label": wm.get("label", ""),
                        "x": max(0, x),
                        "y": max(0, y),
                        "width": min(w, img_width - x),
                        "height": min(h, img_height - y),
                        "transparency": wm.get("transparency", 0.5),
                        "background_complexity": wm.get(
                            "background_complexity", "simple"
                        ),
                        "confidence": wm.get("confidence", 0.5),
                    })

                return {
                    "has_watermarks": len(watermarks) > 0,
                    "watermarks": watermarks,
                    "image_width": img_width,
                    "image_height": img_height,
                    "total_watermarks": len(watermarks),
                }
            except json.JSONDecodeError:
                pass

        return {
            "has_watermarks": False,
            "watermarks": [],
            "image_width": 0,
            "image_height": 0,
            "total_watermarks": 0,
        }

    async def remove_watermarks(
        self,
        image_bytes: bytes,
        watermarks: list[dict],
        method: str = "auto",
    ) -> bytes:
        """Remove detected watermarks from an image using inpainting.

        Uses different inpainting strategies based on watermark type:
        - text/logo: Telea inpainting with moderate radius
        - semi_transparent: NS inpainting with larger radius + multiple passes
        - pattern: larger radius with multiple passes
        - full_overlay: Not supported (returns original)

        Args:
            image_bytes: Original image bytes
            watermarks: List of detected watermark regions with x, y, width, height, type, transparency
            method: 'auto', 'telea', 'ns' (Navier-Stokes)

        Returns:
            Modified image bytes (JPEG)
        """
        try:
            import cv2
            import numpy as np

            # Decode image
            img_array = np.frombuffer(image_bytes, np.uint8)
            img_cv = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
            if img_cv is None:
                raise WatermarkError("Failed to decode image")

            img_h, img_w = img_cv.shape[:2]
            result = img_cv.copy()

            for wm in watermarks:
                wm_type = wm.get("type", "text")
                transparency = wm.get("transparency", 0.5)
                background = wm.get("background_complexity", "simple")

                x = max(0, wm.get("x", 0))
                y = max(0, wm.get("y", 0))
                w = max(10, wm.get("width", 50))
                h = max(10, wm.get("height", 20))
                x = min(x, img_w - 5)
                y = min(y, img_h - 5)
                w = min(w, img_w - x)
                h = min(h, img_h - y)

                # Determine inpainting parameters based on watermark type
                inpaint_radius, padding, use_ns = self._get_inpaint_params(
                    wm_type, transparency, background
                )

                # Create mask with padding around watermark
                mask = self._create_padded_mask(
                    result, x, y, w, h, padding, img_w, img_h
                )

                # Choose inpainting algorithm
                flags = cv2.INPAINT_NS if use_ns else cv2.INPAINT_TELEA

                # Apply inpainting (can do multiple passes for tough watermarks)
                inpainted = cv2.inpaint(result, mask, inpaintRadius=inpaint_radius, flags=flags)

                # For semi-transparent watermarks, do a second pass with larger radius
                if wm_type == "semi_transparent" or transparency < 0.3:
                    mask2 = self._create_padded_mask(
                        inpainted, x, y, w, h, padding * 2, img_w, img_h
                    )
                    inpainted = cv2.inpaint(
                        inpainted, mask2, inpaintRadius=inpaint_radius + 2, flags=flags
                    )

                result = inpainted

            # Encode result
            _, buffer = cv2.imencode(
                ".jpg", result, [cv2.IMWRITE_JPEG_QUALITY, 90]
            )
            return buffer.tobytes()

        except ImportError as e:
            raise WatermarkError(
                f"Required library not installed: {e}. Install opencv-python-headless."
            )
        except Exception as e:
            logger.error(f"Watermark removal failed: {e}")
            raise WatermarkError(f"Failed to remove watermark: {str(e)}")

    def _get_inpaint_params(
        self, wm_type: str, transparency: float, background: str
    ) -> tuple[int, int, bool]:
        """Determine the best inpainting parameters for a given watermark type.

        Returns:
            tuple of (inpaint_radius, padding_pixels, use_ns_algorithm)
        """
        # Base params by type
        type_params = {
            "text": (3, 5, False),           # Small text, Telea
            "stamp": (5, 10, False),           # Stamps have clean edges
            "logo": (5, 8, False),             # Logos may have complex shapes
            "semi_transparent": (7, 15, True), # Semi-transparent needs NS + larger radius
            "pattern": (8, 20, True),          # Patterns need aggressive removal
            "full_overlay": (10, 30, True),    # Full overlay most aggressive
        }

        base_radius, base_padding, use_ns = type_params.get(wm_type, (4, 8, False))

        # Adjust based on transparency (lower = more transparent = harder to remove)
        if transparency < 0.3:
            base_radius += 3
            base_padding += 5
            use_ns = True
        elif transparency < 0.6:
            base_radius += 1
            base_padding += 2

        # Adjust based on background complexity
        if background == "complex_scene":
            base_radius += 2
            use_ns = True
        elif background == "textured":
            base_radius += 1

        return (base_radius, base_padding, use_ns)

    def _create_padded_mask(
        self,
        image: np.ndarray,
        x: int,
        y: int,
        w: int,
        h: int,
        padding: int,
        img_w: int,
        img_h: int,
    ) -> np.ndarray:
        """Create a mask for a watermark region with padding."""
        mask = np.zeros(image.shape[:2], dtype=np.uint8)

        # Add adaptive padding based on region size
        pad_x = max(padding, int(w * 0.08))
        pad_y = max(padding, int(h * 0.08))

        x1 = max(0, x - pad_x)
        y1 = max(0, y - pad_y)
        x2 = min(img_w, x + w + pad_x)
        y2 = min(img_h, y + h + pad_y)

        mask[y1:y2, x1:x2] = 255
        return mask

    def _get_image_dimensions(self, image_bytes: bytes) -> tuple[int, int]:
        """Get image dimensions from bytes."""
        try:
            from PIL import Image
            img = Image.open(io.BytesIO(image_bytes))
            return img.width, img.height
        except Exception:
            return 0, 0

    def _bytes_to_base64(self, image_bytes: bytes) -> str:
        """Convert bytes to base64 string."""
        return base64.b64encode(image_bytes).decode("utf-8")

    def _detect_mime(self, image_bytes: bytes) -> str:
        """Detect MIME type from image bytes."""
        if image_bytes[:2] == b"\xff\xd8":
            return "image/jpeg"
        if image_bytes[:8] == b"\x89PNG\r\n\x1a\n":
            return "image/png"
        if image_bytes[:4] in (b"MM\x00*", b"II*\x00"):
            return "image/tiff"
        if image_bytes[:6] in (b"GIF87a", b"GIF89a"):
            return "image/gif"
        return "image/jpeg"


# Singleton
watermark_agent = WatermarkAgent()
