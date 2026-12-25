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
