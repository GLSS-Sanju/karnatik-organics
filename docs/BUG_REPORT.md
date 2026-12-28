# Bug Report — Karnatik Organics (`2026-12-28`)

| ID | Severity | Area | Status | Summary |
| --- | --- | --- | --- | --- |
| BUG-001 | P0 | Live Deployment / DB | **OPEN (External Config)** | Live `https://karnatik-organics-s1ql.vercel.app/api/v1/health`, `/sitemap.xml`, and public routes return `503` until cloud-reachable `DATABASE_URL`, `APP_ENV=production`, `SECRET_KEY`, `COOKIE_SECURE=true`, `PUBLIC_BASE_URL`, `CORS_ALLOWED_ORIGINS`, and Razorpay keys are configured in Vercel. |
| BUG-002 | P1 | Auth / CSRF | **FIXED (`74cac52`)** | Live `/login` returned `403 Untrusted request origin.` because `_is_trusted_origin()` didn't trust Vercel same-origin deployment hosts. |
| BUG-003 | P2 | SEO / Social | **FIXED (`2df0554`)** | `frontend/index.html` used relative `/images/brand/og-preview.jpg` for `og:image` & `twitter:image`, missed `og:url` & `<link rel="canonical">`, and had a `171`-char meta description. |
| BUG-004 | P2 | SEO | **FIXED (`2df0554`)** | `HomePage.tsx` meta description was `184` chars; `SEOHead.tsx` and storefront pages fell back to `http://localhost:5173`. |
| BUG-005 | P2 | SEO / Backend | **FIXED (`2df0554`)** | Live `/robots.txt` emitted `Sitemap: http://localhost:5173/sitemap.xml` (and `get_sitemap_xml` shared the same root cause). Fixed via `_resolve_public_base_url()` in `backend/app/api/v1/public.py`. |
| BUG-006 | P2 | Security Headers | **FIXED (`2df0554`, `fa3a384`)** | Added `Permissions-Policy` and aligned CSP (`script-src` / `frame-src` / `connect-src`) across `backend/app/main.py` and `vercel.json` for Google Maps and Razorpay Checkout. |
| BUG-007 | P2 | SEO | **FIXED (`2df0554`)** | Added `noIndex` to `/login` and `/register`. |
| BUG-008 | P2 | Cart Validation | **FIXED (`qa-fixes`)** | Added integer and positive quantity guards to guest `addToCart` and `updateQuantity` in `CartContext.tsx`. |
| BUG-009 | P3 | Dependencies | **OPEN (Dev-only)** | `npm audit` reports 2 high vulnerabilities in dev-only `jsdom@25.0.1` -> `parse5` (fix requires breaking `jsdom@31.3.0`). `pip-audit` reports `pillow 13.0.0` (`CVE-2026-137940`, no patched release published yet on PyPI). |
| BUG-010 | P3 | Tooling | **OPEN** | No ESLint / `lint` script configured in `frontend/package.json`. |
| BUG-011 | P0 | Payment Security | **FIXED (`6ed2f0a`, `fa3a384`)** | Mock Razorpay signatures/webhooks previously accepted when keys were blank outside production; gated strictly behind `ALLOW_MOCK_PAYMENTS=false` default (disabled in production and on `VERCEL=1`), returning `503` when keys are missing. |
| BUG-012 | P1 | Concurrency / DB Pool | **FIXED (`6ed2f0a`)** | 100 concurrent `GET /api/v1/products` requests hit SQLite `QueuePool limit` timeouts; switched file SQLite to `NullPool` + WAL + `busy_timeout=10000` and cached non-search `GET /api/v1/products` responses (`30s`), verified at `100` & `200` concurrent requests (`200 OK`). |
| BUG-013 | P1 | Rate Limiting on Vercel | **FIXED (`6ed2f0a`)** | `get_client_ip()` in `backend/app/core/rate_limit.py` updated to trust Vercel forwarded client IP headers when `VERCEL=1` without trusting spoofable headers on direct origins. |
| BUG-014 | P2 | Config Hygiene & Consent UI | **FIXED (`6ed2f0a`, `fa3a384`)** | Replaced sample password in `.env.example` with blank `BOOTSTRAP_ADMIN_PASSWORD=`, removed unused `"Local Usage Analytics"` toggle from `CookieConsentBanner.tsx`, and stubbed canvas `getContext` in `frontend/src/testSetup.ts`. |
