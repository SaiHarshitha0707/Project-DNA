import logging
from pathlib import Path
import uuid
import httpx
from fastapi import HTTPException, UploadFile, status

from ..config import settings

logger = logging.getLogger(__name__)

ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}


async def upload_component_image(image_file: UploadFile) -> str:
    """
    Validate and permanently upload a component photo to Supabase Storage.
    Never writes images to ephemeral deployment container storage.
    """
    content_type = (image_file.content_type or "").lower()
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format. Please upload JPG, PNG, WEBP, or GIF.",
        )

    raw_bytes = await image_file.read()
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty.",
        )
    if len(raw_bytes) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image file exceeds the 5 MB upload limit.",
        )

    supabase_url = settings.supabase_url.rstrip("/")
    supabase_key = settings.supabase_service_key.strip()
    bucket = settings.supabase_bucket.strip()

    if not supabase_url or not supabase_key or not bucket:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Supabase Storage is not configured. Set SUPABASE_URL, SUPABASE_SERVICE_KEY, "
                "and SUPABASE_BUCKET in your environment variables, or paste an image URL."
            ),
        )

    orig_ext = Path(image_file.filename or "").suffix.lower()
    ext = orig_ext if orig_ext in ALLOWED_IMAGE_TYPES.values() else ALLOWED_IMAGE_TYPES[content_type]
    object_path = f"components/{uuid.uuid4().hex}{ext}"

    upload_endpoint = f"{supabase_url}/storage/v1/object/{bucket}/{object_path}"
    headers = {
        "Authorization": f"Bearer {supabase_key}",
        "apikey": supabase_key,
        "Content-Type": content_type,
        "x-upsert": "false",
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(upload_endpoint, content=raw_bytes, headers=headers)
    except httpx.HTTPError as exc:
        logger.error("Supabase Storage network error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not reach Supabase Storage to upload the image.",
        ) from exc

    if resp.status_code not in (200, 201):
        logger.error("Supabase Storage rejected upload (%s): %s", resp.status_code, resp.text)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase Storage failed to store the uploaded image.",
        )

    return f"{supabase_url}/storage/v1/object/public/{bucket}/{object_path}"
