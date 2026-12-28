# Technical Requirements Document (TRD) — Karnatik Organics

**Document Version:** 2.0  
**Date:** 2026-12-27  
**Target Environment:** Self-Hosted Physical Server, Docker Compose, or Kubernetes (`k8s/`; Ubuntu Server 24.04 LTS / Debian 12 recommended; Windows local dev + XAMPP MySQL supported)

---

## 1. Technology Stack Selection

| Layer | Technology | Rationale |
|---|---|---|
| **Frontend Framework** | React 18 + TypeScript + Vite | Type-safe multi-page client architecture compiling to static HTML/CSS/JS bundles served directly by Nginx with zero production Node.js process overhead. |
| **Routing & SEO Metadata** | React Router + `react-helmet-async` + FastAPI dynamic SEO endpoints | Multi-page storefront & admin routing, dynamic per-page meta/Open Graph/Twitter/JSON-LD, static social preview tags in `index.html`, plus dynamic FastAPI `/sitemap.xml` (with product images) and `/robots.txt` proxied by Nginx/Vite. |
| **Styling & UI** | Tailwind CSS + CSS Custom Properties (`tokens.css`) | Dark Red (`#9C2220`), Deep Red (`#7E1B19`), Cream (`#F8F5EB`), Ivory (`#FFFDF6`), and Gold (`#C6A65B`) palette with warm dark mode support (`#191111` / `#231717`). |
| **Backend Framework** | Python 3.12+ / 3.13 + FastAPI + Uvicorn (behind Gunicorn/systemd on Linux) | High-performance typed async/sync REST API, automatic OpenAPI schema (disabled in production), strict Pydantic v2 request/response validation. |
| **Database & Migrations** | MySQL 8+ / MariaDB 10.6+ or PostgreSQL 16+ + SQLAlchemy 2.0 + Alembic (SQLite supported for dev/tests) | Dual-engine support (`pymysql` or `psycopg3`; `NullPool` + WAL for file SQLite), ACID transactions, `SELECT ... FOR UPDATE` row locking, Alembic migrations (`0001_initial_schema` through `0016_db_backups`). |
| **Password, Lookup Hash & PII Security** | `argon2-cffi` (Argon2id) + `cryptography` (Fernet) + `pyotp` (TOTP) | `HMAC-SHA512 + Argon2id` password hashing, `SHA-512` session/reset token digests, keyed 128-char `HMAC-SHA512` lookup hashes (`email_hash`, `username_hash`, `mobile_hash`), constant-time HMAC-SHA256 Razorpay & Shiprocket webhook verification, and Fernet (`AES-128-CBC + HMAC-SHA256`) at-rest PII encryption via `ProtectedText`/`ProtectedJSON`. |
| **File & Image Handling** | `Pillow` (PIL) + `python-multipart` | Magic-byte MIME validation, re-encoding/EXIF stripping to eliminate polyglot/XSS payloads, safe UUID filenames stored outside executable paths. |
| **Reporting Export** | Python stdlib `csv` + `openpyxl` | Generates sanitized CSV (with formula-injection neutralization) and formatted `.xlsx` sales reports directly on the backend. |
| **Reverse Proxy & Web Server** | Nginx | Terminates TLS/HTTPS (Certbot / `308`/`301` redirect template), load-balances backend workers via `upstream karnatik_api_pool` (`least_conn` + `keepalive`), sets `Permissions-Policy: geolocation=(self)`, enforces `etag on` / `304` revalidation + upload limits, and serves validated product images with `X-Content-Type-Options: nosniff` |
| **Testing Stack** | `pytest` + FastAPI `TestClient` + `Vitest` + React Testing Library | Automated unit, integration, transaction concurrency, GST, mocked Razorpay/Shiprocket, RBAC, and security verification. |

> **Containerization (Optional):** Multi-stage non-root `Dockerfile`s, `docker-compose.yml`, and Kubernetes manifests (`k8s/`) are provided for portable deployment (see `docs/DOCKER-AND-KUBERNETES.md`). Zero secrets are baked into images.

---

## 2. Project Directory Layout

```text
karnatik-organics/
├── docs/                          # Architecture, PRD, TRD, DB, API, Security, Roadmap, Server, Backup, Onboarding & Agreement docs
│   ├── 01-PRD.md ... 08-IMPLEMENTATION-ROADMAP.md
│   ├── ONBOARDING-CHECKLIST.md
│   ├── SERVER-INSTALLATION.md
│   ├── BACKUP-AND-RECOVERY.md
│   ├── PROJECT-PAYMENT-AGREEMENT.md
│   └── Karnatik-Organics-Valuation-And-Agreement.docx
├── backend/
│   ├── alembic/                   # Alembic migrations (0001..0016_db_backups) & env.py
│   ├── alembic.ini
│   ├── scripts/
│   │   ├── _db_init_common.py
│   │   ├── export_mysql_schema.py # Generates phpMyAdmin-ready deploy/sql/karnatik_organics_mysql.sql
│   │   ├── init_local_mysql.py    # Interactive Windows/XAMPP MySQL initializer
│   │   ├── init_local_postgres.py # Interactive local PostgreSQL initializer
│   │   └── sync_schema_and_seed.py
│   ├── app/
│   │   ├── main.py                # FastAPI entrypoint, CORS, security headers, exception handlers, media/SEO routes
│   │   ├── core/
│   │   │   ├── config.py          # Pydantic BaseSettings loading backend/.env
│   │   │   ├── crypto_types.py    # ProtectedText & ProtectedJSON SQLAlchemy Fernet TypeDecorators
│   │   │   ├── database.py        # SQLAlchemy engine, SessionLocal, Base
│   │   │   ├── security.py        # HMAC-SHA512+Argon2id, HMAC-SHA512 blind indexes, webhook HMAC, Fernet PII, TOTP
│   │   │   ├── rate_limit.py      # Sliding-window limiter + X-Real-IP / rightmost XFF anti-spoofing
│   │   │   ├── storage.py         # Pillow image verification, EXIF strip, WebP conversion, traversal guard
│   │   │   └── email.py           # Optional SMTP mailer (graceful no-op when unconfigured)
│   │   ├── models/                # SQLAlchemy ORM models (user, product, order, operations)
│   │   ├── schemas/               # Pydantic v2 input/output schemas
│   │   ├── api/
│   │   │   ├── deps.py            # DB session, current_customer, current_admin, RBAC, CSRF, audit helper
│   │   │   └── v1/
│   │   │       ├── router.py
│   │   │       ├── auth.py        # Customer register, login, logout, forgot/reset password, change pw
│   │   │       ├── products.py    # Public catalogue, search, category/price/stock filter, reviews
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
