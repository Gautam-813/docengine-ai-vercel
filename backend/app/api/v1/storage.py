"""Storage proxy endpoint.

Serves files from the storage backend via HTTP so the frontend can
display thumbnails and previews using standard <img> tags.

Security:
- Path traversal attacks are blocked (paths containing ".." are rejected)
- Only the /api/v1/storage/ prefix is handled
- Not included in OpenAPI schema (internal endpoint)
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response, StreamingResponse

from app.core.storage import storage, from_http_url, validate_http_path

router = APIRouter()


@router.get("/{path:path}")
async def serve_storage_file(path: str):
    """Serve a file from storage via HTTP.

    Converts the HTTP path back to a storage URL and streams the file.
    Used so the frontend can display thumbnails with <img> tags.
    """
    # Path traversal protection
    if not validate_http_path(path):
        raise HTTPException(status_code=400, detail="Invalid path")

    storage_url = from_http_url(f"/api/v1/storage/{path}")

    # For local backend, try direct filesystem serving
    serve_path = await storage.get_serve_path(storage_url)
    if serve_path:
        # Read file in executor to avoid blocking
        import asyncio
        loop = asyncio.get_event_loop()

        def _read():
            with open(serve_path, "rb") as f:
                return f.read()

        content = await loop.run_in_executor(None, _read)
        if content:
            return Response(content=content, media_type=_guess_mime(path))

    # Fall back to storage backend
    content = await storage.get(storage_url)
    if content is None:
        raise HTTPException(status_code=404, detail="File not found")

    return Response(content=content, media_type=_guess_mime(path))


def _guess_mime(path: str) -> str:
    """Guess MIME type from file extension."""
    ext = path.lower()
    if ext.endswith((".jpg", ".jpeg")):
        return "image/jpeg"
    if ext.endswith(".png"):
        return "image/png"
    if ext.endswith(".pdf"):
        return "application/pdf"
    if ext.endswith(".gif"):
        return "image/gif"
    if ext.endswith(".webp"):
        return "image/webp"
    if ext.endswith((".tiff", ".tif")):
        return "image/tiff"
    return "application/octet-stream"
