# Karnatik Organics — Handmade Soap & Skincare E-Commerce Platform

> **Feel the real. Be the real.**  
> A self-hosted, multi-page e-commerce storefront and isolated administrator console crafted for **Karnatik Organics** (Shivamogga, Karnataka, India). Built to run on a business-owned physical server using **MySQL / MariaDB or PostgreSQL**, **FastAPI**, **React + TypeScript**, **Nginx**, and **local filesystem storage** — with zero paid cloud services, Docker, or Kubernetes.

---

## Technology Stack

| Layer | Technology | Details |
|---|---|---|
| **Storefront & Admin UI** | React 18, TypeScript, Vite, Tailwind CSS, React Router, `react-helmet-async` | Route-split SPA (`React.lazy` + `react-vendor` chunking), WebP `<picture>` imagery, dark/light themes, WCAG AA semantics |
| **Backend REST API** | Python 3.12+ / 3.13, FastAPI, Pydantic v2, Uvicorn / Gunicorn | Typed endpoints under `/api/v1`, global sanitized error envelopes, OpenAPI docs at `/api/docs` (dev only) |
| **Database & Migrations** | MySQL 8+ / MariaDB 10.6+ or PostgreSQL 16+, SQLAlchemy 2.0, Alembic | ACID transactions (`SELECT ... FOR UPDATE`), schema migrations `0001_initial_schema` & `0002_crypto_credentials_pii` |
| **Security & Crypto** | `argon2-cffi` (Argon2id), `cryptography` (Fernet), `pyotp`, `Pillow` | Argon2id passwords, `HMAC-SHA256` credential/mobile hashes, Fernet (`AES-128-CBC + HMAC-SHA256`) at-rest PII encryption, CSRF + Origin checks |
| **Infrastructure** | Nginx, systemd, local disk (`storage/`), shell cron scripts | Reverse proxy, gzip + static/WebP caching, Certbot TLS HTTPS, local DB & media backups |

---

## Key Features

### Customer Storefront (18 Routes)
- **Botanical Storefront Experience:** Sticky navigation, announcement strip with one-tap `Call Us` actions (`tel:` gated on verified store settings), dark mode toggle, search bar, and floating quick-call & back-to-top buttons.
- **Home Page (`/`):** Hero collection banner (`Give Your Skin The Real Soap.`), featured 5-soap collection cards on individual pastel stages, *Why Choose Karnatik Organics?* 5-pillar strip, *Pure Care, Naturally* craft story, verified *Customer Voices*, interactive FAQ accordion, and Trust & Quality badges.
- **Shop (`/shop`) & Product Details (`/products/:slug`):** Search, category filtering, min/max INR price filtering, in-stock filter, sorting, pagination (`X-Total-Count` / `X-Total-Pages`), multi-image gallery, verified ingredients/usage/storage, stock indicator, and verified reviews.
- **Editorial & Support Pages:** *About Us* (`/about`), *Ingredients & Benefits* (`/ingredients`), *Contact Us* (`/contact` backed by DB persistence + optional SMTP forwarding + optional Google Maps embed), *Terms* (`/terms`), *Privacy* (`/privacy`), and custom 404.
- **Cart, Checkout & Account (`/cart`, `/checkout`, `/account`, `/orders/:orderNumber/track`):** Persistent DB cart + guest-cart login merge, server-computed totals/shipping, Cash on Delivery (COD) + optional Manual UPI (with UTR reference & server-side admin verification), print-ready order receipts (`/order-confirmation/:orderNumber`), 6-step order tracking, and eligible customer self-cancellation restoring stock atomically.

### Isolated Administrator Console (`/admin/*`)
- **Strict Isolation & RBAC:** Separate `/admin/login` flow, distinct `ko_admin_session` cookie (`SameSite=Strict`, `session_scope='admin'`), optional RFC 6238 TOTP 2FA, and backend permission enforcement across `super_admin`, `store_manager`, and `order_staff`.
- **Dashboard (`/admin/dashboard`):** Live revenue/orders/customers/products KPIs, 14-day revenue chart, low-stock alerts, recent orders, and an interactive **Store Onboarding & Launch Checklist** driven by real DB state.
- **Operations & Reporting:** Customer management & order history (`/admin/customers`), product/category/review moderation & Pillow-sanitized WebP uploads (`/admin/products`), inventory adjustments & ledger (`/admin/inventory`), order fulfillment & UPI verification (`/admin/orders`), Daily/Weekly/Monthly reports with CSV & Excel (`.xlsx`) formula-safe exports (`/admin/reports`), Settings & Contact Inbox (`/admin/settings`), and Security Audit Logs (`/admin/audit-logs`).

