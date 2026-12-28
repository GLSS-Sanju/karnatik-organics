# Technical Requirements Document (TRD) — Karnatik Organics

**Document Version:** 3.0  
**Date:** 2026-12-28  
**Target Environment:** Hosty Care / cPanel Shared Hosting (LiteSpeed + PHP 8.1+ + MySQL / MariaDB, zero Python, zero Node.js, zero Composer on server; Windows/Linux local Vite build supported)

---

## 1. Technology Stack Selection

| Layer | Technology | Rationale |
|---|---|---|
| **Frontend Framework** | React 18 + TypeScript + Vite | Type-safe multi-page client architecture compiling locally to static HTML/CSS/JS bundles (`deploy/hostycare/public_html/`) served directly by LiteSpeed with zero Node.js on the server. |
| **Routing & SEO Metadata** | React Router + `react-helmet-async` + PHP dynamic SEO endpoints | Multi-page storefront & admin routing, dynamic per-page meta/Open Graph/Twitter/JSON-LD, `.htaccess` SPA fallback, plus dynamic PHP `/sitemap.xml` and `/robots.txt`. |
| **Styling & UI** | Tailwind CSS + CSS Custom Properties (`tokens.css`) | Dark Red (`#9C2220`), Deep Red (`#7E1B19`), Cream (`#F8F5EB`), Ivory (`#FFFDF6`), and Gold (`#C6A65B`) palette with warm dark mode support (`#191111` / `#231717`). |
| **Backend Framework** | Pure PHP 8.1+ (PDO MySQL/MariaDB, zero Composer) | Dependency-free front controller (`php_backend/index.php`) supporting `/api/v1/*`, `/media/*`, GST CGST/SGST/IGST math, fail-closed Razorpay (`ALLOW_MOCK_PAYMENTS=false`), Shiprocket, and STARTTLS SMTP mailer. |
| **Database & Schema** | MySQL 8+ / MariaDB 10.6+ (SQLite for local tests) | Full `0001`–`0016_db_backups` phpMyAdmin DDL (`deploy/sql/karnatik_organics_mysql.sql`) + idempotent CLI seeder (`php_backend/seed_once.php`). |
| **Password, Lookup Hash & PII Security** | `PASSWORD_ARGON2ID` + OpenSSL `AES-128-CBC` + `HMAC-SHA256` (Fernet `enc:v1:`) + `HMAC-SHA512` | `HMAC-SHA512 + Argon2id` password hashing, `SHA-512` session/reset token digests, keyed 128-char `HMAC-SHA512` lookup hashes, constant-time HMAC webhook checks, and RFC 6238 TOTP 2FA. |
| **Reporting Export** | Native PHP `fputcsv` | Formula-safe CSV sales/orders export (`ko_csv_safe`) opening directly in Excel / Google Sheets without Composer dependencies. |
| **Reverse Proxy & Web Server** | LiteSpeed / Apache `.htaccess` | Enforces TLS/HTTPS redirect, security headers & CSP (Google Maps + Razorpay), blocks `.env`/`.sql`/`.gz`, routes `/api/*`, `/media/*`, `/sitemap.xml`, `/robots.txt` to PHP, and serves React SPA fallback. |
| **Testing Stack** | Pure PHP CLI (`php -l`, `php_backend/test_smoke.php`) + `Vitest` + React Testing Library | Automated PHP syntax lint, schema/seed/crypto/backup smoke tests, and frontend component/routing/build verification. |

---

## 2. Project Directory Layout

