import io
import uuid
import logging
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import Response

from app.core.auth import get_current_user_optional
from app.core.storage import storage, to_http_url
from app.agents.image_editor_agent import image_editor_agent, ImageEditorError
from app.schemas.image_editor import (
    DetectTextResponse,
    TextRegion,
    EditTextResponse,
    RemoveTextResponse,
    FontSearchRequest,
    FontSearchResponse,
    FontSearchResult,
)

logger = logging.getLogger(__name__)

router = APIRouter()

# Maximum file size: 20MB
MAX_FILE_SIZE = 20 * 1024 * 1024

ALLOWED_MIME_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/tiff",
    "image/gif",
}


def _validate_image(file: UploadFile) -> bytes:
    """Validate the uploaded image file."""
    if file.content_type and file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported image type: {file.content_type}. "
                   f"Supported types: JPEG, PNG, WebP, TIFF, GIF",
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
    response_model=DetectTextResponse,
    summary="Detect text regions in an image",
    description="Upload an image and use AI vision to detect all text regions with bounding boxes and content.",
)
async def detect_text(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user_optional),
):
    """Detect text regions in an uploaded image."""
    try:
        content = _validate_image(file)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read file: {str(e)}")

    # Run AI text detection
    result = await image_editor_agent.detect_text_regions(content)

    if not result.get("has_text", False):
        return DetectTextResponse(
            has_text=False,
            text_regions=[],
            image_width=result.get("image_width", 0),
            image_height=result.get("image_height", 0),
            total_regions=0,
            message="No text detected in the image. Try a different image or check if the text is clearly visible.",
        )

    # Convert detected regions to schema
    regions = []
    for r in result.get("text_regions", []):
        regions.append(
            TextRegion(
                region_id=r.get("region_id", 0),
                text=r.get("text", ""),
                x=r.get("x", 0),
                y=r.get("y", 0),
                width=r.get("width", 0),
                height=r.get("height", 0),
                font_size=r.get("font_size", "medium"),
                font_style=r.get("font_style", "printed"),
                font_name=r.get("font_name", ""),
                font_confidence=r.get("font_confidence", "low"),
                text_color=r.get("text_color", "#000000"),
                background_type=r.get("background_type", "solid_color"),
                background_description=r.get("background_description", ""),
            )
        )

    return DetectTextResponse(
        has_text=True,
        text_regions=regions,
        image_width=result.get("image_width", 0),
        image_height=result.get("image_height", 0),
        total_regions=len(regions),
        message=f"Found {len(regions)} text region(s) in the image.",
    )


@router.post(
    "/edit",
    summary="Edit text in an image (with image upload)",
    description="Upload the original image along with edit operations to replace text in specified regions.",
)
async def edit_text_with_image(
    file: UploadFile = File(...),
    edits: str = File(..., description="JSON string of edit operations"),
    current_user=Depends(get_current_user_optional),
):
    """Edit text in an uploaded image with specified edits."""
    try:
        content = _validate_image(file)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read file: {str(e)}")

    # Parse edit operations
    try:
        import json
        edits_data = json.loads(edits)
        if not isinstance(edits_data, list) or len(edits_data) == 0:
            raise ValueError("edits must be a non-empty array")
    except (json.JSONDecodeError, ValueError) as e:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid edits format: {str(e)}",
        )

    try:
        result_bytes = await image_editor_agent.edit_text_in_image(content, edits_data)

        # Store the edited image
        storage_path = f"image-editor/{uuid.uuid4()}/edited.jpg"
        storage_url = await storage.save(
            result_bytes, storage_path, "image/jpeg"
        )
        http_url = to_http_url(storage_url)

        return EditTextResponse(
            success=True,
            image_url=http_url,
            edited_regions=len(edits_data),
            message=f"Successfully edited {len(edits_data)} text region(s).",
        )

    except ImageEditorError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error(f"Image text editing failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to edit text in image: {str(e)}",
        )


