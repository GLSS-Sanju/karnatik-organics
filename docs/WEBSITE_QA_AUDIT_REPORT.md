# Karnatik Organics — QA Audit & Fix Report

- **Branch:** `qa-fixes` (local only — **not** pushed or deployed)
- **Live Site Inspected (read-only):** `https://karnatik-organics-s1ql.vercel.app/`
- **Date:** 2026-12-25
- **Scope Rule Followed:** No real orders, payments, contact submissions, or load tests were executed against the live site. No secrets printed. Design and product content preserved.

---

## 1. Architecture Summary
- **Frontend (`frontend/`):** React 18 + TypeScript + Vite 6 + Tailwind CSS 3, React Router 7, `react-helmet-async`, Vitest 5 + Testing Library (`jsdom`).
- **Backend (`backend/`):** FastAPI + SQLAlchemy 2.0 + Alembic (`0010_spin_wheel`), Argon2id, double-submit CSRF + Origin validation, RBAC, audit logging, MySQL/PostgreSQL/SQLite support, Pytest 9.
- **Deployment (`vercel.json`):** Vercel Services (Beta on all plans) routing `/api/(.*)`, `/media/(.*)`, `/sitemap.xml`, `/robots.txt` → `backend` (`app.main:app`), and `/(.*)` → `frontend` (Vite SPA with fallback rewrite to `/index.html`).

---

## 2. Test Execution Summary (Real Results)

| Check / Suite | Result | Details |
| --- | --- | --- |
| Backend Pytest (full existing suite) | **PASS** | `48 passed, 7 warnings in 91.33s` (exit `0`) |
| Backend Pytest (new SEO regression test) | **PASS** | `tests/backend/test_seo_vercel.py`: `2 passed, 1 warning in 0.04s` (exit `0`) |
| Frontend TypeScript (`tsc -b --noEmit --force`) | **PASS** | `TSC_EXIT=0` |
| Frontend Production Build (`npm run build`) | **PASS** | `BUILD_EXIT=0` (`6.87s`, `dist/index.html` `3.26 kB`, CSS `67.41 kB` / `12.19 kB` gzip, `react-vendor` `182.36 kB` / `60.13 kB` gzip, `index` `185.56 kB` / `50.15 kB` gzip) |
| Frontend Vitest (`npx vitest run --no-file-parallelism`) | **PASS (with sandbox quirk)** | `Test Files 6 passed (6), Tests 31 passed (31)` (`17.29s`). Process exited `1` due to sandbox `EPERM` reading `C:\Users\Sanjay G L\package.json`. |
| `vercel.json` JSON validation | **PASS** | Valid JSON (`ConvertFrom-Json`) |
| Static security scan (`frontend/src` & `backend/app`) | **PASS** | Zero matches for `dangerouslySetInnerHTML`, `innerHTML`, `eval(`, `new Function`, `console.log(`, `shell=True`, `pickle.load`, or hardcoded secrets. |
| Image `alt` attribute scan (`frontend/src`) | **PASS** | Every `<img>` matched with `alt` attribute. |
| `npm audit --audit-level=low` | **WARN / FAIL (dev-only)** | `2 high` vulnerabilities in `devDependencies` (`jsdom@25.0.1` → `parse5@7.0.0 - 8.1.0`). Fix requires breaking upgrade `jsdom@31.3.0`. Zero vulnerabilities reported in runtime `dependencies`. |
| Lint (`eslint`) | **NOT RUN** | No `lint` script or ESLint config in `frontend/package.json`. |
| Live site read-only probe | **PARTIAL FAIL** | `/` → `200`; `/images/brand/og-preview.jpg` → `200` (`115509` bytes); `/robots.txt` → `200` (contains `localhost:5173`); `/api/v1/health`, `/sitemap.xml`, `/api/v1/public/home-banners` → **`503`** (`{"status":"degraded","database":"unreachable"}`). |
| Browser QA / Console / Network / Responsive (`320–1920px`) | **BLOCKED** | Chrome remote debugging unavailable (`ENOENT: DevToolsActivePort`). |
| Lighthouse (LCP/INP/CLS/FCP) | **NOT RUN** | Lighthouse / Chrome remote debugging unavailable. |
| axe-core WCAG 2.2 AA | **NOT RUN** | `axe-core` / Playwright not installed in project. |
| Cross-browser (Firefox, Edge, Safari, iOS, Android) | **NOT RUN** | No cross-browser automation runners configured locally. |

---

## 3. Issues Found (By Severity) & Fixes Applied

### P0 — Critical (Environment / Hosting Blocker — Not Fixed in Code)
- **Live database unreachable (`503`):** `GET https://karnatik-organics-s1ql.vercel.app/api/v1/health` returns `503 {"status":"degraded","database":"unreachable"}`. `/sitemap.xml` and `/api/v1/public/home-banners` also return `503`.
  - **Root cause:** No cloud-reachable MySQL/PostgreSQL `DATABASE_URL` configured in Vercel Environment Variables (backend defaults to `127.0.0.1:5432`).
  - **Action required (user):** Provision a cloud MySQL/PostgreSQL database, run Alembic migrations + seed, and set `DATABASE_URL`, `SECRET_KEY`, `APP_ENV=production`, `COOKIE_SECURE=true`, `PUBLIC_BASE_URL`, and `CORS_ALLOWED_ORIGINS` in Vercel.

