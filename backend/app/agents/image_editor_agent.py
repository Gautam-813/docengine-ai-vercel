"""
Image Editor Agent - AI-powered text detection, editing, and blending in images.

Uses AI vision to:
- Detect text regions in images with bounding box coordinates
- Read/recognize text content in each region
- Edit/replace text in images
- Blend edits seamlessly using OpenCV inpainting

Works with:
- OpenAI GPT-4o Vision (text detection)
- Anthropic Claude Vision (text detection)
- OpenCV inpainting + Pillow (image manipulation)
"""

import io
import json
import logging
import base64
import re
from typing import Optional

logger = logging.getLogger(__name__)


class ImageEditorError(Exception):
    """Custom exception for image editor errors."""
    pass


class ImageEditorAgent:
    """AI agent for detecting and editing text in images."""

    DETECTION_SYSTEM_PROMPT = """You are a text detection and font identification specialist. Analyze the provided image and detect ALL text regions.

For each text region you find, return:
1. The exact text content visible in the region
2. The bounding box coordinates (x, y, width, height) as percentages of image dimensions (0-1)
3. The text style (printed, handwritten, stylized)
4. Background color description (to help with blending)
5. Font characteristics (size relative to image, bold/italic, color, and MOST IMPORTANTLY the font family name)

CRITICAL: For every text region, identify the font family name as accurately as possible.
- Look at the letter shapes (serifs, stroke contrast, terminals, x-height, etc.)
- Common fonts: Arial, Helvetica, Times New Roman, Georgia, Verdana, Calibri, Cambria, Tahoma, Trebuchet MS, Impact, Comic Sans MS, Courier New, Gill Sans, Futura, Franklin Gothic, Century Gothic, Palatino, Garamond, Baskerville, Didot, Bodoni, Rockwell, DIN, Open Sans, Roboto, Lato, Montserrat, Poppins, Inter, Noto Sans, Merriweather, Playfair Display, Source Sans Pro, Ubuntu, Segoe UI
- If you're unsure, make your best guess and set confidence accordingly
- If it looks like a unique/custom font, describe it as best you can

Guidelines:
- Detect ALL visible text - do not miss any
- Be precise with coordinates
- Group text that belongs together (same line/block)
- Note the approximate font size relative to the image
- Describe the background behind the text (solid color, gradient, textured, complex scene)

Respond in this exact JSON format:
{
  "text_regions": [
    {
      "region_id": 1,
      "text": "exact text in the region",
      "x_pct": 0.15,
      "y_pct": 0.25,
      "width_pct": 0.35,
      "height_pct": 0.08,
      "font_size": "medium",
      "font_style": "printed",
      "font_name": "Arial",
      "font_confidence": "high",
      "text_color": "#000000",
      "background_type": "solid_color",
      "background_description": "white background"
    }
  ],
  "image_width": 800,
  "image_height": 600,
  "total_regions": 1,
  "has_text": true
}

If no text is found, return {"has_text": false, "text_regions": []}.
"""

    async def detect_text_regions(self, image_bytes: bytes) -> dict:
        """Detect all text regions in an image using AI vision.

        Args:
            image_bytes: Raw image bytes (JPEG, PNG, etc.)

        Returns:
            dict with text_regions, image_width, image_height, has_text
        """
        try:
            return await self._vision_detect(image_bytes)
        except Exception as e:
            logger.error(f"Text detection failed: {e}")
            return {
                "has_text": False,
                "text_regions": [],
                "image_width": 0,
                "image_height": 0,
                "total_regions": 0,
            }

    async def _vision_detect(self, image_bytes: bytes) -> dict:
        """Send image to vision AI for text detection."""
        from app.core.config import settings

        if settings.OPENAI_API_KEY:
            return await self._openai_detect(image_bytes)

        if settings.ANTHROPIC_API_KEY:
            return await self._anthropic_detect(image_bytes)

        raise ImageEditorError(
            "No AI provider configured. Set OPENAI_API_KEY or ANTHROPIC_API_KEY."
        )

    async def _openai_detect(self, image_bytes: bytes) -> dict:
        """Use OpenAI GPT-4o Vision for text detection."""
        import openai

        from app.core.config import settings

        client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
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
                            "text": "Detect all text regions in this image. Return only valid JSON.",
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
        """Use Anthropic Claude Vision for text detection."""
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
                            "text": "Detect all text regions in this image. Return only valid JSON.",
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
        """Parse the AI vision response and validate text regions."""
        json_match = re.search(r"\{.*\}", content, re.DOTALL)
        if json_match:
            try:
                parsed = json.loads(json_match.group(0))
                # Get actual image dimensions
                img_width, img_height = self._get_image_dimensions(image_bytes)

                # Convert percentage coordinates to absolute pixels
                regions = []
                for region in parsed.get("text_regions", []):
                    x = int(region.get("x_pct", 0) * img_width)
                    y = int(region.get("y_pct", 0) * img_height)
                    w = int(region.get("width_pct", 0) * img_width)
                    h = int(region.get("height_pct", 0) * img_height)

                    detected_font = region.get("font_name", "")
                    font_confidence = region.get("font_confidence", "low")

                    regions.append({
                        "region_id": region.get("region_id", len(regions) + 1),
                        "text": region.get("text", ""),
                        "x": max(0, x),
                        "y": max(0, y),
                        "width": min(w, img_width - x),
                        "height": min(h, img_height - y),
                        "font_size": region.get("font_size", "medium"),
                        "font_style": region.get("font_style", "printed"),
                        "font_name": detected_font,
                        "font_confidence": font_confidence,
                        "text_color": region.get("text_color", "#000000"),
                        "background_type": region.get("background_type", "solid_color"),
                        "background_description": region.get(
                            "background_description", ""
                        ),
                    })

                return {
                    "has_text": len(regions) > 0,
                    "text_regions": regions,
                    "image_width": img_width,
                    "image_height": img_height,
                    "total_regions": len(regions),
                }
            except json.JSONDecodeError:
                pass

        return {
            "has_text": False,
            "text_regions": [],
            "image_width": 0,
            "image_height": 0,
            "total_regions": 0,
        }

    # ── Font definitions ──────────────────────────────────────────────────────
    # Maps font family names to their TTF file names (Windows font paths)
    FONT_MAP = {
        "Arial": "arial.ttf",
        "Arial Bold": "arialbd.ttf",
        "Arial Italic": "ariali.ttf",
        "Times New Roman": "times.ttf",
        "Times New Roman Bold": "timesbd.ttf",
        "Times New Roman Italic": "timesi.ttf",
        "Courier New": "cour.ttf",
        "Courier New Bold": "courbd.ttf",
        "Verdana": "verdana.ttf",
        "Verdana Bold": "verdanab.ttf",
        "Georgia": "georgia.ttf",
        "Georgia Bold": "georgiab.ttf",
        "Comic Sans MS": "comic.ttf",
        "Impact": "impact.ttf",
        "Trebuchet MS": "trebuc.ttf",
        "Tahoma": "tahoma.ttf",
        "Calibri": "calibri.ttf",
        "Calibri Bold": "calibrib.ttf",
    }

    FONT_FAMILIES = list(FONT_MAP.keys())

    def _get_font(self, font_family: str, font_size: int):
        """Load a font by family name and size. Falls back through chain."""
        font_file = self.FONT_MAP.get(font_family, "arial.ttf")
        
        # Try exact filename first (Windows fonts)
        font_paths = [
            font_file,
            f"C:/Windows/Fonts/{font_file}",
        ]
        
        # On Linux/macOS, check common font directories
        import sys
        if sys.platform != "win32":
            font_paths = [
                font_file,
                f"/usr/share/fonts/truetype/{font_file}",
                f"/usr/share/fonts/{font_file}",
                f"/Library/Fonts/{font_file}",
            ]

        for path in font_paths:
            try:
                return ImageFont.truetype(path, font_size)
            except (OSError, IOError):
                continue

        # Fallback: try arial without path
        try:
            return ImageFont.truetype("arial.ttf", font_size)
        except (OSError, IOError):
            pass

        # Last resort: default font
        return ImageFont.load_default()

    async def edit_text_in_image(
        self,
        image_bytes: bytes,
        edits: list[dict],
    ) -> bytes:
        """Edit text in an image by removing old text and rendering new text.

        Args:
            image_bytes: Original image bytes
            edits: List of edit operations, each with:
                - region_id: int
                - x, y, width, height: bounding box of text to replace
                - old_text: original text (for reference)
                - new_text: replacement text
                - text_color: optional hex color for new text
                - font_family: optional font family name (e.g. "Arial", "Times New Roman")
                - font_size_pt: optional font size in points

        Returns:
            Modified image bytes (JPEG)
        """
        try:
            from PIL import Image, ImageDraw, ImageFont
            import cv2
            import numpy as np

            img = Image.open(io.BytesIO(image_bytes))
            img_array = np.array(img)
            img_cv = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)

            for edit in edits:
                x = max(0, edit.get("x", 0))
                y = max(0, edit.get("y", 0))
                w = max(10, edit.get("width", 50))
                h = max(10, edit.get("height", 20))
                new_text = edit.get("new_text", "")
                text_color = edit.get("text_color", "#000000")
                font_family = edit.get("font_family", "Arial")

                # Ensure bounding box is within image
                img_h, img_w = img_cv.shape[:2]
                x = min(x, img_w - 5)
                y = min(y, img_h - 5)
                w = min(w, img_w - x)
                h = min(h, img_h - y)

                # Step 1: Remove old text using OpenCV inpainting
                mask = np.zeros(img_cv.shape[:2], dtype=np.uint8)
                # Add some padding around the text region for better blending
                pad_x = int(w * 0.1)
                pad_y = int(h * 0.1)
                x1 = max(0, x - pad_x)
                y1 = max(0, y - pad_y)
                x2 = min(img_w, x + w + pad_x)
                y2 = min(img_h, y + h + pad_y)
                mask[y1:y2, x1:x2] = 255

                # Apply inpainting to remove the old text
                inpainted = cv2.inpaint(
                    img_cv, mask, inpaintRadius=3, flags=cv2.INPAINT_TELEA
                )

                # Step 2: Render new text using Pillow
                if new_text.strip():
                    result_rgb = cv2.cvtColor(inpainted, cv2.COLOR_BGR2RGB)
                    result_pil = Image.fromarray(result_rgb)
                    draw = ImageDraw.Draw(result_pil)

                    # Calculate font size based on region height
                    font_size = max(10, int(h * 0.7))
                    
                    # Load the requested font
                    font = self._get_font(font_family, font_size)

                    # Parse text color
                    if text_color.startswith("#"):
                        hex_color = text_color.lstrip("#")
                        rgb_color = tuple(
                            int(hex_color[i : i + 2], 16) for i in (0, 2, 4)
                        )
                    else:
                        rgb_color = (0, 0, 0)

                    # Center the text in the region
                    bbox = draw.textbbox((0, 0), new_text, font=font)
                    text_w = bbox[2] - bbox[0]
                    text_h = bbox[3] - bbox[1]
                    text_x = x + (w - text_w) // 2
                    text_y = y + (h - text_h) // 2

                    # Draw the new text
                    draw.text((text_x, text_y), new_text, fill=rgb_color, font=font)

                    # Convert back to OpenCV format
                    img_cv = cv2.cvtColor(
                        np.array(result_pil), cv2.COLOR_RGB2BGR
                    )
                else:
                    # If no new text, just use the inpainted result
                    img_cv = inpainted

            # Convert final result to JPEG bytes
            result_rgb = cv2.cvtColor(img_cv, cv2.COLOR_BGR2RGB)
            result_pil = Image.fromarray(result_rgb)
            output = io.BytesIO()
            result_pil.save(output, format="JPEG", quality=92)
            return output.getvalue()

        except ImportError as e:
            raise ImageEditorError(
                f"Required library not installed: {e}. Install opencv-python-headless and Pillow."
            )
        except Exception as e:
            logger.error(f"Image text editing failed: {e}")
            raise ImageEditorError(f"Failed to edit text in image: {str(e)}")

    async def remove_text_regions(
        self,
        image_bytes: bytes,
        regions: list[dict],
    ) -> bytes:
        """Remove specified text regions using AI inpainting.

        Args:
            image_bytes: Original image bytes
            regions: List of regions to remove, each with x, y, width, height

        Returns:
            Modified image bytes (JPEG)
        """
        try:
            import cv2
            import numpy as np

            # Decode image bytes directly (supports JPEG, PNG, WebP, TIFF)
            img_array = np.frombuffer(image_bytes, np.uint8)
            img_cv = cv2.imdecode(img_array, cv2.IMREAD_COLOR)

            if img_cv is None:
                raise ImageEditorError("Failed to decode image. Unsupported format.")

            img_h, img_w = img_cv.shape[:2]

            img_h, img_w = img_cv.shape[:2]

            # Build combined mask for all regions
            mask = np.zeros(img_cv.shape[:2], dtype=np.uint8)

            for region in regions:
                x = max(0, region.get("x", 0))
                y = max(0, region.get("y", 0))
                w = max(10, region.get("width", 50))
                h = max(10, region.get("height", 20))
                x = min(x, img_w - 5)
                y = min(y, img_h - 5)
                w = min(w, img_w - x)
                h = min(h, img_h - y)

                # Add padding for better blending
                pad = int(min(w, h) * 0.15)
                x1 = max(0, x - pad)
                y1 = max(0, y - pad)
                x2 = min(img_w, x + w + pad)
                y2 = min(img_h, y + h + pad)
                mask[y1:y2, x1:x2] = 255

            # Apply inpainting
            result = cv2.inpaint(
                img_cv, mask, inpaintRadius=5, flags=cv2.INPAINT_TELEA
            )

            # Convert to JPEG bytes
            _, buffer = cv2.imencode(
                ".jpg", result, [cv2.IMWRITE_JPEG_QUALITY, 92]
            )
            return buffer.tobytes()

        except ImportError as e:
            raise ImageEditorError(
                f"Required library not installed: {e}. Install opencv-python-headless."
            )
        except Exception as e:
            logger.error(f"Text removal failed: {e}")
            raise ImageEditorError(f"Failed to remove text from image: {str(e)}")

    def _get_image_dimensions(self, image_bytes: bytes) -> tuple[int, int]:
        """Get image width and height from bytes without loading full image."""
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
        if image_bytes[:4] == b"\x00\x00\x00\x0c":
            return "image/jpeg"
        return "image/jpeg"


# Singleton
image_editor_agent = ImageEditorAgent()
