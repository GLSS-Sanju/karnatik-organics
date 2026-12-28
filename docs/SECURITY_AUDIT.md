# Security Audit — Karnatik Organics (`2026-12-28`)

## Verified Passing Controls
- **Mock Payment Fail-Closed Gating (`6ed2f0a`, `fa3a384`):** Added `ALLOW_MOCK_PAYMENTS` (default `false`), ignored automatically when `is_production` or `VERCEL=1`. Without it, `/api/v1/payments/razorpay/mock-signature` returns `403`, mock webhook secrets are rejected, and `/create-order` returns a clean `503` instead of marking unpaid orders paid.
- **CSRF & Origin Validation:** Double-submit cookie (`ko_csrf_token`) + `X-CSRF-Token` header + strict origin checking (`backend/app/api/deps.py`). Trusts Vercel deployment URLs & exact same-origin hosts (`VERCEL=1` only for forwarded headers).
- **Rate Limiting & Proxy IP Extraction (`6ed2f0a`):** `get_client_ip()` in `backend/app/core/rate_limit.py` honors `x-real-ip` / `x-vercel-forwarded-for` / rightmost `x-forwarded-for` on Vercel (`VERCEL=1`) or loopback proxy only, preventing shared-bucket lockouts while blocking client header spoofing.
- **Auth, Passwords & RBAC:** Argon2id + HMAC-SHA512 passwords, HttpOnly session cookies, 3-tier RBAC with dynamic per-admin `custom_permissions`, customer/admin session isolation, `super_admin`-only branding/theme edits, TOTP 2FA mandatory in production, non-enumerating password reset.
- **SQLi / XSS / Command Safety:** SQLAlchemy parameterized queries, React escaping (zero `dangerouslySetInnerHTML`, `innerHTML`, `eval`, or `new Function` hits in `frontend/src`), no `shell=True`, `pickle.load`, or live secrets in git; blank `BOOTSTRAP_ADMIN_PASSWORD=` in `.env.example`.
- **Pay-Once Safety:** `X-Idempotency-Key` checkout idempotency + double-payment guard + admin reconciliation endpoint.
- **Security Headers & CSP (`fa3a384`):** Both FastAPI (`backend/app/main.py`) and `vercel.json` emit `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, HSTS, and Content-Security-Policy compatible with Google Maps (`ContactPage.tsx`) and Razorpay Checkout.

## Open / External Items
- **Pending Upstream CVEs:**
  - Python `pip-audit`: `pillow 13.0.0` (`CVE-2026-137940`) — no fixed release available yet on PyPI.
  - Frontend `npm audit`: `jsdom@25.0.1` -> `parse5@7.0.0 - 8.1.0` (`2 high`, dev/test-only; not included in production `dist/`).
- **Live Vercel Environment Variables:** Configure `APP_ENV=production`, strong `SECRET_KEY`, `COOKIE_SECURE=true`, cloud `DATABASE_URL`, `PUBLIC_BASE_URL`, `CORS_ALLOWED_ORIGINS`, and Razorpay keys in Vercel before live production traffic.
- **Local Upload Ephemerality on Vercel:** Product/banner/video uploads write to local filesystem storage (`backend/app/core/storage.py`); persistent cloud object storage + dedicated video worker would be needed only for serverless Vercel deployments (50 GB NVMe VPS disk works natively).
- **Not Executed:** External penetration test / OWASP ZAP scan against the live domain.
