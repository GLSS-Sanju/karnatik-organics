# Security Architecture — Karnatik Organics

**Priority:** Highest (Core Architectural Pillar)

---

## 1. Threat Model & Trust Boundaries

1. **Public Storefront (`/` .. `/shop`, `/products/:slug`):** Untrusted internet/LAN visitors. Strict input sanitization, rate limiting, and non-enumerating auth error envelopes.
2. **Customer Zone (`/account`, `/cart`, `/checkout`, `/orders/*`):** Protected by `HttpOnly` `ko_customer_session` (`session_scope = 'customer'`), strict owner filtering (`WHERE user_id = current_customer.id`), and server-enforced pricing/stock/coupon authority.
3. **Administrator Console (`/admin/*`):** Isolated via `ko_admin_session` (`SameSite=Strict`, `session_scope = 'admin'`), granular RBAC permissions (`admins.manage`, `coupons.manage`, `crm.manage`, `notifications.read`, `orders.update`, etc.), optional RFC 6238 TOTP MFA, and immutable `audit_logs`.

---

## 2. Authentication & Password Security Controls

1. **Password Hashing (`HMAC-SHA512 + Argon2id`):** Every password is pre-hashed with keyed **HMAC-SHA512** (using `SECRET_KEY`) and processed through `argon2-cffi` **Argon2id** (`time_cost=3`, `memory_cost=65536` / 64 MiB, `parallelism=2`). Verification gracefully supports legacy un-peppered Argon2id hashes while all new registrations, password resets, and admin credential updates write `HMAC-SHA512 + Argon2id`.
2. **Cryptographic Credential & PII Protection at Rest:**
   - Login emails (`users.email_hash`), admin usernames (`admin_users.username_hash`), customer mobile numbers (`customer_profiles.mobile_hash`), and newsletter entries (`newsletter_subscribers.email_hash`) are stored as keyed 128-character **HMAC-SHA512** blind-index digests.
   - Stored customer/admin PII (`email`, `username`, `full_name`, `mobile_number`, `addresses`, order customer/address snapshots, saved payment preferences, CRM records, notifications, and contact inquiries) is encrypted transparently at rest via **Fernet (`AES-128-CBC + HMAC-SHA256`, `enc:v1:...`)**.
3. **Password Policy:** Minimum 10 characters, at least 1 uppercase, 1 lowercase, 1 digit, and 1 special character; rejects common leaked passwords and email/username substrings.
4. **Zero Password & Financial Secret Leakage Rule:**
   - `password_hash`, `token_hash`, and `totp_secret_encrypted` are excluded from every Pydantic response schema.
   - Raw card numbers, CVV/CVC, bank logins, and UPI PINs are never collected or stored (`customer_payment_preferences` permits only preferred mode `cod`/`upi_manual` and optional encrypted UPI VPA).
   - Customer views never expose internal product cost (`cost_price_inr`) or admin `ntfy_topic_url`.
5. **Dual-Scope Session Isolation & Cache Hardening:**
   - `ko_customer_session` (`SameSite=Lax`) and `ko_admin_session` (`SameSite=Strict`) are stored as 128-character **SHA-512** digests in `user_sessions` and verified against `session_scope`.
   - Authenticated/sensitive routes (`/api/v1/auth/*`, `/account/*`, `/cart/*`, `/checkout/*`, `/orders/*`, `/admin/*`) emit `Cache-Control: no-store, no-cache, must-revalidate, private` and `Pragma: no-cache`.
6. **Brute-Force Protection:**
   - Sliding-window rate limiter on `/auth/login`, `/auth/register`, `/auth/forgot-password`, `/admin/auth/login`, `/admin/auth/totp/*`, `/checkout`, `/products?search=`, and `/public/contact|newsletter`.
   - Reverse-proxy client IPs resolve strictly from validated `X-Real-IP` or rightmost `X-Forwarded-For` hops (`rate_limit.py`) to block `X-Forwarded-For` header spoofing.