### Cryptographic Credential & PII Storage
- **Passwords (`users.password_hash`):** Irreversible salted **Argon2id** hashes for both customer and administrator logins.
- **Login & Lookup Hashes (`users.email_hash`, `customer_profiles.mobile_hash`, `newsletter_subscribers.email_hash`):** Keyed 64-character **HMAC-SHA256** blind-index digests derived using `SECRET_KEY`. Both Customer Login and Admin Login authenticate via `email_hash` + `Argon2id`.
- **At-Rest PII Protection (`ProtectedText` & `ProtectedJSON`):** Stored emails, names, mobile numbers, street addresses, contact messages, and order contact/address snapshots are encrypted transparently via **Fernet (`AES-128-CBC + HMAC-SHA256`)** while keeping courier shipping labels, receipts, and admin search operational.
- **Session & Reset Tokens:** Stored strictly as **SHA-256** digests in `user_sessions` and `password_reset_tokens`.

### SEO, Open Graph Previews & `sitemap.xml`
- **Social Link Previews (`og:image`):** `1200×630` Open Graph card ([og-preview.jpg](frontend/public/images/brand/og-preview.jpg)) with static fallback Open Graph + Twitter Card metadata in [index.html](frontend/index.html) and per-route updates in [SEOHead.tsx](frontend/src/components/SEOHead.tsx).
- **Dynamic Sitemap & Structured Data:** FastAPI dynamically serves `/sitemap.xml` (including static pages, active category URLs, active product pages, priorities, and `<image:image>` entries) and `/robots.txt`, alongside JSON-LD (`Organization`, `WebSite` `SearchAction`, `FAQPage`, `CollectionPage`, `Product`, `BreadcrumbList`).

---

## Initial Soap Collection

| Product | Slug | Category | Packaging Visual |
|---|---|---|---|
| **Coconut Radiance** | `coconut-radiance` | Handmade Soaps | `coconut-radiance.jpg` / `.webp` |
| **Lavender Meadow** | `lavender-meadow` | Handmade Soaps | `lavender-meadow.jpg` / `.webp` |
| **Marine Green** | `marine-green` | Handmade Soaps | `marine-green.jpg` / `.webp` |
| **French Rose** | `french-rose` | Handmade Soaps | `french-rose.jpg` / `.webp` |
| **Lemon Fresh** | `lemon-fresh` | Handmade Soaps | `lemon-fresh.jpg` / `.webp` |

*(Items carry `is_placeholder_data = true` until verified pricing, weights, formulations, and final photography are confirmed by the owner via `/admin/products`.)*

---

## Project Documentation

- [Product Requirements Document (PRD)](docs/01-PRD.md)
- [Technical Requirements Document (TRD)](docs/02-TRD.md)
- [System Architecture & Mermaid Diagrams](docs/03-SYSTEM-ARCHITECTURE.md)
- [UI/UX Design Specification](docs/04-UI-UX-SPECIFICATION.md)
- [Database Schema Specification](docs/05-DATABASE-SCHEMA.md)
- [REST API Specification](docs/06-API-SPECIFICATION.md)
- [Security Architecture](docs/07-SECURITY-ARCHITECTURE.md)
- [Implementation Roadmap (Milestones 1–15)](docs/08-IMPLEMENTATION-ROADMAP.md)
- [Physical Server Installation & Public Access Guide](docs/SERVER-INSTALLATION.md)
- [Automated Backup & Recovery Guide](docs/BACKUP-AND-RECOVERY.md)
- [Owner Onboarding & Launch Checklist](docs/ONBOARDING-CHECKLIST.md)

---

## Local Development Setup (Windows PowerShell / Linux)

### 1. Configure Environment
Copy [.env.example](.env.example) to `backend/.env`:
```powershell
Copy-Item .env.example backend/.env
```
Edit `backend/.env` with:
- Your local `DATABASE_URL` (MySQL/MariaDB port `3306` or PostgreSQL port `5432`)
- A strong unique `SECRET_KEY` (`python -c "import secrets; print(secrets.token_urlsafe(48))"`)
- Your `BOOTSTRAP_ADMIN_EMAIL` and `BOOTSTRAP_ADMIN_PASSWORD`

