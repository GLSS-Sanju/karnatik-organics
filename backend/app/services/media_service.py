"""Secure local image & video media conversion pipeline (Pillow + sequential FFmpeg queue).

- Images/banners/posters: JPG, PNG, WebP, HEIC (when pillow-heif is installed).
  Verifies real content, strips EXIF, resizes to desktop/mobile dimensions, saves as WebP.
- Videos: MP4, MOV, AVI, MKV, WebM, 3GP.
  Verifies magic bytes, streams to a temp source file outside code paths (up to 200 MB),
  enqueues into a single-worker background queue, runs FFmpeg strictly via argument list
  (no shell) restricted to local files (`-protocol_whitelist file,pipe`), scales to <= 720p,
  produces VP9 WebM + H.264 MP4 fallback + WebP poster, deletes original after success.
"""

from __future__ import annotations

import io
import logging
import queue
import shutil
import subprocess
import threading
import uuid
from pathlib import Path
from typing import Optional, Set, Tuple

from fastapi import HTTPException, UploadFile, status
from PIL import Image, ImageOps, UnidentifiedImageError

# Guard against decompression bombs (40 megapixels max)
Image.MAX_IMAGE_PIXELS = 40_000_000

from app.core.cache import public_cache
from app.core.config import get_settings
from app.core.database import get_session_factory, utcnow

logger = logging.getLogger(__name__)

# Optional HEIC/HEIF support via pillow-heif if installed on the server
try:
    import pillow_heif  # type: ignore[import-not-found]

    pillow_heif.register_heif_opener()
    HEIF_AVAILABLE = True
except ImportError:
    HEIF_AVAILABLE = False

ALLOWED_IMAGE_EXTENSIONS: Set[str] = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
ALLOWED_IMAGE_FORMATS: Set[str] = {"JPEG", "PNG", "WEBP", "HEIF", "HEIC"}
ALLOWED_VIDEO_EXTENSIONS: Set[str] = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".3gp"}
ALLOWED_HOME_SUBDIRS: Set[str] = {"banners", "videos", "posters"}

HOME_MEDIA_URL_PREFIX = "/media/home/"

_CHUNK_SIZE = 1024 * 1024  # 1 MB streaming read chunks

# Single-worker FIFO queue so only one video converts at a time across home & product videos
_video_queue: "queue.Queue[Tuple[str, uuid.UUID]]" = queue.Queue()
_worker_lock = threading.Lock()
_worker_thread: Optional[threading.Thread] = None


def _ensure_home_dirs(base_dir: Path) -> Tuple[Path, Path, Path, Path]:
    resolved = base_dir.resolve()
    banners = resolved / "banners"
    videos = resolved / "videos"
    posters = resolved / "posters"
    staging = resolved / "_staging"
    for d in (banners, videos, posters, staging):
        d.mkdir(parents=True, exist_ok=True)
    return banners, videos, posters, staging


def _safe_target(root_dir: Path, filename: str) -> Path:
    resolved_root = root_dir.resolve()
    target = (resolved_root / filename).resolve()
    if target.parent != resolved_root:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid upload target path.",
        )
    return target


def _verify_video_magic_bytes(header: bytes) -> bool:
    """Inspect real file header bytes for MP4/MOV/3GP, WebM/MKV, or AVI containers."""
    if len(header) < 12:
        return False
    # ISO BMFF (MP4, MOV, 3GP, M4V)
    if header[4:8] == b"ftyp":
        return True
    # Older QuickTime MOV containers may begin directly with moov/wide/mdat/free atoms
    if header[4:8] in (b"moov", b"wide", b"mdat", b"free", b"skip"):
        return True
    # Matroska / WebM (EBML magic)
    if header[:4] == b"\x1a\x45\xdf\xa3":
        return True
    # AVI (RIFF....AVI )
    if header[:4] == b"RIFF" and header[8:12] == b"AVI ":
        return True
    return False


