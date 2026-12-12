"""Public store metadata, contact form, newsletter, health, and SEO endpoints."""

from xml.sax.saxutils import escape

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_csrf
from app.core.config import get_settings
from app.core.database import get_db
from app.core.email import send_email_if_configured
from app.core.rate_limit import get_client_ip, rate_limiter
from app.core.security import hash_lookup_key
from app.models.operations import ContactMessage, NewsletterSubscriber
from app.models.product import Category, Product
from app.schemas.admin import ContactMessageIn, NewsletterSubscribeIn, PublicStoreInfoOut
from app.services.order_service import get_store_settings

router = APIRouter(tags=["public"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> Response:
    """Basic liveness and database connectivity check."""
    try:
        db.execute(text("SELECT 1"))
        return JSONResponse(status_code=200, content={"status": "ok", "database": "connected"})
    except OperationalError:
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "database": "unreachable"},
        )


@router.get("/public/store-info", response_model=PublicStoreInfoOut)
def get_public_store_info(db: Session = Depends(get_db)) -> PublicStoreInfoOut:
    """Return non-sensitive store configuration needed by the storefront."""
    row = get_store_settings(db)
    app_settings = get_settings()
    return PublicStoreInfoOut(
        business_name=row.business_name,
        business_email=row.business_email,
        business_phone=row.business_phone,
        whatsapp_number=row.whatsapp_number,
        business_address=row.business_address,
        shipping_fee_inr=row.shipping_fee_inr,
        free_shipping_threshold_inr=row.free_shipping_threshold_inr,
        cod_enabled=row.cod_enabled,
        upi_manual_enabled=row.upi_manual_enabled,
        upi_vpa=row.upi_vpa if row.upi_manual_enabled else "",
        upi_payee_name=row.upi_payee_name if row.upi_manual_enabled else "",
        newsletter_enabled=row.newsletter_enabled,
        google_maps_embed_url=row.google_maps_embed_url,
        payment_gateway_enabled=app_settings.payment_gateway_enabled,
    )


@router.post("/public/contact",status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def submit_contact_form(
    payload: ContactMessageIn,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """Validate and persist a customer inquiry locally (plus optional SMTP notification)."""
    ip = get_client_ip(request)
    rate_limiter.check("public_contact", ip, max_requests=5, window_seconds=300)

    msg = ContactMessage(
        name=payload.name,
        email=payload.email,
        phone=payload.phone,
        subject=payload.subject,
        message=payload.message,
    )
    db.add(msg)
    db.commit()

    store = get_store_settings(db)
    if store.business_email:
        send_email_if_configured(
            to_email=store.business_email,
            subject=f"[Karnatik Organics Contact] {payload.subject}",
            body_text=(
                f"From: {payload.name} <{payload.email}>\n"
                f"Phone: {payload.phone or 'N/A'}\n\n"
                f"{payload.message}"
            ),
        )

    return {"message": "Thank you for contacting Karnatik Organics. Your message has been received."}


@router.post("/public/newsletter", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def subscribe_newsletter(
    payload: NewsletterSubscribeIn,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """Subscribe an email address if newsletter is enabled in store settings."""
    ip = get_client_ip(request)
    rate_limiter.check("public_newsletter", ip, max_requests=5, window_seconds=300)

    store = get_store_settings(db)
    if not store.newsletter_enabled:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Newsletter subscriptions are currently disabled.",
        )

    email_digest = hash_lookup_key(payload.email, purpose="newsletter")
    existing = db.execute(
        select(NewsletterSubscriber).where(NewsletterSubscriber.email_hash == email_digest)
    ).scalar_one_or_none()
    if not existing:
        db.add(NewsletterSubscriber(email=payload.email, email_hash=email_digest))
        db.commit()

    return {"message": "Subscribed successfully."}


@router.get("/seo/sitemap.xml")
def get_sitemap_xml(db: Session = Depends(get_db)) -> Response:
    """Generate dynamic XML sitemap for static pages, categories, and active products with images."""
    base_url = get_settings().public_base_url.rstrip("/")
    static_routes = [
        ("/", "weekly", "1.0"),
        ("/shop", "daily", "0.9"),
        ("/ingredients", "monthly", "0.8"),
        ("/about", "monthly", "0.7"),
        ("/contact", "monthly", "0.7"),
        ("/terms", "yearly", "0.3"),
        ("/privacy", "yearly", "0.3"),
    ]

    categories = db.execute(
        select(Category).where(Category.is_active.is_(True)).order_by(Category.name.asc())
    ).scalars().all()
    products = (
        db.execute(
            select(Product)
            .options(joinedload(Product.images))
            .where(Product.is_active.is_(True))
            .order_by(Product.created_at.asc())
        )
        .unique()
        .scalars()
        .all()
    )

    items_xml = []
    for path, freq, priority in static_routes:
        loc = escape(f"{base_url}{path}")
        items_xml.append(
            f"<url><loc>{loc}</loc><changefreq>{freq}</changefreq><priority>{priority}</priority></url>"
        )
    for cat in categories:
        loc = escape(f"{base_url}/shop?category={cat.slug}")
        items_xml.append(
            f"<url><loc>{loc}</loc><changefreq>weekly</changefreq><priority>0.7</priority></url>"
        )
    for prod in products:
        lastmod = prod.updated_at.strftime("%Y-%m-%d")
        loc = escape(f"{base_url}/products/{prod.slug}")
        image_block = ""
        if prod.images:
            primaries = [img for img in prod.images if img.is_primary]
            primary_img = primaries[0] if primaries else prod.images[0]
            raw_path = primary_img.file_path
            img_url = raw_path if raw_path.startswith("http") else f"{base_url}{raw_path}"
            image_block = (
                f"<image:image><image:loc>{escape(img_url)}</image:loc>"
                f"<image:title>{escape(prod.name)}</image:title></image:image>"
            )
        items_xml.append(
            f"<url><loc>{loc}</loc><lastmod>{lastmod}</lastmod>"
            f"<changefreq>daily</changefreq><priority>0.8</priority>{image_block}</url>"
        )

    xml_doc = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'
        + "\n".join(items_xml)
        + "\n</urlset>\n"
    )
    return Response(content=xml_doc, media_type="application/xml")


@router.get("/seo/robots.txt")
def get_robots_txt() -> Response:
    """Serve robots.txt disallowing admin, account, checkout, and API endpoints."""
    base_url = get_settings().public_base_url.rstrip("/")
    body = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin/\n"
        "Disallow: /api/\n"
        "Disallow: /account\n"
        "Disallow: /cart\n"
        "Disallow: /checkout\n"
        "Disallow: /orders/\n"
        "Disallow: /order-confirmation/\n"
        f"Sitemap: {base_url}/sitemap.xml\n"
    )
    return Response(content=body, media_type="text/plain")