@router.post(
    "/remove-text",
    response_model=RemoveTextResponse,
    summary="Remove text from image regions",
    description="Remove specified text regions from an image using AI inpainting to fill in the background.",
)
async def remove_text_from_image(
    file: UploadFile = File(...),
    regions: str = File(..., description="JSON string of regions to remove"),
    current_user=Depends(get_current_user_optional),
):
    """Remove specified text regions from an image."""
    try:
        content = _validate_image(file)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read file: {str(e)}")

    # Parse regions
    try:
        import json
        regions_data = json.loads(regions)
        if not isinstance(regions_data, list) or len(regions_data) == 0:
            raise ValueError("regions must be a non-empty array")
    except (json.JSONDecodeError, ValueError) as e:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid regions format: {str(e)}",
        )

    try:
        result_bytes = await image_editor_agent.remove_text_regions(content, regions_data)

        # Store the result
        storage_path = f"image-editor/{uuid.uuid4()}/cleaned.jpg"
        storage_url = await storage.save(
            result_bytes, storage_path, "image/jpeg"
        )
        http_url = to_http_url(storage_url)

        return RemoveTextResponse(
            success=True,
            image_url=http_url,
            removed_regions=len(regions_data),
            message=f"Successfully removed text from {len(regions_data)} region(s).",
        )

    except ImageEditorError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error(f"Text removal failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to remove text: {str(e)}",
        )


@router.post(
    "/font-search",
    response_model=FontSearchResponse,
    summary="Search for fonts via Google Fonts API",
    description="Search Google Fonts catalog for a font by name. Returns metadata like variants, subsets, category, and download URLs.",
)
async def search_fonts(
    body: FontSearchRequest,
    current_user=Depends(get_current_user_optional),
):
    """Search Google Fonts for a font family by name."""
    from app.core.config import settings

    api_key = settings.GOOGLE_FONTS_API_KEY
    has_api_key = bool(api_key)

    if not has_api_key:
        return FontSearchResponse(
            query=body.query,
            total=0,
            results=[],
            has_api_key=False,
            message="Google Fonts API key not configured. Add GOOGLE_FONTS_API_KEY to your .env file to enable font search.",
        )

    try:
        import httpx
        async with httpx.AsyncClient(timeout=15) as client:
            params = {"key": api_key, "sort": "alpha", "limit": "100"}
            if body.exact:
                params["family"] = body.query

            response = await client.get(
                "https://www.googleapis.com/webfonts/v1/webfonts",
                params=params,
            )

            if response.status_code != 200:
                logger.error(f"Google Fonts API error: {response.status_code} {response.text}")
                return FontSearchResponse(
                    query=body.query,
                    total=0,
                    results=[],
                    has_api_key=True,
                    message=f"Google Fonts API returned status {response.status_code}. Check your API key.",
                )

            data = response.json()
            items = data.get("items", [])

            # Filter by query if not doing exact match
            query_lower = body.query.lower()
            matched = []
            for item in items:
                family = item.get("family", "")
                if body.exact:
                    # Exact match already handled by API
                    matched.append(item)
                elif query_lower in family.lower():
                    matched.append(item)
                    if len(matched) >= 20:
                        break

            results = []
            for item in matched:
                family = item.get("family", "")
                files = item.get("files", {})
                # Build preview URL using Google Fonts CSS API
                variant_str = ":" + ",".join(item.get("variants", ["regular"]))
                preview_url = (
                    f"https://fonts.google.com/specimen/{family.replace(' ', '+')}"
                )

                results.append(FontSearchResult(
                    family=family,
                    category=item.get("category", ""),
                    variants=item.get("variants", []),
                    subsets=item.get("subsets", []),
                    version=item.get("version", ""),
                    last_modified=item.get("lastModified", ""),
                    download_urls=files,
                    preview_url=preview_url,
                ))

            return FontSearchResponse(
                query=body.query,
                total=len(results),
                results=results,
                has_api_key=True,
                message=f"Found {len(results)} font(s) matching '{body.query}'.",
            )

    except httpx.RequestError as e:
        logger.error(f"Google Fonts API request failed: {e}")
        return FontSearchResponse(
            query=body.query,
            total=0,
            results=[],
            has_api_key=True,
            message=f"Failed to reach Google Fonts API: {str(e)}",
        )
    except Exception as e:
        logger.error(f"Font search error: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Font search failed: {str(e)}",
        )
