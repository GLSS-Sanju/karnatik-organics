# Security Architecture — Karnatik Organics

**Priority:** Highest (Core Architectural Pillar)

---

## 1. Threat Model & Key Assets

- **Primary Assets:** Customer PII (name, email, mobile, delivery addresses), order/payment metadata, inventory integrity, administrator operational controls, local server host & database.
- **High-Risk Attack Vectors Mitigated:**
  - Credential stuffing & brute-force login against Customer/Admin auth.
  - Broken Object-Level Authorization (IDOR) where a customer alters an order number or address ID.
  - Privilege escalation (a customer session accessing `/admin/*` APIs).
  - Overselling / race conditions at checkout via concurrent requests.
  - Malicious file upload (SVG XSS, PHP/Python webshells, double-extension bypass, path traversal).
  - SQL Injection, Stored/Reflected XSS, CSRF, CSV formula injection, and internal error leakage.

---

## 2. Authentication & Password Security Controls

1. **Password Hashing:** `argon2-cffi` (Argon2id with OWASP-recommended parameters: memory cost ≥ 64 MiB, time cost ≥ 3, parallelism = 1/4). No plain-text storage, no reversible encryption.
2. **Password Policy:** Minimum 10 characters, at least 1 uppercase, 1 lowercase, 1 digit, and 1 special character; rejects common leaked passwords/email substrings.
3. **Zero Password Leakage Rule:**
   - `password_hash`, `token_hash`, and `totp_secret_encrypted` are excluded from every Pydantic response schema.
   - Admin customer endpoints serialize **only** ID, full name, email, mobile, registration date, account status, and order metadata.
   - Forgot-password never reveals an existing password and never leaks whether an email is registered.
4. **Dual-Scope Session Isolation:**
   - `ko_customer_session` (`SameSite=Lax`, `HttpOnly`, `Secure` when HTTPS) and `ko_admin_session` (`SameSite=Strict`, `HttpOnly`, `Secure` when HTTPS) are verified against distinct `session_scope` values in the database (`user_sessions`, PostgreSQL or MySQL/MariaDB).
   - Logging in as a customer can **never** satisfy an admin dependency, and logging out immediately sets `revoked_at = NOW()`.
5. **Brute-Force Protection:**
   - Dedicated sliding-window rate limiter on `/auth/login`, `/auth/register`, `/auth/forgot-password`, `/admin/auth/login`, `/admin/auth/totp/*`, `/checkout`, `/products?search=`, and `/public/contact|newsletter`. When behind a local proxy (`127.0.0.1` / `::1`), client IPs are resolved strictly from validated `X-Real-IP` or the rightmost `X-Forwarded-For` hop (never trusting client-spoofed left hops).
6. **Optional Admin MFA (TOTP):**
   - Admins can enroll RFC 6238 TOTP (`pyotp`) via `/admin/settings` and validate a 6-digit time-based code at `/admin/login`.

---

## 3. API, Transport & Application Hardening

- **Parameterized Queries:** 100% SQLAlchemy bound parameters (`select(...)`, `text(...).bindparams(...)`). Zero string concatenation in SQL.
- **XSS Prevention:** React escapes rendered text by default (`dangerouslySetInnerHTML` forbidden); backend sanitizes/strips HTML tags from user text inputs (reviews, contact messages, names); `Content-Security-Policy` header blocks inline script execution.
- **CSRF Defense:** Double-submit `ko_csrf_token` cookie + `X-CSRF-Token` request header verification + strict `Origin`/`Referer` allowlist check on state-changing requests.
- **IDOR Prevention:** All customer order, tracking, cancel, profile, and address endpoints filter explicitly with `WHERE user_id = current_customer.id` and return `404 Not Found` or `403 Forbidden` cleanly.
- **CORS:** Strictly configured from `.env` (`CORS_ALLOWED_ORIGINS`); no wildcard `*` with credentials.
- **Error Handling & Debug Mode:** `APP_ENV=production` disables FastAPI `/docs`, `/redoc`, `/openapi.json`, and installs global exception handlers returning generic error codes while logging structured details server-side.
- **CSV Formula Injection Mitigation:** Exported CSV/Excel cells starting with `=`, `+`, `-`, `@`, `\t`, `\r` are safely prefixed with `'` or written as string cells.

---

## 4. File Upload Security

1. Admin-only authenticated upload endpoint (`products.write` permission).
2. Allowlist extensions only: `.jpg`, `.jpeg`, `.png`, `.webp` (**no `.svg` uploads** from browsers due to embedded `<script>` XSS risk).
3. Maximum upload size enforced both at Nginx (`client_max_body_size 5M`) and FastAPI (`<= 5 MB`).
4. Actual binary content inspected via `Pillow` (`Image.open()` + `verify()`), then **re-encoded cleanly** to WebP/JPEG/PNG to strip EXIF GPS data and neutralize any polyglot payload.
5. Saved under random UUID filename (`<uuid>.webp`) inside `UPLOAD_DIR/products/`, completely outside executable code/static JS folders.
6. Served with `X-Content-Type-Options: nosniff` and `Content-Security-Policy: default-src 'none'`.

---

## 5. Physical Server & Infrastructure Security

- **Database Isolation:** PostgreSQL (`5432`) or MySQL/MariaDB (`3306`) bound strictly to `127.0.0.1` (`listen_addresses = 'localhost'` / `bind-address = 127.0.0.1`). Never exposed on LAN/WAN.
- **OS Firewall (UFW):** Default deny incoming; allow only `80/tcp`, `443/tcp`, and hardened `22/tcp` (ideally LAN-only).
- **SSH Hardening:** Key-based auth only, `PermitRootLogin no`, `PasswordAuthentication no`, `fail2ban` active.
- **TLS/HTTPS:** TLS 1.2/1.3 via Nginx + Let's Encrypt Certbot (public) or local trusted CA (LAN), HSTS header when public HTTPS is enabled.
- **Secrets Management:** `.env` permissions `0600` owned by service account, excluded in `.gitignore`, never hardcoded in code.
- **Audit Logging:** All admin logins, failed admin logins, customer account status changes, product deletions, inventory adjustments, order transitions, and store setting updates record immutable `audit_logs` entries.
