# Client Confirmation, Cost Revision & Technical Roadmap — Karnatik Organics

**Document Type:** Scope Update, Cost Revision & Client Approval Draft  
**Project:** Karnatik Organics — Handmade Soap & Skincare E-Commerce Platform  
**Date:** `2026-12-28`  
**Status:** **Draft — Pending Client Confirmation** *(no quotation figure invented; no feature marked approved without signature)*  
**Reference Agreement:** [PROJECT-PAYMENT-AGREEMENT.md](./PROJECT-PAYMENT-AGREEMENT.md)

---

## 1. Existing Base Project Scope *(Original Quotation)*

- **Customer Storefront (`19` routes, React 18 + TypeScript + Vite + Tailwind CSS):** Home, Shop (search/filter/sort/pagination), Product Details (multi-photo/video gallery & verified reviews), Ingredients, Our Story, Contact (consent-gated Google Maps), Cart & guest cart merge, Checkout (low-stock holds, GPS/PIN check), Order Confirmation & Live Tracking, 24-hour cancel lock, Legal pages, Unified Login (`/login`), Customer Account dashboard (`/account`).
- **Isolated Admin Console (`/admin/*`):** 3-tier RBAC (`super_admin`, `store_manager`, `order_staff`) with dynamic per-admin `custom_permissions`, Dashboard KPIs / P&L / CRM follow-ups, Products / Categories / Media, Ingredients & multi-section Our Story CRUD, Banners / Ticker / Videos / Festivals / Page Builder, Coupons, Orders / Inventory / Reports / Audit Logs / Settings.
- **Backend, DB & Security (`FastAPI` + `SQLAlchemy 2.0` + `Alembic` `0001`–`0016_db_backups`):** MySQL / MariaDB / PostgreSQL / SQLite support, Argon2id + HMAC-SHA512 passwords, Fernet PII encryption, CSRF + Origin validation, rate limiting, Razorpay & Shiprocket integrations, Nginx / Docker Compose / Kubernetes manifests.

---

## 2. Proposed / Additional Features Matrix *(Pending Client Confirmation)*

*(Select one status box per feature before signing. Do not bill items already settled in the base quotation.)*

| # | Feature | Codebase Status | Complexity | Est. Hours | Suggested Fee (`INR ₹`) | Client Status |
|---|---|---|---|---:|---:|---|
| 1 | **Website Theme & Colour Customization** (`#9C2220` default, dynamic colours, `super_admin` lock) | Built (`0011_branding_theme`) | Medium | 8 hrs | ₹8,000 | `[ ] Chargeable  [ ] Included  [ ] Deferred` |
| 2 | **Dynamic GSTIN & Product-Wise GST % Management** (CGST/SGST/IGST + immutable invoice) | Built (`0012_gst_billing`) | High | 12 hrs | ₹14,000 | `[ ] Chargeable  [ ] Included  [ ] Deferred` |
| 3 | **Gmail-Based Password Recovery (Live SMTP Wiring & Delivery QA)** | Built in code; needs App Password + live test | Low–Medium | 3 hrs | ₹3,500 | `[ ] Chargeable  [ ] Included  [ ] Deferred` |
| 4 | **Automatic Monthly Database Backup (Scheduler + Admin Download + Email Delivery)** | **Built (`0016_db_backups`)** | High | 10 hrs | ₹12,000 | `[ ] Chargeable  [ ] Included  [ ] Deferred` |
| 5 | **Lucky Spin Wheel (4–15 slices, server RNG, spin limits, Admin UI)** | Built (`0010_spin_wheel`) | Medium–High | 10 hrs | ₹11,500 | `[ ] Chargeable  [ ] Included  [ ] Deferred` |
| 6 | **Admin Dashboard Logo, Favicon & OG Image Management** (WebP sanitize + restore) | Built (`0011_branding_theme`) | Low–Medium | 5 hrs | ₹5,500 | `[ ] Chargeable  [ ] Included  [ ] Deferred` |
| 7 | **Complete Testing, Debugging & Security Verification** (`78` pytest, `35/35` Vitest, concurrency/CSP/mock-gate/backup audit) | Verified | High | 12 hrs | ₹14,000 | `[ ] Chargeable  [ ] Included  [ ] Deferred` |
| | **Total If All 7 Enhancements Are Chargeable** | | | **60 hrs** | **₹68,500** | *(or ₹29,500 for items 3, 4 & 7 only; ₹12,000 for item 4 only)* |