def _convert_image_bytes_to_webp(
    raw_bytes: bytes,
    target_path: Path,
    *,
    max_width: int,
    max_height: int,
    quality: int = 84,
) -> None:
    """Decode, auto-orient, strip EXIF, resize within bounds, and write fresh WebP."""
    with Image.open(io.BytesIO(raw_bytes)) as img:
        img = ImageOps.exif_transpose(img)
        img.load()
        if img.width > max_width or img.height > max_height:
            img.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
        has_alpha = img.mode in ("RGBA", "LA") or (
            img.mode == "P" and "transparency" in img.info
        )
        cleaned = img.convert("RGBA" if has_alpha else "RGB")
        # Re-encoding to a clean WebP drops EXIF/GPS/embedded metadata
        cleaned.save(target_path, format="WEBP", quality=quality, method=4)


async def save_validated_home_image(
    upload: UploadFile,
    *,
    home_upload_dir: Path,
    subdir: str,
    max_bytes: int,
    max_width: int = 1920,
    max_height: int = 1080,
    generate_mobile_variant: bool = False,
) -> Tuple[str, Optional[str]]:
    """Validate uploaded banner/poster image and convert to WebP (with optional mobile variant)."""
    if subdir not in {"banners", "posters"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid media target.")

    filename = (upload.filename or "").strip()
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format. Allowed formats: JPG, PNG, WebP, HEIC.",
        )

    if suffix in {".heic", ".heif"} and not HEIF_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "HEIC/HEIF conversion requires the optional 'pillow-heif' package on the server. "
                "Install it or upload JPG, PNG, or WebP."
            ),
        )

    raw_bytes = await upload.read(max_bytes + 1)
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
        )

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img_probe:
            fmt = (img_probe.format or "").upper()
            if fmt not in ALLOWED_IMAGE_FORMATS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Image content does not match a permitted format (JPG, PNG, WebP, HEIC).",
                )
            img_probe.verify()

        _banners, _videos, _posters, _staging = _ensure_home_dirs(home_upload_dir)
        target_dir = home_upload_dir.resolve() / subdir
        token = uuid.uuid4().hex
        desktop_name = f"{token}.webp"
        desktop_target = _safe_target(target_dir, desktop_name)

        _convert_image_bytes_to_webp(
            raw_bytes,
            desktop_target,
            max_width=max_width,
            max_height=max_height,
            quality=85,
        )
        desktop_url = f"{HOME_MEDIA_URL_PREFIX}{subdir}/{desktop_name}"

        mobile_url: Optional[str] = None
        if generate_mobile_variant:
            mobile_name = f"{token}_mobile.webp"
            mobile_target = _safe_target(target_dir, mobile_name)
            _convert_image_bytes_to_webp(
                raw_bytes,
                mobile_target,
                max_width=800,
                max_height=1000,
                quality=82,
            )
            mobile_url = f"{HOME_MEDIA_URL_PREFIX}{subdir}/{mobile_name}"

        return desktop_url, mobile_url
    except HTTPException:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid, oversized, or corrupted image file.",
        ) from exc


async def save_staged_video_upload(
    upload: UploadFile,
    *,
    home_upload_dir: Path,
    max_bytes: int,
) -> Path:
    """Validate video extension & magic bytes while streaming up to max_bytes to staging."""
    filename = (upload.filename or "").strip()
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_VIDEO_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported video format. Allowed formats: MP4, MOV, AVI, MKV, WebM, 3GP.",
        )

    _, _, _, staging_dir = _ensure_home_dirs(home_upload_dir)
    staged_name = f"{uuid.uuid4().hex}{suffix}"
    staged_path = _safe_target(staging_dir, staged_name)

    total_bytes = 0
    header = b""
    try:
        with staged_path.open("wb") as out_f:
            while True:
                chunk = await upload.read(_CHUNK_SIZE)
                if not chunk:
                    break
                if not header:
                    header = chunk[:64]
                    if not _verify_video_magic_bytes(header):
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="File content does not match a valid video container (MP4, MOV, AVI, MKV, WebM, 3GP).",
                        )
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"Video exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
                    )
                out_f.write(chunk)
    except Exception:
        if staged_path.is_file():
            staged_path.unlink(missing_ok=True)
        raise

    if total_bytes == 0:
        staged_path.unlink(missing_ok=True)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded video file is empty.")

    return staged_path