> **Important `SECRET_KEY` Warning:** Do not rotate or discard `SECRET_KEY` on an initialized database without re-encrypting stored records — `HMAC-SHA256` login/mobile lookup hashes, Fernet PII encryption, and admin TOTP secrets depend on `SECRET_KEY`.

### 2. Backend Setup (FastAPI + MySQL / PostgreSQL + Alembic)
On **Windows PowerShell**, you can start **both** FastAPI (`127.0.0.1:8000`) and Vite (`localhost:5173`) together after configuring `backend/.env` and starting MySQL/PostgreSQL by running:
```powershell
cd "c:\Users\Sanjay G L\Desktop\new page karnatik"
.\start_dev.ps1
```
Or run them manually in two terminals — invoke `.\.venv\Scripts\python.exe` inside `backend\` directly:
```powershell
cd "c:\Users\Sanjay G L\Desktop\new page karnatik\backend"
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Option A (XAMPP MySQL / MariaDB on port 3306 — start MySQL in XAMPP Control Panel first):
.\.venv\Scripts\python.exe scripts\init_local_mysql.py

# Option B (PostgreSQL on port 5432):
# .\.venv\Scripts\python.exe scripts\init_local_postgres.py

# On an existing database after pulling updates (applies Alembic migrations including 0002 & seeds safely):
.\.venv\Scripts\python.exe scripts\sync_schema_and_seed.py

# Start backend API server:
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 3. Frontend Setup (React + TypeScript + Vite)
Note for **Windows PowerShell 5.1**: use `;` or separate statements instead of `&&`:
```powershell
cd "c:\Users\Sanjay G L\Desktop\new page karnatik\frontend"
npm install
npm run dev

# Production build:
npx tsc -b
if ($LASTEXITCODE -eq 0) { npx vite build }
```

### Local Development URLs
- **Storefront:** `http://localhost:5173`
- **Admin Console:** `http://localhost:5173/admin/login`
- **Backend Health:** `http://127.0.0.1:8000/api/v1/health`
- **OpenAPI Docs (dev only):** `http://127.0.0.1:8000/api/docs`
- **Dynamic Sitemap:** `http://localhost:5173/sitemap.xml` (proxied to FastAPI)

---

## Running Automated Tests

```powershell
# Backend tests (auth, RBAC, IDOR, CSRF, uploads, rate limits, raw-DB crypto assertions, E2E checkout — 18 tests)
cd "c:\Users\Sanjay G L\Desktop\new page karnatik"
.\backend\.venv\Scripts\python.exe -m pytest tests/backend -v

# Frontend component, routing, SEO/OG, and Admin checklist tests (17 tests)
cd "c:\Users\Sanjay G L\Desktop\new page karnatik\frontend"
npm test
```

*(Backend tests use isolated temporary SQLite databases and test-only fixtures inside `tests/backend/conftest.py` so local development data is untouched.)*

---

## Physical Server Deployment & Backups

All deployment assets live in `deploy/` and are designed for a self-hosted Linux server (no Docker/Kubernetes or paid cloud hosting required):
- **Nginx Configuration:** [deploy/nginx/karnatik-organics.conf](deploy/nginx/karnatik-organics.conf) (gzip, static & WebP caching, non-executable `/media/products/`, `/sitemap.xml` & `/robots.txt` proxying, strict rate limiting & security headers)
- **Systemd Service:** [deploy/systemd/karnatik-api.service](deploy/systemd/karnatik-api.service) (compatible with PostgreSQL or MySQL/MariaDB)
- **Backup & Restore Scripts:** `deploy/scripts/backup_db_and_media.sh`, `restore_db_and_media.sh` (PostgreSQL) and `backup_mysql_and_media.sh`, `restore_mysql_and_media.sh` (MySQL/MariaDB)

Follow [docs/SERVER-INSTALLATION.md](docs/SERVER-INSTALLATION.md), [docs/BACKUP-AND-RECOVERY.md](docs/BACKUP-AND-RECOVERY.md), and [docs/ONBOARDING-CHECKLIST.md](docs/ONBOARDING-CHECKLIST.md) before exposing the application to public traffic.
