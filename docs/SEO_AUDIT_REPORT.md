# SEO Audit Report — Karnatik Organics (`qa-fixes`)

## Live Findings Before Fix (`https://karnatik-organics-s1ql.vercel.app`)
- `og:image` and `twitter:image` were relative (`/images/brand/og-preview.jpg`) in `frontend/index.html`.
- `og:url` and `<link rel="canonical">` were missing from static `frontend/index.html`.
- Meta description was `171` chars in `index.html` and `184` chars in `HomePage.tsx`.
- `/robots.txt` served `Sitemap: http://localhost:5173/sitemap.xml`.
- `/sitemap.xml` returned `503` (blocked by missing live cloud DB).
- `/login` and `/register` were missing `noIndex`.
- `/images/brand/og-preview.jpg` returned `200` (`115509` bytes, `image/jpeg`).

## Fixes Applied (`qa-fixes`)
- `frontend/index.html`: Full `https://karnatik-organics-s1ql.vercel.app/images/brand/og-preview.jpg` for `og:image` and `twitter:image`, added `og:url`, `<link rel="canonical">`, `mobile-web-app-capable`, shortened description to **`152` chars**.
- `frontend/src/components/SEOHead.tsx`, `HomePage.tsx`, `ShopPage.tsx`, `ProductDetailPage.tsx`: Removed `http://localhost:5173` fallback origin; shortened `HomePage.tsx` description to **`152` chars**.
- `frontend/src/pages/LoginPage.tsx`, `RegisterPage.tsx`: Added `noIndex`.
- `backend/app/api/v1/public.py`: Added `_resolve_public_base_url()` so `/robots.txt` and `/sitemap.xml` emit the Vercel origin instead of `localhost`.
- Regression test added: `tests/backend/test_seo_vercel.py` (**2/2 passed**).

## Verified Structural Checks
- One semantic `<h1>` verified across storefront pages (`CustomerLoginCard.tsx` provides `<h1>` for `/login`).
- Every admin page sets `SEOHead` with `noIndex`.
- Every `<img>` matched with `alt` attribute.
- `Organization`, `FAQPage`, `CollectionPage`, `Product`, and `BreadcrumbList` JSON-LD schemas present.

## Blocked / Pending
- Live `/sitemap.xml` remains `503` until a cloud `DATABASE_URL` is configured on Vercel.
- Live `/` and `/robots.txt` reflect fixes only after `qa-fixes` is merged, pushed, and deployed.