def delete_home_media_url(media_url: Optional[str], home_upload_dir: Path) -> None:
    """Safely delete a file addressed by /media/home/{subdir}/{filename}."""
    if not media_url or not media_url.startswith(HOME_MEDIA_URL_PREFIX):
        return
    rel = media_url[len(HOME_MEDIA_URL_PREFIX) :]
    parts = rel.split("/")
    if len(parts) != 2:
        return
    subdir, filename = parts
    if subdir not in ALLOWED_HOME_SUBDIRS:
        return
    if "/" in filename or "\\" in filename or ".." in filename or not filename:
        return
    resolved_dir = (home_upload_dir.resolve() / subdir).resolve()
    target = (resolved_dir / filename).resolve()
    if target.parent == resolved_dir and target.is_file():
        target.unlink(missing_ok=True)


def delete_home_video_files(
    *,
    home_upload_dir: Path,
    source_path: Optional[str] = None,
    webm_path: Optional[str] = None,
    mp4_path: Optional[str] = None,
    poster_path: Optional[str] = None,
) -> None:
    """Delete all generated and staged files belonging to a home_videos item."""
    delete_home_media_url(webm_path, home_upload_dir)
    delete_home_media_url(mp4_path, home_upload_dir)
    delete_home_media_url(poster_path, home_upload_dir)
    if source_path:
        staging_root = (home_upload_dir.resolve() / "_staging").resolve()
        candidate = Path(source_path).resolve()
        if candidate.parent == staging_root and candidate.is_file():
            candidate.unlink(missing_ok=True)


def probe_video_duration(source_file: Path, *, ffprobe_bin: str, timeout_seconds: int = 30) -> float:
    """Return video duration in seconds via ffprobe (argument list, local files only)."""
    cmd = [
        ffprobe_bin,
        "-v",
        "error",
        "-protocol_whitelist",
        "file,pipe",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(source_file),
    ]
    res = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
        shell=False,
        check=False,
    )
    if res.returncode != 0:
        err = (res.stderr or "").strip()[:240]
        raise RuntimeError(f"Unable to inspect video metadata with ffprobe. {err}".strip())
    raw = (res.stdout or "").strip()
    try:
        duration = float(raw)
    except ValueError as exc:
        raise RuntimeError("Could not determine video duration.") from exc
    if duration <= 0:
        raise RuntimeError("Video duration appears invalid or zero.")
    return duration


