"""
Storage abstraction layer.

Supports:
- Local filesystem (development) - files accessible via HTTP serve endpoint
- S3-compatible object storage (production) - presigned URLs for access

Usage:
    from app.core.storage import storage, to_http_url

    # Upload a file
    url = await storage.save(file_bytes, "documents/uuid.pdf", "application/pdf")

    # Convert to HTTP-accessible URL for frontend
    http_url = to_http_url(url)

    # Get file content (server-side)
    content = await storage.get(url)

    # Delete a file
    await storage.delete(url)
"""

import os
import uuid
import asyncio
from pathlib import Path
from typing import Optional

from app.core.config import settings


# ── URL conversion ──────────────────────────────────────────────────────────

STORAGE_URL_PREFIX = "/api/v1/storage/"


def to_http_url(storage_url: str) -> str:
    """Convert a storage:// URL to an HTTP URL the frontend can use."""
    if not storage_url:
        return ""
    if storage_url.startswith("local://"):
        return STORAGE_URL_PREFIX + storage_url[len("local://"):]
    if storage_url.startswith("s3://"):
        path = storage_url[storage_url.find("/", 5) + 1:]  # strip s3://bucket/
        return STORAGE_URL_PREFIX + path
    return storage_url


def from_http_url(http_path: str) -> str:
    """Convert an HTTP-relative path back to a storage URL."""
    if http_path.startswith(STORAGE_URL_PREFIX):
        return "local://" + http_path[len(STORAGE_URL_PREFIX):]
    return http_path


def validate_http_path(path: str) -> bool:
    """Validate a storage path doesn't contain path traversal."""
    # Reject any path with ".." or starting with /
    if ".." in path or path.startswith("/"):
        return False
    # Reject absolute paths on Windows
    if path.startswith("\\"):
        return False
    return True


# ── Local filesystem backend ────────────────────────────────────────────────

class LocalStorageBackend:
    """Local filesystem storage for development. Files served via FastAPI."""

    def __init__(self, base_path: str = "storage"):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)

    async def save(
        self,
        file_content: bytes,
        file_path: str,
        content_type: Optional[str] = None,
    ) -> str:
        """Save a file. Returns a local:// URL."""
        full_path = self.base_path / file_path
        full_path.parent.mkdir(parents=True, exist_ok=True)

        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self._write_file, full_path, file_content)

        return f"local://{file_path}"

    def _write_file(self, full_path: Path, content: bytes):
        with open(full_path, "wb") as f:
            f.write(content)

    async def get(self, file_url: str) -> Optional[bytes]:
        file_path = file_url.replace("local://", "", 1)
        full_path = self.base_path / file_path
        if not full_path.exists():
            return None

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._read_file, full_path)

    def _read_file(self, full_path: Path) -> bytes:
        with open(full_path, "rb") as f:
            return f.read()

    async def delete(self, file_url: str) -> bool:
        file_path = file_url.replace("local://", "", 1)
        full_path = self.base_path / file_path
        if full_path.exists():
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, full_path.unlink)
            return True
        return False

    async def get_serve_path(self, file_url: str) -> Optional[Path]:
        """Get the filesystem Path for direct reading. Returns None if not found."""
        file_path = file_url.replace("local://", "", 1)
        full_path = self.base_path / file_path
        if full_path.exists():
            return full_path
        return None

    async def get_serve_bytes(self, file_url: str) -> Optional[bytes]:
        """Get file bytes optimized for HTTP serving."""
        return await self.get(file_url)


# ── S3-compatible backend ───────────────────────────────────────────────────

class S3StorageBackend:
    """S3-compatible storage using sync boto3 in executor."""

    def __init__(self):
        import boto3
        from botocore.config import Config

        self._boto3 = boto3
        self._config = Config(signature_version="s3v4")
        self._bucket_ensured = False

    def _get_client(self):
        return self._boto3.client(
            "s3",
            endpoint_url=settings.S3_ENDPOINT,
            aws_access_key_id=settings.S3_ACCESS_KEY,
            aws_secret_access_key=settings.S3_SECRET_KEY,
            region_name=settings.S3_REGION,
            config=self._config,
        )

    async def _ensure_bucket(self):
        """Create bucket if it doesn't exist (lazy, first save call)."""
        if self._bucket_ensured:
            return

        def _create():
            client = self._get_client()
            try:
                client.head_bucket(Bucket=settings.S3_BUCKET)
            except Exception:
                client.create_bucket(Bucket=settings.S3_BUCKET)

        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _create)
        self._bucket_ensured = True

    async def save(
        self,
        file_content: bytes,
        file_path: str,
        content_type: Optional[str] = None,
    ) -> str:
        await self._ensure_bucket()

        def _save():
            client = self._get_client()
            extra_args = {}
            if content_type:
                extra_args["ContentType"] = content_type
            client.put_object(
                Bucket=settings.S3_BUCKET,
                Key=file_path,
                Body=file_content,
                **extra_args,
            )

        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _save)
        return f"s3://{settings.S3_BUCKET}/{file_path}"

    async def get(self, file_url: str) -> Optional[bytes]:
        key = file_url.replace(f"s3://{settings.S3_BUCKET}/", "", 1)

        def _get():
            client = self._get_client()
            try:
                response = client.get_object(Bucket=settings.S3_BUCKET, Key=key)
                return response["Body"].read()
            except Exception:
                return None

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _get)

    async def delete(self, file_url: str) -> bool:
        key = file_url.replace(f"s3://{settings.S3_BUCKET}/", "", 1)

        def _delete():
            client = self._get_client()
            try:
                client.delete_object(Bucket=settings.S3_BUCKET, Key=key)
                return True
            except Exception:
                return False

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _delete)

    async def get_serve_path(self, file_url: str):
        """Not applicable for S3; files are streamed."""
        return None

    async def get_serve_bytes(self, file_url: str) -> Optional[bytes]:
        """Get file bytes for HTTP serving."""
        return await self.get(file_url)


# ── Factory ─────────────────────────────────────────────────────────────────

def get_storage_backend():
    """Get the appropriate storage backend based on config.

    Bucket creation is lazy (happens on first save), not at import time,
    so this won't fail during testing or boot.
    """
    if settings.S3_ENDPOINT and settings.S3_ACCESS_KEY:
        return S3StorageBackend()
    return LocalStorageBackend()


# Singleton
storage = get_storage_backend()


# ── Path helpers ────────────────────────────────────────────────────────────

def generate_storage_path(user_id: str, filename: str) -> str:
    """Generate a structured storage path for a document."""
    ext = Path(filename).suffix.lower()
    unique_name = f"{uuid.uuid4()}{ext}"
    return f"documents/{user_id}/{unique_name}"


def generate_thumbnail_path(document_id: str, page_num: int) -> str:
    """Generate a storage path for a page thumbnail."""
    return f"thumbnails/{document_id}/page_{page_num}.jpg"
