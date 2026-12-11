"""Secure local image upload validation, EXIF stripping, and safe storage management."""

import io
import uuid
from pathlib import Path
from typing import Set

from fastapi import HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError

ALLOWED_EXTENSIONS: Set[str] = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_PIL_FORMATS: Set[str] = {"JPEG", "PNG", "WEBP"}
MEDIA_URL_PREFIX = "/media/products/"


async def save_validated_product_image(
    upload: UploadFile,
    upload_dir: Path,
    max_bytes: int,
) -> str:
    """Validate uploaded image bytes via Pillow, strip EXIF, re-encode, and store safely."""
    filename = (upload.filename or "").strip()
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format. Allowed formats: JPG, JPEG, PNG, WEBP.",
        )

    raw_bytes = await upload.read(max_bytes + 1)
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
        )

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img_probe:
            fmt = (img_probe.format or "").upper()
            if fmt not in ALLOWED_PIL_FORMATS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Image content does not match a permitted format (JPEG, PNG, WEBP).",
                )
            img_probe.verify()

        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.load()
            max_dim = 1800
            if img.width > max_dim or img.height > max_dim:
                img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

            has_alpha = img.mode in ("RGBA", "LA") or (
                img.mode == "P" and "transparency" in img.info
            )
            cleaned = img.convert("RGBA" if has_alpha else "RGB")

            upload_dir.mkdir(parents=True, exist_ok=True)
            resolved_root = upload_dir.resolve()
            safe_name = f"{uuid.uuid4().hex}.webp"
            target_path = (resolved_root / safe_name).resolve()
            if target_path.parent != resolved_root:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid upload target path.",
                )

            # Re-encode to fresh WebP without EXIF/metadata to neutralize embedded payloads
            cleaned.save(target_path, format="WEBP", quality=86, method=4)
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupted image file.",
        ) from exc

    return f"{MEDIA_URL_PREFIX}{safe_name}"


def delete_stored_product_image(file_path: str, upload_dir: Path) -> None:
    """Delete an uploaded local product image safely without touching outside paths."""
    if not file_path.startswith(MEDIA_URL_PREFIX):
        return
    filename = file_path[len(MEDIA_URL_PREFIX) :]
    if "/" in filename or "\\" in filename or ".." in filename or not filename:
        return
    resolved_root = upload_dir.resolve()
    target = (resolved_root / filename).resolve()
    if target.parent == resolved_root and target.is_file():
        target.unlink()
