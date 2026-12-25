# Fixes Implemented (`qa-fixes`)

1. **`backend/app/api/deps.py` & `tests/backend/test_auth_and_isolation.py` (pushed on `main` as `74cac52`):**
   - Fixed `Untrusted request origin.` on Vercel `/login` and `/admin/login` by trusting Vercel deployment URL env vars and exact same-origin hosts (`x-forwarded-host` / `x-forwarded-proto` consulted only when `VERCEL=1`).
2. **`frontend/index.html` (`2df0554`):**
   - Changed `og:image` and `twitter:image` to full `https://karnatik-organics-s1ql.vercel.app/images/brand/og-preview.jpg`.
   - Added `og:url` and `<link rel="canonical">`.
   - Shortened meta description from `171` to **`152` characters**.
   - Added `<meta name="mobile-web-app-capable" content="yes" />`.
3. **`frontend/src/components/SEOHead.tsx`, `HomePage.tsx`, `ShopPage.tsx`, `ProductDetailPage.tsx` (`2df0554`):**
   - Replaced `http://localhost:5173` fallback origin with `https://karnatik-organics-s1ql.vercel.app`; shortened `HomePage.tsx` meta description from `184` to **`152` characters**.
4. **`frontend/src/pages/LoginPage.tsx` & `RegisterPage.tsx` (`2df0554`):**
   - Added `noIndex` to match the other auth/checkout/account/admin pages.
5. **`backend/app/api/v1/public.py` (`2df0554`):**
   - Added `_resolve_public_base_url()` so `/robots.txt` and `/sitemap.xml` never leak `http://localhost:5173` on Vercel.
6. **`vercel.json` (`2df0554`):**
   - Added `Permissions-Policy: geolocation=(self), microphone=(), camera=()` header.
7. **`tests/backend/test_seo_vercel.py` (`2df0554`):**
   - Added 2 regression tests for static OG/Twitter/canonical tags, description length, and Vercel `robots.txt`.
8. **`frontend/src/context/CartContext.tsx` (`qa-fixes`):**
   - Added integer/positive quantity guards to guest `addToCart` (`>= 1` integer) and `updateQuantity` (integer). Verified with `tsc -b`, `npm run build` (`6.11s`), and Vitest (`6/6` files, `31/31` tests).
