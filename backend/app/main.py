"""FastAPI application entrypoint with hardened headers, CORS, media serving, and safe errors."""

import asyncio
import logging
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from app.api.v1.public import get_robots_txt, get_sitemap_xml
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.database import get_db

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """Construct configured FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        docs_url=None if settings.is_production else "/api/docs",
        redoc_url=None if settings.is_production else "/api/redoc",
        openapi_url=None if settings.is_production else "/api/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_origin_regex=(
            None
            if settings.is_production
            else r"^https?://(localhost|127\.0\.0\.1|\[::1\]|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)(:\d+)?$"
        ),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "X-Idempotency-Key"],
    )

    @app.middleware("http")
    async def enforce_body_size_and_security_headers(request: Request, call_next):
        path = request.url.path
        is_video_upload = (
            (
                path.startswith("/api/v1/admin/home-videos")
                or ("/api/v1/admin/products/" in path and "/videos" in path)
            )
            and request.method in ("POST", "PATCH")
            and not path.endswith("/retry")
            and not path.endswith("/reorder")
            and not path.endswith("/toggle")
        )
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                size = int(content_length)
            except ValueError:
                return JSONResponse(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    content={"error": {"code": "invalid_header", "message": "Invalid Content-Length header."}},
                )
            is_product_image_upload = (
                path.endswith("/images") and request.method == "POST"
            ) or (path.endswith("/replace") and request.method == "PUT")
            is_banner_upload = (
                path.startswith(
                    (
                        "/api/v1/admin/home-banners",
                        "/api/v1/admin/festivals",
                        "/api/v1/admin/pages/media/image",
                        "/api/v1/admin/settings/branding/",
                    )
                )
                and request.method in ("POST", "PATCH")
            )
            if is_video_upload:
                max_allowed = settings.max_video_upload_bytes + settings.max_banner_upload_bytes + 1_048_576
            elif is_banner_upload:
                max_allowed = (settings.max_banner_upload_bytes * 2) + 524_288
            elif is_product_image_upload:
                max_allowed = settings.max_upload_bytes + 262_144
            else:
                max_allowed = 1_048_576
            if size > max_allowed:
                return JSONResponse(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    content={"error": {"code": "payload_too_large", "message": "Request payload exceeds maximum allowed size."}},
                )

        req_timeout = (
            max(settings.request_timeout_seconds, 180)
            if is_video_upload
            else settings.request_timeout_seconds
        )
        try:
            response = await asyncio.wait_for(call_next(request), timeout=req_timeout)
        except asyncio.TimeoutError:
            return JSONResponse(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                content={
                    "error": {
                        "code": "request_timeout",
                        "message": "The request took too long to complete. Please try again.",
                    }
                },
            )
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(self), microphone=(), camera=()"
        )
        if request.url.path.startswith(
            ("/api/v1/auth", "/api/v1/account", "/api/v1/cart", "/api/v1/checkout", "/api/v1/orders", "/api/v1/admin")
        ):
            response.headers.setdefault("Cache-Control", "no-store, no-cache, must-revalidate, private")
            response.headers.setdefault("Pragma", "no-cache")
        if not request.url.path.startswith(("/api/docs", "/api/redoc")):
            response.headers.setdefault(
                "Content-Security-Policy",
                "default-src 'self'; img-src 'self' data: blob: https://*.razorpay.com; style-src 'self' 'unsafe-inline'; script-src 'self' https://checkout.razorpay.com; frame-src https://www.google.com https://api.razorpay.com https://checkout.razorpay.com; connect-src 'self' https://api.razorpay.com https://lumberjack.razorpay.com;",
            )
        if settings.cookie_secure:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": "http_error",
                    "message": str(exc.detail),
                }
            },
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        safe_errors = [
            {
                "field": ".".join(str(part) for part in err.get("loc", [])),
                "message": str(err.get("msg", "Invalid input")).removeprefix("Value error, "),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Please check the submitted fields and try again.",
                    "details": safe_errors,
                }
            },
        )

    @app.exception_handler(OperationalError)
    @app.exception_handler(ProgrammingError)
    async def db_operational_exception_handler(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        if settings.is_production:
            logger.error("Database operational error: %s", type(exc).__name__)
            msg = "Service temporarily unavailable."
        else:
            orig = getattr(exc, "orig", exc)
            first_line = str(orig).splitlines()[0] if orig else type(exc).__name__
            logger.error("Database error (%s): %s", type(exc).__name__, first_line)
            msg = (
                "Database unavailable or not initialized. Verify MySQL/PostgreSQL is running, "
                "backend/.env DATABASE_URL has valid credentials/port, and "
                f"'alembic upgrade head' + 'python -m app.seed' have run. ({first_line})"
            )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"error": {"code": "database_unavailable", "message": msg}},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": {
                    "code": "internal_server_error",
                    "message": "An unexpected error occurred. Please try again shortly.",
                }
            },
        )

    @app.get("/media/products/{filename}")
    def serve_product_media(filename: str):
        """Serve validated local product images safely (used in dev; Nginx serves in prod)."""
        if "/" in filename or "\\" in filename or ".." in filename or not filename.endswith(".webp"):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found.")
        upload_root = settings.resolved_upload_dir
        target = (upload_root / filename).resolve()
        if target.parent != upload_root or not target.is_file():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found.")
        return FileResponse(
            path=Path(target),
            media_type="image/webp",
            headers={
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'none'",
                "Cache-Control": "public, max-age=86400",
            },
        )

    @app.get("/media/home/{subdir}/{filename}")
    def serve_home_media(subdir: str, filename: str):
        """Serve validated local homepage banners, posters, branding assets, and videos safely."""
        if subdir not in {"banners", "videos", "posters", "branding"}:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media not found.")
        if "/" in filename or "\\" in filename or ".." in filename or not filename:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media not found.")
        ext_media_map = {
            ".webp": "image/webp",
            ".png": "image/png",
            ".ico": "image/x-icon",
            ".webm": "video/webm",
            ".mp4": "video/mp4",
        }
        suffix = Path(filename).suffix.lower()
        media_type = ext_media_map.get(suffix)
        if not media_type:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media not found.")
        home_subdir = (get_settings().resolved_home_upload_dir / subdir).resolve()
        target = (home_subdir / filename).resolve()
        if target.parent != home_subdir or not target.is_file():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media not found.")
        return FileResponse(
            path=Path(target),
            media_type=media_type,
            headers={
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'none'",
                "Cache-Control": "public, max-age=86400",
            },
        )

    @app.get("/", include_in_schema=False)
    def root_index():
        """Helpful status payload when hitting backend port directly instead of Vite/Nginx."""
        payload = {"status": "ok", "service": settings.app_name, "health": "/api/v1/health"}
        if not settings.is_production:
            payload["storefront_url"] = settings.public_base_url
            payload["docs"] = "/api/docs"
        return payload

    @app.get("/sitemap.xml", include_in_schema=False)
    def root_sitemap(db: Session = Depends(get_db)):
        return get_sitemap_xml(db)

    @app.get("/robots.txt", include_in_schema=False)
    def root_robots():
        return get_robots_txt()

    app.include_router(api_router)
    return app


app = create_app()
