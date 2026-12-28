# Test Cases & Verification Summary

*(Updated: 2026-12-28 — Playwright removed per project policy; all automated tests run locally without paid CI.)*

| Test ID | Category | Command / Scope | Expected | Actual | Status |
| --- | --- | --- | --- | --- | --- |
| TC-001 | Backend Suite | `.\backend\.venv\Scripts\python.exe -m pytest tests/backend -q` | All pass | **`78 passed`**, `11` warnings (`131.79s`) | **PASS** |
| TC-002 | Razorpay & Mock Gate | `test_phase2_3_4_features.py` (`ALLOW_MOCK_PAYMENTS` off vs on) | `503`/`403` when mock off & keys blank; create/verify/webhook/refund when enabled or keyed | Passed (`8/8`) | **PASS (Mock gated)** |
| TC-003 | Shiprocket (Mock Mode) | `test_mocked_shiprocket_lifecycle_and_rbac` | Create, AWB, owner track `200`, other user `403`, webhook token, cancel | Passed | **PASS (Mock)** |
| TC-004 | Customer Username & Our Story | `test_customer_username_change_duplicate_block_and_login_by_username`, `test_admin_our_story_edit_and_red_theme_default` | Username change/dup `409`/login, Our Story live, default `#9C2220` | Passed | **PASS** |
| TC-005 | GST Cart & Invoice | `test_gst_billing.py`, `test_live_gst_breakdown_on_cart` | Taxable + CGST/SGST/IGST accurate on cart & immutable invoice | Passed | **PASS** |
| TC-006 | Frontend Unit & UI Tests | `cd frontend && npm test` (`vitest run`) | All pass | **`7/7` files, `35/35` passed** (`17.90s`; `act(...)` warnings in `AppPages.test.tsx`) | **PASS** |
| TC-007 | TypeScript & Build | `cd frontend && npm run build` (`tsc -b && vite build`) | Zero errors | **Passed** (`built in 13.96s`) | **PASS** |
| TC-008 | Concurrency & Pool Load | `tests/backend/test_concurrency_and_pool.py` | Zero `QueuePool` timeouts under `100` cold + `200` concurrent `GET /api/v1/products` | All `200 OK` | **PASS** |
| TC-009 | Rate Limit & Cache | `tests/backend/test_cache_and_ratelimit.py` | Vercel trusted IP extraction + spoof rejection + cache invalidation | Passed | **PASS** |
| TC-010 | CSP & SEO Vercel Config | `tests/backend/test_seo_vercel.py` | `vercel.json` CSP/Google Maps/Razorpay + static OG + `robots.txt` | Passed | **PASS** |
| TC-011 | Docker & K8s Manifests | PyYAML `safe_load_all` on `docker-compose.yml` + `k8s/*.yaml` | Valid YAML | `10/10` files (`16` docs) valid; live container runtime not started | **PASS (YAML) / NOT RUN (Live)** |
| TC-012 | Dependency Audits | `pip-audit` & `npm audit` | Report advisories cleanly | `pillow 13.0.0 CVE-2026-137940` (no fix on PyPI yet); `npm audit` `2 high` dev-only (`jsdom`/`parse5`) | **AUDITED** |
| TC-013 | Unified Login | `test_unified_login_for_customer_and_admins` | Customers -> `/account`, Admins -> `/admin/dashboard` | Passed | **PASS** |
| TC-014 | Festival Themes | `FestivalTheme.test.tsx` | Admin-only switch; no top bar/toggle; flag wall & 3-jet flypast strictly on Independence/Republic Day | `5/5` passed | **PASS** |
| TC-015 | Dynamic Admin Perms & Content CRUD | `test_custom_perms_and_content.py` | Live tab add/remove, non-super-admin `403` on colours/branding, Ingredients & Story sections CRUD | `4/4` passed | **PASS** |
| TC-016 | Automated Monthly DB Backups | `tests/backend/test_db_backups.py` | `super_admin` RBAC `403`, path-traversal block, gzip/SHA-256 download, retention prune, `>18 MB` summary email fallback, monthly once-only schedule | `5/5` passed | **PASS** |