```text
karnatik-organics/
├── docs/                          # Architecture, PRD, TRD, DB, API, Security, Test Cases & Client Confirmation
├── php_backend/                   # Zero-dependency PHP 8.1+ REST API (deploy OUTSIDE public_html)
│   ├── index.php                  # Front controller
│   ├── seed_once.php              # Idempotent CLI seeder
│   ├── backup_cron.php            # Monthly automated DB backup cron runner
│   ├── test_smoke.php             # Pure PHP CLI smoke test
│   ├── core/                      # config.php, db.php, crypto.php, http.php, mail.php, auth.php
│   └── routes/                    # public.php, auth.php, shop.php, shipping_and_orders.php, admin.php, admin_extra.php
├── deploy/
│   ├── hostycare/                 # Ready-to-upload Hosty Care bundle & DEPLOY-HOSTYCARE.md
│   │   ├── .env.hostycare.example
│   │   └── public_html/           # Pre-built React dist + .htaccess + api/index.php bridge
│   └── sql/
│       ├── karnatik_organics_mysql.sql    # phpMyAdmin MySQL/MariaDB schema (0001..0016)
│       └── karnatik_organics_sqlite.sql   # SQLite schema for local testing
└── frontend/                      # Editable React + TypeScript source (build locally into deploy/hostycare/public_html/)
```
│   │   │       ├── cart.py        # Cart CRUD + server-side pricing
│   │   │       ├── orders.py      # Checkout transaction, stock holds, coupons, GPS/PIN verify, 24h cancel lock
│   │   │       ├── account.py     # Profile, addresses, wishlist, payment preferences, notifications, buy-again
│   │   │       ├── public.py      # Safe store info, /public/offers, contact form, newsletter, sitemap, robots
│   │   │       └── admin/
│   │   │           ├── auth.py    # Admin email/username login, TOTP verify, self-service credential change, logout
│   │   │           ├── users.py   # Super-admin account creation & RBAC management
│   │   │           ├── operations_crm.py # Admin notifications, CRM 10-25d follow-ups, coupons
│   │   │           ├── dashboard.py # Analytics, P&L profit/loss metrics, unread alerts count
│   │   │           ├── customers.py
│   │   │           ├── products.py # Products, categories, image upload/reorder, review moderation
│   │   │           ├── inventory.py
│   │   │           ├── orders.py
│   │   │           ├── reports.py # JSON + CSV + XLSX exports (sales, orders, customers)
│   │   │           └── settings.py # Settings, contact messages, audit-logs
│   │   ├── services/              # order_service.py, report_service.py, notification_service.py, coupon_service.py
│   │   └── seed.py                # Idempotent seed (initial 5 soap SKUs + default roles/permissions/store info)
│   └── requirements.txt
├── frontend/
│   ├── public/
│   │   ├── favicon.svg
│   │   └── images/
│   │       ├── brand/             # hero-botanical-backdrop (.jpg/.webp), botanical-craft (.jpg/.webp), quality-badges (.png/.webp), og-preview.jpg
│   │       └── products/          # collection-banner & 5 soap photos (.jpg/.png + .webp)
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx                # Code-split multi-route router separating StorefrontLayout and AdminLayout
│   │   ├── styles/                # tokens.css, global.css, print.css
│   │   ├── api/                   # Typed fetch client with CSRF header injection & error handling
│   │   ├── context/               # AuthContext, AdminAuthContext, CartContext, StoreContext, ThemeContext, ToastContext
│   │   ├── utils/                 # productTheme.ts, secureCache.ts (WebCrypto AES-GCM), httpStatus.ts
│   │   ├── components/            # Navbar/Footer, ProductCard, CookieConsentBanner, QualityBadgesStrip, SEOHead, etc.
│   │   ├── pages/                 # All 19 customer storefront/auth/checkout/legal/refund/404 routes
│   │   ├── admin/                 # Isolated Admin Console (15 admin routes; /admin/login redirects to /login)
│   │   └── __tests__/             # AppPages.test.tsx (Vitest + RTL suite)
│   ├── index.html                 # Static OG/Twitter fallback tags, hero WebP preloads, sitemap link
│   ├── package.json
│   ├── tsconfig.json
│   └── vite.config.ts             # Manual react-vendor chunking, sourcemap:false, API/SEO proxy
├── storage/                       # Local non-executable upload root (gitignored contents except .gitkeep)
│   ├── products/
│   └── backups/                   # Local backup staging dir (gitignored)
├── deploy/
│   ├── nginx/karnatik-organics.conf
│   ├── systemd/karnatik-api.service
│   └── scripts/
│       ├── backup_db_and_media.sh
│       ├── restore_db_and_media.sh
│       ├── backup_mysql_and_media.sh
│       └── restore_mysql_and_media.sh
├── tests/
│   └── backend/                   # Pytest unit, API, concurrency, security & E2E journey tests
├── .gitignore
├── .env.example
├── start_dev.ps1                  # Windows PowerShell launcher starting DB sync, Uvicorn (8000), and Vite (5173)
└── README.md
```

---

## 3. Core Technical Mechanisms

### 3.1 Session-Based Cookie Authentication (Dual Scope)
- **Customer Cookie:** `ko_customer_session` (`HttpOnly`, `SameSite=Lax`, `Secure` when HTTPS is active, `Path=/`) containing an opaque 256-bit cryptographically random session token; only its **SHA-512 hash** is stored in `user_sessions`.
- **Admin Cookie:** `ko_admin_session` (`HttpOnly`, `SameSite=Strict`, `Secure` when HTTPS is active, `Path=/`) completely isolated from customer sessions (`session_scope = 'admin'`).
- **"Remember Me" Behavior:**
  - Standard customer login: 24-hour sliding/idle expiry (or session-duration cookie).
  - Remember Me checked: 14-day max-lifetime persistent cookie (`max_age=1209600`), still tracked in PostgreSQL `user_sessions` and immediately revocable on logout, password change, or admin suspension.
- **CSRF Defense:** Every state-changing request (`POST`, `PUT`, `PATCH`, `DELETE`) requires a matching CSRF token passed via `X-CSRF-Token` header paired with a readable `ko_csrf_token` cookie (double-submit pattern bound to session) plus strict `Origin` / `Referer` verification.

### 3.2 Concurrency-Safe Checkout, 15-Min Stock Holds & Inventory Integrity
- Inventory stock lives in `inventory.available_quantity`, guarded alongside time-limited `inventory_reservations` (`10–15` minute exclusive holds configured via `reservation_hold_minutes`).
- During reservation (`POST /api/v1/checkout/reserve`) & checkout (`POST /api/v1/checkout`):
  1. Start a single database transaction & expire stale holds cleanly.
  2. Sort cart product IDs deterministically (prevents deadlocks across concurrent checkouts).
  3. Lock inventory rows with `SELECT ... FROM inventory WHERE product_id IN (...) FOR UPDATE`.
  4. Verify product `is_active == True` and `(available_quantity - held_by_other_shoppers) >= requested_qty` for every line item (returning `409 Conflict` with countdown retry hint if another shopper currently holds the last unit).
  5. Recompute subtotal (including per-product `discount_percent`), validate single-use/member-limited coupons (`coupon_redemptions`), compute shipping (from `store_settings`), and validate optional GPS coordinates.
  6. Deduct `available_quantity`, convert active holds, insert immutable `inventory_transactions`, create `orders`, `order_items` (snapshotting unit price & unit cost), `payments`, `order_status_history`, `admin_notifications`, `customer_notifications`, and 2-stage `crm_followups` (`10–25` days).
  7. Clear the customer's active cart items.
  8. Commit transaction. Any failure rolls back cleanly without partial stock loss.

### 3.3 Payment Architecture (Zero Forced Cloud Gateway)
- **Cash on Delivery (COD):** Always available (`payment_method = 'cod'`, `payment_status = 'pending_collection'`), transitioning to `paid` when Admin confirms delivery collection.
- **Optional UPI / Payment Gateway:**
  - Mode A (**Manual UPI Self-Hosted — Zero Fees/Third-Party Lock-in**): Admin configures merchant UPI ID/name in Store Settings; checkout displays exact server-computed INR amount + UPI intent link/QR rendered locally; customer submits UTR/transaction ID; order starts as `payment_status = 'verification_pending'` until Admin verifies payment in their bank/UPI app and marks `paid` server-side.
  - Mode B (**Optional Gateway Adapter — Disabled by Default**): Environment-configured interface (`PAYMENT_GATEWAY_ENABLED=false`) requiring HMAC webhook/signature verification server-side if enabled later.
  - Card numbers, CVV, expiry, and banking passwords are **never collected or stored**.

### 3.4 SEO & Crawler Compatibility
- Vite SPA routes render semantic HTML with `react-helmet-async` (`SEOHead`) setting unique `<title>`, `<meta name="description">`, `<meta name="robots">`, `<link rel="canonical">`, Open Graph (`og:image`, `og:image:width`/`height`, `og:locale`, `og:site_name`), Twitter Card (`summary_large_image`), and Schema.org JSON-LD (`Organization`, `WebSite` with `SearchAction`, `FAQPage`, `CollectionPage`, `Product`, `BreadcrumbList`).
- Static fallback Open Graph / Twitter metadata (`og-preview.jpg`, `1200×630`) and `<link rel="sitemap">` live directly in `frontend/index.html` so social link crawlers (`WhatsApp`, `Facebook`, `X`, `LinkedIn`) display rich previews without JS execution.
- FastAPI serves dynamic `/sitemap.xml` (including active categories and product `<image:image>` entries) and `/robots.txt`, proxied cleanly by Vite in development and Nginx in production.

---

## 4. Environment & Configuration Requirements

- Python `>= 3.12` (tested on local `3.13.17`)
- Node.js `>= 20 LTS`
- MySQL `>= 8` / MariaDB `>= 10.6` (local `3306`) or PostgreSQL `>= 15` (target `16+`, local `5432`)
- Nginx `>= 1.24`
- All sensitive values stored exclusively in `backend/.env` (permissions `0600` on Linux, excluded via `.gitignore`):
  - `DATABASE_URL`
  - `SECRET_KEY` (48+ random chars for CSRF, `HMAC-SHA512` lookup hashing & password pre-hashing, Fernet PII encryption, and TOTP secret encryption — do not rotate `SECRET_KEY` without re-encrypting stored PII)
  - `APP_ENV` (`development` | `production`)
  - `CORS_ALLOWED_ORIGINS`
  - `UPLOAD_DIR`
  - `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL` (optional)
  - `COOKIE_SECURE` (`true` under HTTPS, `false` only for local LAN HTTP development)
