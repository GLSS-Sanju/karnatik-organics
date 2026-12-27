"""SEO metadata and Vercel origin safety regression tests."""

from pathlib import Path
import re


def test_index_html_has_full_https_og_and_short_description():
    index_path = Path(__file__).resolve().parents[2] / "frontend" / "index.html"
    html = index_path.read_text(encoding="utf-8")

    og_image = re.search(r'<meta\s+property="og:image"\s+content="([^"]+)"', html)
    twitter_image = re.search(r'<meta\s+name="twitter:image"\s+content="([^"]+)"', html)
    og_url = re.search(r'<meta\s+property="og:url"\s+content="([^"]+)"', html)
    canonical = re.search(r'<link\s+rel="canonical"\s+href="([^"]+)"', html)
    desc = re.search(r'<meta\s+name="description"\s+content="([^"]+)"', html)

    assert og_image and og_image.group(1).startswith("https://")
    assert twitter_image and twitter_image.group(1).startswith("https://")
    assert og_url and og_url.group(1).startswith("https://")
    assert canonical and canonical.group(1).startswith("https://")
    assert desc and 120 <= len(desc.group(1)) <= 160, f"Unexpected desc length: {len(desc.group(1)) if desc else 0}"


def test_robots_txt_uses_vercel_url_instead_of_localhost(monkeypatch):
    from app.api.v1.public import get_robots_txt

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_PROJECT_PRODUCTION_URL", "karnatik-organics-s1ql.vercel.app")
    resp = get_robots_txt()
    body = resp.body.decode("utf-8")
    assert "Sitemap: https://karnatik-organics-s1ql.vercel.app/sitemap.xml" in body
    assert "localhost" not in body


def test_csp_allows_google_maps_and_razorpay_on_api_and_vercel(client):
    import json

    vercel_cfg = json.loads((Path(__file__).resolve().parents[2] / "vercel.json").read_text(encoding="utf-8"))
    global_headers = next(h["headers"] for h in vercel_cfg["headers"] if h["source"] == "/(.*)")
    vercel_csp = next(h["value"] for h in global_headers if h["key"] == "Content-Security-Policy")

    api_resp = client.get("/api/v1/public/store-info")
    api_csp = api_resp.headers.get("Content-Security-Policy", "")

    for csp in (vercel_csp, api_csp):
        assert "https://www.google.com" in csp
        assert "https://checkout.razorpay.com" in csp
        assert "https://api.razorpay.com" in csp
        assert "default-src 'self'" in csp
