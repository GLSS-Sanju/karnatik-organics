# Bug Report — Karnatik Organics (`qa-fixes`)

| ID | Severity | Area | Status | Summary |
| --- | --- | --- | --- | --- |
| BUG-001 | P0 | Live Deployment / DB | **OPEN (External Config)** | Live `https://karnatik-organics-s1ql.vercel.app/api/v1/health`, `/sitemap.xml`, and `/api/v1/public/home-banners` return `503 {"status":"degraded","database":"unreachable"}` because no cloud-reachable `DATABASE_URL` is configured in Vercel. |
| BUG-002 | P1 | Auth / CSRF | **FIXED on `main` (`74cac52`)** | Live `/login` and `/admin/login` returned `403 Untrusted request origin.` because `_is_trusted_origin()` didn't trust Vercel same-origin deployment hosts. |
| BUG-003 | P2 | SEO / Social | **FIXED (`qa-fixes`)** | `frontend/index.html` used relative `/images/brand/og-preview.jpg` for `og:image` & `twitter:image`, missed `og:url` & `<link rel="canonical">`, and had a `171`-char meta description. |
| BUG-004 | P2 | SEO | **FIXED (`qa-fixes`)** | `HomePage.tsx` meta description was `184` chars; `SEOHead.tsx`, `HomePage.tsx`, `ShopPage.tsx`, and `ProductDetailPage.tsx` fell back to `http://localhost:5173`. |
| BUG-005 | P2 | SEO / Backend | **FIXED (`qa-fixes`)** | Live `/robots.txt` emitted `Sitemap: http://localhost:5173/sitemap.xml` (and `get_sitemap_xml` shared the same root cause). Fixed via `_resolve_public_base_url()` in `backend/app/api/v1/public.py`. |
| BUG-006 | P2 | Security Headers | **FIXED (`qa-fixes`)** | Live static HTML `/` lacked `Permissions-Policy`. Added to root `vercel.json`. |
| BUG-007 | P2 | SEO | **FIXED (`qa-fixes`)** | `/login` and `/register` were missing `noIndex` in `SEOHead`. Added `noIndex` to match the rest of auth/checkout/admin pages. |
| BUG-008 | P2 | Cart Validation | **FIXED (`qa-fixes`)** | `CartContext.tsx` accepted non-integer or `<= 0` quantities on guest `addToCart` / `updateQuantity`. Added integer/positive guards. |
| BUG-009 | P3 | Dependencies | **OPEN (Dev-only)** | `npm audit` reports 2 high vulnerabilities in dev-only `jsdom@25.0.1` → `parse5` (fix requires breaking `jsdom@31.3.0`). Zero runtime vulnerabilities. |
| BUG-010 | P3 | Tooling | **OPEN** | No ESLint / `lint` script configured in `frontend/package.json`. |