def run_ffmpeg_conversion(
    source_file: Path,
    *,
    home_upload_dir: Path,
    need_poster: bool,
) -> Tuple[str, str, Optional[str], float]:
    """Transcode staged video to VP9 WebM + H.264 MP4 (<= 720p, audio kept) + optional WebP poster."""
    settings = get_settings()
    ffmpeg_bin = settings.ffmpeg_path or "ffmpeg"
    ffprobe_bin = settings.ffprobe_path or "ffprobe"

    if not (shutil.which(ffmpeg_bin) or Path(ffmpeg_bin).is_file()) or not (
        shutil.which(ffprobe_bin) or Path(ffprobe_bin).is_file()
    ):
        raise RuntimeError(
            "FFmpeg / ffprobe is not installed on this server. Install FFmpeg and retry conversion."
        )

    duration = probe_video_duration(
        source_file,
        ffprobe_bin=ffprobe_bin,
        timeout_seconds=min(30, settings.ffmpeg_timeout_seconds),
    )
    if duration > settings.max_video_duration_seconds:
        raise RuntimeError(
            f"Video duration ({duration:.1f}s) exceeds maximum allowed limit of "
            f"{settings.max_video_duration_seconds}s."
        )

    _, videos_dir, posters_dir, _ = _ensure_home_dirs(home_upload_dir)
    token = uuid.uuid4().hex
    webm_name = f"{token}.webm"
    mp4_name = f"{token}.mp4"
    poster_name = f"{token}.webp"
    webm_out = _safe_target(videos_dir, webm_name)
    mp4_out = _safe_target(videos_dir, mp4_name)
    poster_out = _safe_target(posters_dir, poster_name)

    scale_filter = "scale='if(gt(iw,1280),1280,trunc(iw/2)*2)':'if(gt(ih,720),720,trunc(ih/2)*2)':force_original_aspect_ratio=decrease,scale=trunc(iw/2)*2:trunc(ih/2)*2"
    timeout_s = max(30, int(settings.ffmpeg_timeout_seconds))

    try:
        # 1. VP9 WebM output (keeps audio for modal player)
        webm_cmd = [
            ffmpeg_bin,
            "-y",
            "-nostdin",
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            str(source_file),
            "-vf",
            scale_filter,
            "-c:v",
            "libvpx-vp9",
            "-crf",
            "33",
            "-b:v",
            "0",
            "-deadline",
            "good",
            "-cpu-used",
            "2",
            "-c:a",
            "libopus",
            "-b:a",
            "96k",
            str(webm_out),
        ]
        res_webm = subprocess.run(
            webm_cmd,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            shell=False,
            check=False,
        )
        if res_webm.returncode != 0:
            raise RuntimeError(f"WebM conversion failed: {(res_webm.stderr or '')[-240:]}")

        # 2. H.264 MP4 fallback for older mobile browsers (faststart + yuv420p)
        mp4_cmd = [
            ffmpeg_bin,
            "-y",
            "-nostdin",
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            str(source_file),
            "-vf",
            scale_filter,
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "25",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            str(mp4_out),
        ]
        res_mp4 = subprocess.run(
            mp4_cmd,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            shell=False,
            check=False,
        )
        if res_mp4.returncode != 0:
            raise RuntimeError(f"MP4 conversion failed: {(res_mp4.stderr or '')[-240:]}")

        poster_url: Optional[str] = None
        if need_poster:
            seek_at = "00:00:01" if duration >= 1.5 else "00:00:00"
            poster_cmd = [
                ffmpeg_bin,
                "-y",
                "-nostdin",
                "-protocol_whitelist",
                "file,pipe",
                "-ss",
                seek_at,
                "-i",
                str(source_file),
                "-frames:v",
                "1",
                "-vf",
                scale_filter,
                "-c:v",
                "libwebp",
                "-quality",
                "82",
                str(poster_out),
            ]
            res_poster = subprocess.run(
                poster_cmd,
                capture_output=True,
                text=True,
                timeout=min(60, timeout_s),
                shell=False,
                check=False,
            )
            if res_poster.returncode == 0 and poster_out.is_file():
                poster_url = f"{HOME_MEDIA_URL_PREFIX}posters/{poster_name}"

        return (
            f"{HOME_MEDIA_URL_PREFIX}videos/{webm_name}",
            f"{HOME_MEDIA_URL_PREFIX}videos/{mp4_name}",
            poster_url,
            round(duration, 2),
        )
    except subprocess.TimeoutExpired as exc:
        webm_out.unlink(missing_ok=True)
        mp4_out.unlink(missing_ok=True)
        poster_out.unlink(missing_ok=True)
        raise RuntimeError(f"Video conversion timed out after {timeout_s} seconds.") from exc
    except Exception:
        webm_out.unlink(missing_ok=True)
        mp4_out.unlink(missing_ok=True)
        poster_out.unlink(missing_ok=True)
        raise


def process_video_item(video_id: uuid.UUID) -> None:
    """Convert one HomeVideo item inside its own DB session (safe for background worker)."""
    from app.models.homepage import HomeVideo

    settings = get_settings()
    home_dir = settings.resolved_home_upload_dir
    db = get_session_factory()()
    try:
        video = db.get(HomeVideo, video_id)
        if not video:
            return
        if not video.source_path:
            video.processing_status = "failed"
            video.processing_error = "Original source file is missing; please re-upload the video."
            video.updated_at = utcnow()
            db.commit()
            return

        source_file = Path(video.source_path).resolve()
        staging_root = (home_dir.resolve() / "_staging").resolve()
        if source_file.parent != staging_root or not source_file.is_file():
            video.processing_status = "failed"
            video.processing_error = "Staged video source file not found."
            video.updated_at = utcnow()
            db.commit()
            return

        old_webm = video.webm_path
        old_mp4 = video.mp4_path
        old_poster = video.poster_path if not video.custom_poster else None

        video.processing_status = "converting"
        video.processing_error = None
        video.updated_at = utcnow()
        db.commit()

        webm_url, mp4_url, generated_poster_url, duration = run_ffmpeg_conversion(
            source_file,
            home_upload_dir=home_dir,
            need_poster=not video.custom_poster or not video.poster_path,
        )

        # Clean up previous generated outputs if retrying/replacing
        delete_home_media_url(old_webm, home_dir)
        delete_home_media_url(old_mp4, home_dir)
        if generated_poster_url and old_poster:
            delete_home_media_url(old_poster, home_dir)

        video.webm_path = webm_url
        video.mp4_path = mp4_url
        if generated_poster_url:
            video.poster_path = generated_poster_url
        video.duration_seconds = duration
        video.processing_status = "ready"
        video.processing_error = None
        video.source_path = None
        video.updated_at = utcnow()
        db.commit()
        public_cache.delete("public:home_videos")

        # Delete the original uploaded source after successful conversion
        source_file.unlink(missing_ok=True)
    except Exception as exc:
        logger.warning("Video conversion failed for %s: %s", video_id, exc)
        db.rollback()
        video = db.get(HomeVideo, video_id)
        if video:
            video.processing_status = "failed"
            video.processing_error = str(exc)[:490]
            video.updated_at = utcnow()
            db.commit()
    finally:
        db.close()


