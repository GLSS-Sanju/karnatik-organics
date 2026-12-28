# Fixes Implemented (`qa-fixes` -> `2026-12-28`)

1. **`backend/app/api/deps.py` & `tests/backend/test_auth_and_isolation.py` (`74cac52`):**
   - Trusted Vercel deployment URL env vars and exact same-origin hosts (`x-forwarded-host` / `x-forwarded-proto` consulted only when `VERCEL=1`).
2. **`frontend/index.html`, `SEOHead.tsx`, `HomePage.tsx`, `LoginPage.tsx`, `RegisterPage.tsx`, `public.py`, `vercel.json` (`2df0554`):**
   - Fixed canonical/OG metadata, `robots.txt` / `sitemap.xml` public base URL resolution, `noIndex` auth pages, `Permissions-Policy`, `mobile-web-app-capable`, and guest `CartContext.tsx` integer quantity validation.
3. **Unified Login, RBAC Tabs, Content CRUD, `#9C2220` Theme & Festival Controls (`2b5498f`):**
   - Merged admin + customer login into `/login`; removed unused `AdminLoginPage.tsx`, `BotanicalOrnaments.tsx`, and `Doorstep Delivery Assignment & Auto OTP` admin panel; removed storefront festival top bar & visitor toggle; added `custom_permissions`, `ingredient_entries` (`0014`), and `story_sections` (`0015`); locked branding colour edits to `super_admin`.
4. **Mock Payment Gate, SQLite Concurrency Pool & Product Cache (`6ed2f0a`):**
   - Added `ALLOW_MOCK_PAYMENTS` (default `false`, always disabled in production & on Vercel) across `config.py`, `razorpay_service.py`, `payments.py`, and `order_service.py`.
   - Switched file SQLite to `NullPool` + WAL + `busy_timeout=10000` (`database.py`) and added `30s` public cache (`cache.py`) on non-search `GET /api/v1/products`, verified under `100` & `200` concurrent requests (`test_concurrency_and_pool.py`).
   - Updated `get_client_ip()` in `rate_limit.py` for Vercel forwarded IP headers (`test_cache_and_ratelimit.py`).
   - Cleared sample `BOOTSTRAP_ADMIN_PASSWORD` in `.env.example`.
5. **Frontend Checkout Handling, CSP Parity, Consent Banner & Canvas Test Stub (`fa3a384`):**
   - Updated `CheckoutPage.tsx` error handling/copy when payment keys are missing (`503`).
   - Aligned `main.py` & `vercel.json` CSP headers for Google Maps + Razorpay Checkout (`test_seo_vercel.py`).
   - Removed unused `"Local Usage Analytics"` option from `CookieConsentBanner.tsx` & `ContactPage.tsx`.
   - Added `HTMLCanvasElement.prototype.getContext` stub in `frontend/src/testSetup.ts`.
