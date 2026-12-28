# Test Cases & Verification Summary

*(Updated: 2026-12-28 — Pure PHP 8.1+ Hosty Care Edition + React Static Bundle; zero Python/Node/Composer required on server.)*

| Test ID | Category | Command / Scope | Expected | Actual | Status |
| --- | --- | --- | --- | --- | --- |
| TC-001 | PHP Syntax Lint | `php -l` on all files in `php_backend/` & `deploy/hostycare/public_html/api/` | Zero syntax errors | **`17/17` files passed** | **PASS** |
| TC-002 | Pure PHP CLI Smoke Test | `php php_backend/test_smoke.php` | Import `0001`–`0016` schema, seed 5 soaps idempotently, Fernet `enc:v1:` round-trip, Argon2id verify, `.sql.gz` backup + SHA-256 | **`PURE_PHP_TEST=ALL_PASSED`** | **PASS** |
| TC-003 | PHP HTTP E2E Suite | `php -S` + HTTP checks (with `0001`–`0016` SQLite DB) | Customer signup/login/cart/COD order/cancel stock restore, mock Razorpay `403`, Shiprocket track, `super_admin` unified login, Ganesh `custom_permissions` RBAC, backup download | **`PHP_E2E_SUITE=ALL_PASSED`** | **PASS** |
| TC-004 | Frontend Unit & UI Tests | `cd frontend && npm test` (`vitest run`) | All pass | **`7/7` files, `35/35` passed** (`act(...)` warnings in `AppPages.test.tsx`) | **PASS** |
| TC-005 | TypeScript & Static Bundle | `cd frontend && npm run build` (`tsc -b && vite build`) | Zero errors; copied to `deploy/hostycare/public_html/` | **Passed** | **PASS** |
| TC-006 | Dependency Audit (`frontend`) | `cd frontend && npm audit` | Report advisories | `2 high` dev-only (`jsdom`/`parse5`); zero runtime bundle impact | **AUDITED** |
