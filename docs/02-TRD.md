# Technical Requirements Document (TRD) — Karnatik Organics

**Document Version:** 1.0  
**Date:** 2026-12-10  
**Target Environment:** Self-Hosted Physical Server (Ubuntu Server 24.04 LTS / Debian 12 recommended; Windows local dev supported)

---

## 1. Technology Stack Selection

| Layer | Technology | Rationale |
|---|---|---|
| **Frontend Framework** | React 18 + TypeScript + Vite | Type-safe multi-page client architecture compiling to static HTML/CSS/JS bundles served directly by Nginx with zero production Node.js process overhead. |
| **Routing & SEO Metadata** | React Router v6 + `react-helmet-async` + FastAPI dynamic meta/sitemap endpoints | Supports clean multi-page routes (`/`..`/orders/:orderNumber/track`, `/admin/*`), dynamic per-page titles/descriptions/canonical/JSON-LD, plus server-rendered `sitemap.xml` and `robots.txt` (and optional Nginx crawler/HTML meta pass-through). |
| **Styling & UI** | Tailwind CSS + CSS Custom Properties (`tokens.css`) | Enables consistent organic palette (Cream, Forest Green, Beige, Earth tones), clean dark mode, responsive breakpoints, and zero-bloat CSS purging. |
| **Backend Framework** | Python 3.12+ / 3.13 + FastAPI + Uvicorn (behind Gunicorn/systemd on Linux) | High-performance typed async/sync REST API, automatic OpenAPI schema (disabled in production), strict Pydantic v2 request/response validation. |
| **Database & Migrations** | PostgreSQL 16+ + SQLAlchemy 2.0 + Alembic | ACID transactions, `SELECT ... FOR UPDATE` row locking for stock reservation, strict relational integrity, schema migration versioning. |
| **Password & MFA Security** | `argon2-cffi` (Argon2id) + `pyotp` (TOTP) + `itsdangerous` / `secrets` | Memory-hard Argon2id hashing resistant to GPU brute force; optional RFC 6238 TOTP MFA for Admin accounts. |
| **File & Image Handling** | `Pillow` (PIL) + `python-multipart` | Magic-byte MIME validation, re-encoding/EXIF stripping to eliminate polyglot/XSS payloads, safe UUID filenames stored outside executable paths. |
| **Reporting Export** | Python stdlib `csv` + `openpyxl` | Generates sanitized CSV (with formula-injection neutralization) and formatted `.xlsx` sales reports directly on the backend. |
| **Reverse Proxy & Web Server** | Nginx | Terminates TLS/HTTPS (Let's Encrypt / local CA), serves compiled React static files, serves validated product images with `X-Content-Type-Options: nosniff`, proxies `/api/*` to `127.0.0.1:8000`, enforces upload limits and security headers. |
| **Testing Stack** | `pytest` + `httpx` / FastAPI `TestClient` + `Vitest` + React Testing Library (+ Playwright E2E if Chromium available) | Automated verification of unit, integration, transaction concurrency, security controls, and full customer/admin journeys. |

> **Explicitly Excluded:** Docker, Docker Compose, Kubernetes, AWS/GCP/Azure/Supabase/Vercel/Cloudflare R2 or any paid cloud service.

---

## 2. Project Directory Layout

```text
karnatik-organics/
├── docs/                          # Architecture, PRD, TRD, DB, API, Security, Deployment docs
│   ├── 01-PRD.md ... 08-IMPLEMENTATION-ROADMAP.md
│   ├── SERVER-INSTALLATION.md
│   └── BACKUP-AND-RECOVERY.md
├── backend/
│   ├── alembic/                   # Alembic migrations & env.py
│   ├── alembic.ini
│   ├── app/
│   │   ├── main.py                # FastAPI entrypoint, CORS, security headers, exception handlers
│   │   ├── core/
│   │   │   ├── config.py          # Pydantic BaseSettings loading local .env
│   │   │   ├── database.py        # SQLAlchemy engine, SessionLocal, Base
│   │   │   ├── security.py        # Argon2id hashing, token generation, cookie helpers, CSRF, TOTP
│   │   │   ├── rate_limit.py      # Sliding-window / token-bucket limiter (in-memory + DB/IP-aware)
│   │   │   ├── storage.py         # Safe local file upload validation, EXIF strip, path traversal guard
│   │   │   └── email.py           # Optional SMTP mailer (graceful no-op + status report when unconfigured)
│   │   ├── models/                # SQLAlchemy ORM models (users, products, orders, audit_logs, etc.)
│   │   ├── schemas/               # Pydantic v2 input/output schemas (strict separation of public vs admin)
│   │   ├── api/
│   │   │   ├── deps.py            # DB session, current_customer, current_admin, RBAC permission checker
│   │   │   └── v1/
│   │   │       ├── router.py
│   │   │       ├── auth.py        # Customer register, login, logout, forgot/reset password, change pw
│   │   │       ├── products.py    # Public catalogue, search, filter, product details, reviews
│   │   │       ├── cart.py        # Cart CRUD + server-side pricing
│   │   │       ├── checkout.py    # Transactional order placement + payment verification
│   │   │       ├── orders.py      # Customer order history, tracking, self-cancellation
│   │   │       ├── account.py     # Customer profile & addresses
│   │   │       ├── public.py      # Store settings (public safe fields), contact form, newsletter, SEO
│   │   │       └── admin/
│   │   │           ├── auth.py    # Admin login, TOTP verify, logout, current admin
│   │   │           ├── dashboard.py
│   │   │           ├── customers.py
│   │   │           ├── products.py
│   │   │           ├── inventory.py
│   │   │           ├── orders.py
│   │   │           ├── reports.py # JSON + CSV + XLSX exports
│   │   │           └── settings.py
│   │   ├── services/              # Business logic layer (order service, inventory service, payment service)
│   │   └── seed.py                # Idempotent initial seed (5 sample products + default roles/permissions)
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── public/
│   │   ├── favicon.svg
│   │   ├── robots.txt             # Fallback / dev copy (live served dynamically or via Nginx/API)
│   │   └── placeholders/          # Clearly marked sample soap SVG/placeholder graphics
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx                # Multi-route router separating StorefrontLayout and AdminLayout
│   │   ├── styles/                # tokens.css, global.css, print.css
│   │   ├── api/                   # Typed fetch client with CSRF header injection & error handling
│   │   ├── context/               # AuthContext, AdminAuthContext, CartContext, ThemeContext, ToastContext
│   │   ├── components/            # Navbar, Footer, ProductCard, ImageGallery, Modal, Accordion, Focus/A11y
│   │   ├── pages/                 # All 14 customer pages + 404 + legal pages
│   │   └── admin/                 # Separate Admin Console pages (8 routes) & components
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json
│   └── vite.config.ts
├── storage/                       # Local non-executable upload root (gitignored contents except .gitkeep)
│   ├── products/
│   └── backups/                   # Local backup staging dir (gitignored)
├── deploy/
│   ├── nginx/karnatik-organics.conf
│   ├── systemd/karnatik-api.service
│   └── scripts/
│       ├── backup_db_and_media.sh
│       ├── restore_db_and_media.sh
│       └── setup_ubuntu.sh        # Reference setup script (never executed automatically)
├── tests/
│   ├── backend/                   # Pytest unit, API, concurrency, security & E2E journey tests
│   └── frontend/                  # Vitest + RTL UI component & route tests
├── .gitignore
├── .env.example
└── README.md
```

---

## 3. Core Technical Mechanisms

### 3.1 Session-Based Cookie Authentication (Dual Scope)
- **Customer Cookie:** `ko_customer_session` (`HttpOnly`, `SameSite=Lax`, `Secure` when HTTPS is active, `Path=/`) containing an opaque 256-bit cryptographically random session token; only its **SHA-256 hash** is stored in `user_sessions`.
- **Admin Cookie:** `ko_admin_session` (`HttpOnly`, `SameSite=Strict`, `Secure` when HTTPS is active, `Path=/`) completely isolated from customer sessions (`session_scope = 'admin'`).
- **"Remember Me" Behavior:**
  - Standard customer login: 24-hour sliding/idle expiry (or session-duration cookie).
  - Remember Me checked: 14-day max-lifetime persistent cookie (`max_age=1209600`), still tracked in PostgreSQL `user_sessions` and immediately revocable on logout, password change, or admin suspension.
- **CSRF Defense:** Every state-changing request (`POST`, `PUT`, `PATCH`, `DELETE`) requires a matching CSRF token passed via `X-CSRF-Token` header paired with a readable `ko_csrf_token` cookie (double-submit pattern bound to session) plus strict `Origin` / `Referer` verification.

### 3.2 Concurrency-Safe Checkout & Inventory Integrity
- Inventory stock lives in `inventory.available_quantity` (with `reserved_quantity` or direct atomic decrement).
- During checkout (`POST /api/v1/checkout`):
  1. Start a single PostgreSQL transaction.
  2. Sort cart product IDs deterministically (prevents deadlocks across concurrent checkouts).
  3. Lock inventory rows with `SELECT ... FROM inventory WHERE product_id IN (...) FOR UPDATE`.
  4. Verify product `is_active == True` and `available_quantity >= requested_qty` for every line item.
  5. Recompute subtotal, shipping cost (from `store_settings`), and grand total strictly on the backend from DB `products.price_inr`.
  6. Deduct `available_quantity`, insert immutable `inventory_transactions` (`reason='order_placed'`), create `orders`, `order_items` (snapshotting unit price & product name/weight), `payments`, and `order_status_history`.
  7. Clear the customer's active cart items.
  8. Commit transaction. Any failure rolls back cleanly without partial stock loss.

### 3.3 Payment Architecture (Zero Forced Cloud Gateway)
- **Cash on Delivery (COD):** Always available (`payment_method = 'cod'`, `payment_status = 'pending_collection'`), transitioning to `paid` when Admin confirms delivery collection.
- **Optional UPI / Payment Gateway:**
  - Mode A (**Manual UPI Self-Hosted — Zero Fees/Third-Party Lock-in**): Admin configures merchant UPI ID/name in Store Settings; checkout displays exact server-computed INR amount + UPI intent link/QR rendered locally; customer submits UTR/transaction ID; order starts as `payment_status = 'verification_pending'` until Admin verifies payment in their bank/UPI app and marks `paid` server-side.
  - Mode B (**Optional Gateway Adapter — Disabled by Default**): Environment-configured interface (`PAYMENT_GATEWAY_ENABLED=false`) requiring HMAC webhook/signature verification server-side if enabled later.
  - Card numbers, CVV, expiry, and banking passwords are **never collected or stored**.

### 3.4 SEO & Crawler Compatibility
- Vite SPA routes render semantic HTML with `react-helmet-async` setting unique `<title>`, `<meta name="description">`, `<link rel="canonical">`, and Open Graph tags.
- To ensure search crawlers and social link previews (`WhatsApp`, `Googlebot`) see product metadata without requiring paid SSR hosting:
  - FastAPI exposes `/api/v1/seo/sitemap.xml` and `/api/v1/seo/robots.txt` (proxied by Nginx at `/sitemap.xml` and `/robots.txt`).
  - Nginx can optionally serve static `index.html` for standard users OR pass `/products/:slug` HTML document requests through a lightweight FastAPI meta-injector endpoint that injects exact DB-backed `<title>`, `<meta>`, Open Graph, and JSON-LD `Product` schema into the built `index.html` template.

---

## 4. Environment & Configuration Requirements

- Python `>= 3.12` (tested on local `3.13.17`)
- Node.js `>= 20 LTS` (tested on local `24.19.0`)
- PostgreSQL `>= 15` (target `16+`)
- Nginx `>= 1.24`
- All sensitive values stored exclusively in `.env` (permissions `0600` on Linux, excluded via `.gitignore`):
  - `DATABASE_URL`
  - `SECRET_KEY` (64+ hex chars for CSRF/HMAC signing)
  - `APP_ENV` (`development` | `production`)
  - `CORS_ALLOWED_ORIGINS`
  - `UPLOAD_DIR`
  - `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL` (optional)
  - `COOKIE_SECURE` (`true` under HTTPS, `false` only for local LAN HTTP development)