def process_product_video_item(video_id: uuid.UUID) -> None:
    """Convert one ProductVideo item inside its own DB session (safe for background worker)."""
    from app.models.product import ProductVideo

    settings = get_settings()
    home_dir = settings.resolved_home_upload_dir
    db = get_session_factory()()
    try:
        video = db.get(ProductVideo, video_id)
        if not video:
            return
        if not video.source_path:
            video.processing_status = "failed"
            video.processing_error = "Original source file is missing; please re-upload the video."
            video.updated_at = utcnow()
            db.commit()
            return

        source_file = Path(video.source_path).resolve()
        staging_root = (home_dir.resolve() / "_staging").resolve()
        if source_file.parent != staging_root or not source_file.is_file():
            video.processing_status = "failed"
            video.processing_error = "Staged video source file not found."
            video.updated_at = utcnow()
            db.commit()
            return

        old_webm = video.webm_path
        old_mp4 = video.mp4_path
        old_poster = video.poster_path if not video.custom_poster else None

        video.processing_status = "converting"
        video.processing_error = None
        video.updated_at = utcnow()
        db.commit()

        webm_url, mp4_url, generated_poster_url, duration = run_ffmpeg_conversion(
            source_file,
            home_upload_dir=home_dir,
            need_poster=not video.custom_poster or not video.poster_path,
        )

        delete_home_media_url(old_webm, home_dir)
        delete_home_media_url(old_mp4, home_dir)
        if generated_poster_url and old_poster:
            delete_home_media_url(old_poster, home_dir)

        video.webm_path = webm_url
        video.mp4_path = mp4_url
        if generated_poster_url:
            video.poster_path = generated_poster_url
        video.duration_seconds = duration
        video.processing_status = "ready"
        video.processing_error = None
        video.source_path = None
        video.updated_at = utcnow()
        db.commit()

        source_file.unlink(missing_ok=True)
    except Exception as exc:
        logger.warning("Product video conversion failed for %s: %s", video_id, exc)
        db.rollback()
        video = db.get(ProductVideo, video_id)
        if video:
            video.processing_status = "failed"
            video.processing_error = str(exc)[:490]
            video.updated_at = utcnow()
            db.commit()
    finally:
        db.close()


def _video_worker_loop() -> None:
    while True:
        kind, video_id = _video_queue.get()
        try:
            if kind == "product":
                process_product_video_item(video_id)
            else:
                process_video_item(video_id)
        except Exception:
            logger.exception("Unexpected error in video conversion worker for %s:%s", kind, video_id)
        finally:
            _video_queue.task_done()


def enqueue_video_conversion(video_id: uuid.UUID, kind: str = "home") -> None:
    """Queue a video for sequential conversion (DB-polled external worker in prod, daemon thread in dev)."""
    if get_settings().external_media_worker:
        return
    global _worker_thread
    with _worker_lock:
        if _worker_thread is None or not _worker_thread.is_alive():
            _worker_thread = threading.Thread(
                target=_video_worker_loop,
                name="ko-video-converter",
                daemon=True,
            )
            _worker_thread.start()
    _video_queue.put((kind, video_id))