7. **Admin Credential & Multi-Admin Governance:**
   - Admins may log in using either `email` or `username`, update their own credentials (`PATCH /api/v1/admin/auth/credentials` gated on current password + optional TOTP + session revocation), and `super_admin` (`admins.manage`) manages additional admin accounts while self-lockout / last-`super_admin` removal is blocked (`409 Conflict`).
   - High-privilege financial and destructive controls (`reports.read`, `investments.manage`, `data.reset`, `delivery.otp_override`) are isolated strictly to `super_admin`; wholesale `cost_price_inr` and investment figures are redacted from non-super-admin responses.
   - Doorstep 6-digit Delivery OTPs are stored encrypted for the owning customer (`delivery_otp_encrypted`) plus an `HMAC-SHA512` blind verifier (`delivery_otp_hash`) and are never leaked in admin or delivery-staff APIs; non-override roles cannot transition an order to `delivered` without matching the customer's OTP.

---

## 3. API, Transport, Concurrency & Webhook Hardening

- **Parameterized Queries:** 100% SQLAlchemy bound parameters (`select(...)`, `text(...).bindparams(...)`). Zero string concatenation in SQL.
- **Concurrent Stock & Coupon Integrity:** `SELECT ... FOR UPDATE` row locks prevent race-condition overselling during 10–15 minute `inventory_reservations` holds and guarantee single-use & max-member enforcement on `coupon_redemptions`.
- **XSS Prevention:** React escapes rendered text by default (`dangerouslySetInnerHTML` forbidden); backend sanitizes HTML/control characters (`sanitize_text`); `Content-Security-Policy` blocks inline script execution.
- **CSRF Defense:** Double-submit `ko_csrf_token` cookie + `X-CSRF-Token` request header verification + strict `Origin`/`Referer` allowlist check on mutations.
- **Webhook Signature Verification:** Constant-time `hmac.compare_digest` checks for Razorpay (`X-Razorpay-Signature`, HMAC-SHA256 over raw body), Shiprocket (`x-api-key` token), and generic `verify_webhook_signature()` (`HMAC-SHA512`/`SHA-256`).
- **Payment & Shipping Safe Mock Mode:** When `RAZORPAY_*` or `SHIPROCKET_*` keys are blank in `backend/.env`, local/test operations execute in deterministic mock mode with zero real charges or courier bookings. Never commit real keys or expose secrets to the frontend.
- **Container Security (`Dockerfile`, `k8s/`):** Multi-stage builds, non-root users (`10001` backend, `101` frontend), `.dockerignore` excludes `.env`/media/databases, and `k8s/02-secret.template.yaml` contains empty placeholders only.
- **CORS & Security Headers:** Strict `CORS_ALLOWED_ORIGINS` (no wildcard `*` with credentials), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Permissions-Policy: geolocation=(self), microphone=(), camera=()`, and `Strict-Transport-Security` when `COOKIE_SECURE=true`.
- **Error Handling & Debug Mode:** `APP_ENV=production` disables FastAPI `/docs`, `/redoc`, `/openapi.json`, and returns sanitized JSON error envelopes without stack traces.
- **CSV Formula Injection Mitigation:** Exported CSV/Excel cells starting with `=`, `+`, `-`, `@`, `\t`, `\r` are escaped via `sanitize_csv_cell`.

---

## 4. File Upload Security

1. Admin-only authenticated upload endpoint (`products.write` permission).
2. Allowlist extensions only: `.jpg`, `.jpeg`, `.png`, `.webp` (no `.svg` uploads from browsers).
3. Maximum upload size enforced at Nginx (`client_max_body_size 5M`) and FastAPI (`<= 5 MB` + global `1 MB` JSON body cap).
4. Actual image binary verified with `Pillow` (`Image.open()` + `verify()`), then re-encoded to strip EXIF GPS metadata and neutralize polyglot payloads.
5. Saved under random UUID filename inside private non-executable `UPLOAD_DIR/products/` and served with `X-Content-Type-Options: nosniff` + `Content-Security-Policy: default-src 'none'`.

---

## 5. Physical Server & Infrastructure Security

- **Database Isolation:** MySQL (`127.0.0.1:3306`) and PostgreSQL (`127.0.0.1:5432`) bind exclusively to loopback and are never exposed on WAN/public ports.
- **FastAPI Loopback Binding:** Uvicorn listens only on `127.0.0.1:8000` behind Nginx TLS/HTTPS (`deploy/nginx/karnatik-organics.conf`).
- **Auditability:** All login attempts, admin creations/credential changes, product mutations, order confirmations/tracking updates, CRM follow-ups, coupon edits, and store settings updates write structured entries to immutable `audit_logs`.