### P1 — High (Auth / CSRF — Fixed & Already Pushed on `main` as `74cac52`)
- **`Untrusted request origin.` on live `/login` and `/admin/login`:**
  - **Root cause:** `_is_trusted_origin()` in `backend/app/api/deps.py` did not recognize Vercel same-origin deployment hosts when `PUBLIC_BASE_URL` / `CORS_ALLOWED_ORIGINS` remained at localhost defaults.
  - **Fix:** Added Vercel deployment URL env var trust + exact same-origin check (reading `x-forwarded-host`/`x-forwarded-proto` **only** when `VERCEL=1`), verified with unit tests in `tests/backend/test_auth_and_isolation.py`.

### P2 — Medium (Fixed on Local Branch `qa-fixes`)
1. **Relative `og:image` / `twitter:image` & missing `og:url` / `canonical` in static HTML:**
   - **File:** `frontend/index.html`
   - **Fix:** Set full `https://karnatik-organics-s1ql.vercel.app/images/brand/og-preview.jpg` for `og:image` and `twitter:image`, added `og:url` and `<link rel="canonical">`, and added `<meta name="mobile-web-app-capable" content="yes" />`.
2. **Meta description too long (`171` chars in `index.html`, `184` chars in `HomePage.tsx`):**
   - **Files:** `frontend/index.html`, `frontend/src/pages/HomePage.tsx`
   - **Fix:** Shortened to **`152` characters**: `"Give your skin the real soap. Karnatik Organics crafts small-batch handmade soaps in Karnataka with cold-pressed coconut oil, rich butters & botanicals."`
3. **`localhost:5173` fallback URLs in SEO helpers & pages:**
   - **Files:** `frontend/src/components/SEOHead.tsx`, `frontend/src/pages/HomePage.tsx`, `frontend/src/pages/ShopPage.tsx`, `frontend/src/pages/ProductDetailPage.tsx`
   - **Fix:** Updated fallback origin to `https://karnatik-organics-s1ql.vercel.app` and normalized leading slashes on `canonicalPath` and `ogImage`.
4. **`/robots.txt` (and `/sitemap.xml`) emitting `http://localhost:5173` on live Vercel:**
   - **File:** `backend/app/api/v1/public.py`
   - **Fix:** Added `_resolve_public_base_url()` using `VERCEL_PROJECT_PRODUCTION_URL` / `VERCEL_BRANCH_URL` / `VERCEL_URL` when `VERCEL=1` and `PUBLIC_BASE_URL` is unset or localhost.
5. **Missing `Permissions-Policy` header on static frontend HTML:**
   - **File:** `vercel.json`
   - **Fix:** Added `Permissions-Policy: geolocation=(self), microphone=(), camera=()` at top-level headers to match backend responses.
6. **Missing `noIndex` on auth pages (`/login`, `/register`):**
   - **Files:** `frontend/src/pages/LoginPage.tsx`, `frontend/src/pages/RegisterPage.tsx`
   - **Fix:** Added `noIndex` to match `ForgotPasswordPage`, `ResetPasswordPage`, `CartPage`, `CheckoutPage`, `CustomerDashboardPage`, and all admin pages.

### P3 — Low / Known Warnings (Not Changed)
- **`npm audit`:** 2 high vulnerabilities in dev-only `jsdom@25.0.1` (`parse5`). Upgrading requires breaking `jsdom@31.3.0`; left unchanged to avoid breaking Vitest.
- **Starlette deprecation warnings in pytest:** `HTTP_422_UNPROCESSABLE_ENTITY`, `HTTP_413_REQUEST_ENTITY_TOO_LARGE`, and `httpx` deprecation warning in `TestClient` (non-blocking).
- **React `act(...)` warnings in Vitest:** Test wrapper async effects emit warnings in `AppPages.test.tsx`; all 31 assertions pass.
- **Missing ESLint config:** No `lint` script exists in `frontend/package.json`.
- **Duplicate `frontend/vercel.json`:** Still present from earlier standalone deploy setup; confirm before deleting.
- **Persistent media & FFmpeg on Vercel:** Local disk uploads (`storage/products`, `storage/home`) are ephemeral on serverless functions and background FFmpeg threads won't survive request exit.

---

## 4. Modified & Added Files on `qa-fixes`
- `frontend/index.html`
- `frontend/src/components/SEOHead.tsx`
- `frontend/src/pages/HomePage.tsx`
- `frontend/src/pages/LoginPage.tsx`
- `frontend/src/pages/RegisterPage.tsx`
- `frontend/src/pages/ShopPage.tsx`
- `frontend/src/pages/ProductDetailPage.tsx`
- `backend/app/api/v1/public.py`
- `vercel.json`
- `tests/backend/test_seo_vercel.py` (new regression test)
- `WEBSITE_QA_AUDIT_REPORT.md` (this file)

*(Pre-existing local edit to `README.md` was left untouched. No commit/push/deploy performed for `qa-fixes`.)*
