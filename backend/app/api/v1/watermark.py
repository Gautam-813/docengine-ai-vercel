import uuid
import json
import logging
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File

from app.core.auth import get_current_user_optional
from app.core.storage import storage, to_http_url
from app.agents.watermark_agent import watermark_agent, WatermarkError
from app.schemas.watermark import (
    DetectWatermarkResponse,
    WatermarkRegion,
    RemoveWatermarkResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter()

MAX_FILE_SIZE = 20 * 1024 * 1024

ALLOWED_MIME_TYPES = {
    "image/jpeg", "image/png", "image/webp",
    "image/tiff", "image/gif",
}


def _validate_image(file: UploadFile) -> bytes:
    """Validate the uploaded image file."""
    if file.content_type and file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported image type: {file.content_type}. "
                   f"Supported: JPEG, PNG, WebP, TIFF, GIF",
        )

    content = file.file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File size exceeds the maximum allowed size of 20MB",
        )

    return content


@router.post(
    "/detect",
    response_model=DetectWatermarkResponse,
    summary="Detect watermarks in an image",
    description="Upload an image and use AI vision to detect watermarks, logos, stamps, and unwanted overlays.",
)
async def detect_watermarks(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user_optional),
):
    """Detect watermarks and logos in an uploaded image."""
    try:
        content = _validate_image(file)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read file: {str(e)}")

    result = await watermark_agent.detect_watermarks(content)

    if not result.get("has_watermarks", False):
        return DetectWatermarkResponse(
            has_watermarks=False,
            watermarks=[],
            image_width=result.get("image_width", 0),
            image_height=result.get("image_height", 0),
            total_watermarks=0,
            message="No watermarks detected in the image.",
        )

    watermarks = []
    for wm in result.get("watermarks", []):
        watermarks.append(
            WatermarkRegion(
                id=wm.get("id", 0),
                type=wm.get("type", "unknown"),
                label=wm.get("label", ""),
                x=wm.get("x", 0),
                y=wm.get("y", 0),
                width=wm.get("width", 0),
                height=wm.get("height", 0),
                transparency=wm.get("transparency", 0.5),
                background_complexity=wm.get("background_complexity", "simple"),
                confidence=wm.get("confidence", 0.5),
            )
        )

    return DetectWatermarkResponse(
        has_watermarks=True,
        watermarks=watermarks,
        image_width=result.get("image_width", 0),
        image_height=result.get("image_height", 0),
        total_watermarks=len(watermarks),
        message=f"Found {len(watermarks)} watermark(s) in the image.",
    )


@router.post(
    "/remove",
    response_model=RemoveWatermarkResponse,
    summary="Remove watermarks from an image",
    description="Upload an image with watermark regions to remove. Uses AI inpainting to fill the background.",
)
async def remove_watermarks(
    file: UploadFile = File(...),
    watermarks: str = File(
        ...,
        description="JSON string of watermark regions to remove with coordinates and type",
    ),
    method: str = "auto",
    current_user=Depends(get_current_user_optional),
):
    """Remove watermarks from an uploaded image."""
    try:
        content = _validate_image(file)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read file: {str(e)}")

    # Parse watermark regions
    try:
        watermarks_data = json.loads(watermarks)
        if not isinstance(watermarks_data, list) or len(watermarks_data) == 0:
            raise ValueError("watermarks must be a non-empty array")
    except (json.JSONDecodeError, ValueError) as e:
        raise HTTPException(
            status_code=400, detail=f"Invalid watermarks format: {str(e)}"
        )

    try:
        result_bytes = await watermark_agent.remove_watermarks(
            content, watermarks_data, method
        )

        storage_path = f"watermark/{uuid.uuid4()}/cleaned.jpg"
        storage_url = await storage.save(
            result_bytes, storage_path, "image/jpeg"
        )
        http_url = to_http_url(storage_url)

        return RemoveWatermarkResponse(
            success=True,
            image_url=http_url,
            removed_count=len(watermarks_data),
            message=f"Successfully removed {len(watermarks_data)} watermark(s).",
        )

    except WatermarkError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error(f"Watermark removal failed: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to remove watermark: {str(e)}"
        )
