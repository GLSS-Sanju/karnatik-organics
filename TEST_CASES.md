# Test Cases & Fixes Summary (`qa-fixes`)

| Test ID | Category | Description | Expected | Actual | Status | Priority | Fix |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TC-001 | Backend | Full pytest suite (`tests/backend`) | All pass | `48 passed, 7 warnings` (`91.33s`) | **PASS** | P1 | Existing + CSRF Vercel fix verified |
| TC-002 | SEO | `test_seo_vercel.py` (`og:image`, `twitter:image`, `og:url`, desc len, Vercel `robots.txt`) | Full `https://`, `120–160` chars, no `localhost` | `2 passed, 1 warning` (`0.04s`) | **PASS** | P2 | Fixed in `index.html`, `public.py` |
| TC-003 | Frontend | TypeScript (`tsc -b --noEmit --force`) | Zero errors | `TSC_EXIT=0` | **PASS** | P1 | Verified clean |
| TC-004 | Frontend | Production build (`npm run build`) | Zero errors | `BUILD_EXIT=0` (`6.16s`) | **PASS** | P1 | Verified clean |
| TC-005 | Frontend | Vitest (`--no-file-parallelism`) | All pass | `6/6` files, `31/31` tests (`15.41s`; sandbox `EPERM` exit `1`) | **PASS** | P1 | Verified after `CartContext.tsx` guard |
| TC-006 | Config | `vercel.json` JSON validation | Valid JSON | Valid (`ConvertFrom-Json`) | **PASS** | P2 | Added `Permissions-Policy` |
| TC-007 | Security | Static XSS/eval/secret scan | Zero hits | Zero hits | **PASS** | P0 | None needed |
| TC-008 | Security | `npm audit --audit-level=low` | Zero runtime vulns | `0` runtime, `2 high` dev-only (`jsdom`→`parse5`) | **WARN** | P3 | Documented (breaking upgrade) |
| TC-009 | Live Probe | `GET /api/v1/health`, `/sitemap.xml`, `/api/v1/public/home-banners` | `200 OK` | `503 database unreachable` | **FAIL** | P0 | External Vercel `DATABASE_URL` needed |
| TC-010 | Live Probe | `GET /`, `/images/brand/og-preview.jpg`, `/robots.txt` | `200 OK` | `200 OK` (`robots.txt` still has `localhost` until deployed) | **PARTIAL** | P2 | Fixed locally on `qa-fixes` |
| TC-011 | Lint | ESLint (`npm run lint`) | Zero lint errors | No `lint` script configured | **NOT RUN** | P3 | Not configured |
| TC-012 | Browser | Live console, network, responsive (`320–1920px`), cross-browser | No errors/overflow | `DevToolsActivePort` missing | **BLOCKED** | P2 | Enable Chrome remote debugging |
| TC-013 | Perf | Lighthouse Core Web Vitals | LCP≤2.5s, CLS≤0.1 | Not executed | **NOT RUN** | P2 | Requires Chrome/Lighthouse |
| TC-014 | A11y | axe-core WCAG 2.2 AA scan | Zero AA violations | Not executed | **NOT RUN** | P2 | Requires `axe-core`/browser |
