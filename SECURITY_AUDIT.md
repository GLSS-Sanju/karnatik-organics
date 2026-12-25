# Security Audit — Karnatik Organics (`qa-fixes`)

## Verified Passing Controls
- **CSRF & Origin Validation:** Double-submit cookie (`ko_csrf_token`) + `X-CSRF-Token` header + strict origin checking (`backend/app/api/deps.py`). Updated to trust Vercel deployment URLs & exact same-origin hosts (`VERCEL=1` only for forwarded headers). Verified by `test_csrf_required_on_mutations` and `test_vercel_same_origin_trusted_in_csrf`.
- **Auth & Password Hashing:** Argon2id hashing, HttpOnly session cookies, RBAC enforcement, customer/admin session isolation, TOTP 2FA mandatory in production, non-enumerating password reset.
- **SQLi / XSS / Command Safety:** SQLAlchemy parameterized queries, React escaping (zero `dangerouslySetInnerHTML`, `innerHTML`, `eval`, or `new Function` hits in `frontend/src`), no `shell=True`, `pickle.load`, or hardcoded secrets found in static scan.
- **Pay-Once Safety:** `X-Idempotency-Key` checkout idempotency + double-payment guard + admin reconciliation endpoint (`test_checkout_idempotency_prevents_duplicate_orders_and_double_payment`).
- **Live Security Headers (verified on `/` and `/api/v1/health`):** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Strict-Transport-Security: max-age=63072000; includeSubDomains; preload`. Backend also sets `CSP` and `Permissions-Policy`.

## Fixes Applied (`qa-fixes`)
- Added `Permissions-Policy: geolocation=(self), microphone=(), camera=()` to root `vercel.json` for static frontend HTML parity.

## Open / External Items
- **Dev-only `npm audit` findings:** `jsdom@25.0.1` → `parse5@7.0.0 - 8.1.0` (`2 high`, DoS via low-surrogate pairing). Not bundled in production `dist/`. Fix requires breaking `jsdom@31.3.0`.
- **Live DB / Env Vars:** Ensure `APP_ENV=production`, strong `SECRET_KEY`, `COOKIE_SECURE=true`, `DATABASE_URL`, `PUBLIC_BASE_URL`, and `CORS_ALLOWED_ORIGINS` are configured in Vercel.
- **Persistent Media / FFmpeg:** Local disk uploads are ephemeral on Vercel serverless functions.
- **Not Executed:** Dynamic penetration testing / OWASP ZAP scan (not installed locally).