---

## 3. Revised Quotation Summary (`INR ₹`)

| Line Item | Amount (`INR ₹`) |
|---|---:|
| Original Base Project Quotation | **`[ORIGINAL_QUOTE]`** |
| Approved Additional Features Total | **`[APPROVED_ADDONS_TOTAL]`** |
| **Revised Subtotal** | **`[ORIGINAL_QUOTE + APPROVED_ADDONS_TOTAL]`** |
| GST *(18% if Service Provider is GST-registered; else N/A)* | `[18% / N/A]` |
| **Revised Total Project Cost** | **`[REVISED_TOTAL]`** |
| Less: Payments Already Received | `[AMOUNT_PAID]` |
| **Net Balance Payable** | **`[BALANCE_DUE]`** |

### Separate Recurring Third-Party Costs *(Paid Directly by Client)*
- **Domain Name (`.in` / `.com`):** ~₹700 – ₹1,200 / year
- **Python-Capable Hosting / VPS + DB:** ~₹400 – ₹1,500 / month *(note: PHP-only shared plans with Python disabled cannot host the FastAPI backend)*
- **Gmail / SMTP Email:** ₹0/mo on standard Gmail App Password (up to 500 emails/day) or ~₹600+/mo for Google Workspace
- **Razorpay Gateway:** ₹0 setup / ~2% + GST per online transaction
- **Shiprocket Shipping:** Wallet-based per shipment (~₹45–₹90+ per parcel depending on weight/zone)
- **SSL Certificate:** ₹0 (Let's Encrypt / platform SSL)

---

## 4. Expected Delivery Timeline & Payment Milestones

- **Delivery Timeline (Approved Remaining Work — Feature 4 + Feature 3 Live Gmail Setup):** **5–7 business days** after written approval and receipt of Gmail App Password + hosting credentials.
- **Milestone Split for Approved Additional Charges (`[APPROVED_ADDONS_TOTAL]`):**
  - **50%** upon Change Request approval (before Feature 4 coding starts).
  - **50%** upon live verification (scheduled monthly backup download, email delivery, and Gmail password reset) and handover.
- **Warranty & Support:** 30 calendar days post-handover for reproducible defects in delivered code under documented hosting configuration. Excludes unapproved server edits, ISP/domain changes, or third-party provider outages. Optional AMC retainer scoped separately.

---

## 5. Technical Implementation Roadmap (Approved Scope Reference)

### Feature 4 — Automatic Monthly Database Backup (`New Build`)
- **Database (`alembic` `0016_db_backups`):** Add `backup_runs` table (`id`, `trigger_type`, `engine`, `filename`, `file_size_bytes`, `sha256_checksum`, `status`, `email_sent`, `email_recipient`, `error_message`, `created_by_user_id`, `created_at`, `expires_at`) and backup config columns on `store_settings` (`backup_enabled`, `backup_day_of_month`, `backup_recipient_email`, `backup_retention_count`).
- **Backend & Scheduler:**
  - Backup service supporting MySQL/MariaDB (`mysqldump --single-transaction --quick`), PostgreSQL (`pg_dump -Fc`), and SQLite online backup, gzip-compressed into non-public `storage/backups/` (`0600` permissions).
  - Extend `backend/app/core/email.py` to support optional file attachments (`< 18 MB` attached safely below Gmail's 25 MB limit; link-only summary otherwise) and configurable timeout.
  - Schedule monthly runs via OS cron / systemd timer (`deploy/systemd/karnatik-backup.timer`) on a Python-capable VPS/server *(note: serverless Vercel disks are ephemeral)*.
- **API Endpoints (`super_admin` only + `require_csrf` on mutations):**
  - `GET /api/v1/admin/backups`
  - `GET /api/v1/admin/backups/settings` & `PATCH /api/v1/admin/backups/settings`
  - `POST /api/v1/admin/backups/run`
  - `GET /api/v1/admin/backups/{id}/download`
  - `DELETE /api/v1/admin/backups/{id}`
- **Frontend:** **Database Backups** card in `/admin/settings` (`super_admin` only) with monthly toggle, recipient email, "Run Backup Now", history table, checksums, and Download/Delete controls.
- **Security:** `Path.resolve()` traversal guard inside `storage/backups/`, `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `super_admin`-only RBAC (`403` for others), audit log on create/download/delete, and matching `SECRET_KEY` warning for restores.

### Feature 3 — Gmail-Based Password Recovery (`Live Config & QA`)
- Existing `/forgot-password`, `/reset-password`, SHA-512 reset tokens, and `backend/app/core/email.py` STARTTLS SMTP sender.
- Set `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USE_TLS=true`, `SMTP_USER`, `SMTP_PASSWORD` (Google 16-char App Password), and `SMTP_FROM_EMAIL` in server `.env`.

### Features 1, 2, 5, 6 & 7 (`Already Built / Verified`)
- **Theme & Logo (`0011_branding_theme`):** `BrandingThemeCard.tsx`, `/api/v1/admin/settings/branding/{logo,favicon,og-image}`, Pillow MIME/EXIF sanitization + WebP output, `super_admin` lock.
- **Dynamic GST (`0012_gst_billing`):** `GstSettingsCard.tsx`, `gst_service.py`, per-product `gst_percent` + `hsn_code`, CGST/SGST/IGST breakdown, immutable invoice snapshots.
- **Lucky Spin Wheel (`0010_spin_wheel`):** `AdminSpinWheelPage.tsx`, `SpinWheelWidget.tsx`, `spin_wheel.py` (`SystemRandom`, `4–15` slices, spin cap, rate limits).
- **Security & Testing Verification:** `ALLOW_MOCK_PAYMENTS=false` default (blocked in production & `VERCEL=1`), SQLite `NullPool` + 30s catalog cache, Vercel IP rate-limiting, Google Maps + Razorpay CSP parity.

---

## 6. Development & Testing Checklist

### Verified Baseline (`2026-12-28`)
- [x] `npm run build` (`tsc -b && vite build`): Passed (`vite v6.4.6`, `13.96s`).
- [x] `npm test` (`vitest run`): `7/7` files, `35/35` passed (`17.90s`; open cleanup: `act(...)` warnings in `AppPages.test.tsx`).
- [x] `pytest tests/backend -q`: `78 passed`, `11` warnings (`131.79s`).
- [x] Feature 4 (`0016_db_backups`) unit/API tests (`super_admin` RBAC `403`, path traversal, gzip integrity, `<18 MB` attachment vs summary fallback, retention cleanup, monthly deduplication).
- [x] Mock payment gate, `100` & `200` concurrent load test, Vercel IP trust, CSP parity verified.
- [x] Dependency audits run (`pip-audit`: `pillow 13.0.0 CVE-2026-137940` pending upstream release; `npm audit`: `2 high` dev-only in `jsdom`/`parse5`).

### Pending Before Final Live Sign-Off
- [ ] Feature 3 live Gmail App Password delivery & token expiry/reuse test.
- [ ] Staging database backup restore drill using matching `SECRET_KEY`.
- [ ] Production hosting env vars (`APP_ENV=production`, `COOKIE_SECURE=true`, strong `SECRET_KEY`, `DATABASE_URL`, `PUBLIC_BASE_URL`, `CORS_ALLOWED_ORIGINS`, Razorpay/Shiprocket keys, Gmail App Password).
- [ ] Upgrade `pillow` when a release patching `CVE-2026-137940` is published on PyPI.

---

## 7. Client Approval & Signatures

| Field | Client / Business Owner | Developer / Service Provider |
|---|---|---|
| **Legal Name / Entity** | `______________________________` | `______________________________` |
| **Authorized Signatory** | `______________________________` | `______________________________` |
| **Approved Revised Total (`INR ₹`)** | `______________________________` | `______________________________` |
| **Signature & Date** | `______________________________` | `______________________________` |
