# Karnatik Organics — Handmade Soap & Skincare E-Commerce Platform

> **Feel the real. Be the real.**  
> A self-hosted, multi-page e-commerce storefront and isolated administrator console crafted for **Karnatik Organics** (Shivamogga, Karnataka, India). Built to run on a business-owned physical server using **MySQL / MariaDB or PostgreSQL**, **FastAPI**, **React + TypeScript**, **Nginx**, and **local filesystem storage** — with optional Docker Compose and Kubernetes (`k8s/`) deployment manifests ready when needed.
 
## Technology Stack

| Layer | Technology | Details |
|---|---|---|
| **Storefront & Admin UI** | React 18, TypeScript, Vite, Tailwind CSS, React Router, `react-helmet-async` | Route-split SPA (`React.lazy` + `react-vendor` chunking), dark red `#9C2220` theme (Light & Dark modes), mobile-first (`16px` inputs, `dvh` modals, `viewport-fit=cover`), WebP `<picture>` imagery, WCAG AA semantics |
| **Backend REST API** | Python 3.12+ / 3.13, FastAPI, Pydantic v2, Uvicorn / Gunicorn | Typed endpoints under `/api/v1`, Razorpay & Shiprocket integrations (mock mode strictly gated behind `ALLOW_MOCK_PAYMENTS=true` in local dev only; disabled in production & on Vercel), GST tax engine, 30s public product cache, global sanitized error envelopes, OpenAPI docs at `/api/docs` (dev only) |
| **Database & Migrations** | MySQL 8+ / MariaDB 10.6+, SQLite 3 (`NullPool` file pool), or PostgreSQL 16+, SQLAlchemy 2.0, Alembic | ACID transactions (`SELECT ... FOR UPDATE`), schema migrations `0001`–`0016_db_backups` (branding, GST, customer username, custom per-admin permissions, Ingredients & Our Story CRUD, Razorpay/Shiprocket columns, automated monthly DB backups) |
| **Security & Crypto** | `argon2-cffi` (Argon2id), `cryptography` (Fernet), `pyotp`, `Pillow` | HMAC-SHA512 + Argon2id passwords, `HMAC-SHA512` credential/username/mobile blind indexes, Fernet (`AES-128-CBC + HMAC-SHA256`) at-rest PII encryption, CSRF + Origin checks, constant-time HMAC-SHA256 Razorpay & Shiprocket webhook verification |
| **Infrastructure** | Nginx, systemd, Docker / Docker Compose, Kubernetes (`k8s/`), local disk (`storage/`) | Multi-stage non-root Dockerfiles, Compose one-command stack, K8s manifests with PVCs/TLS Ingress/HPA, Certbot TLS HTTPS, local DB & media backups |

---

## Key Features

### Customer Storefront (19 Routes)
- **Botanical Storefront Experience:** Sticky navigation, timed **Top Offer Announcement Strip** (live `% OFF`, copyable promo code, countdown timer, and verified `Call Us` `tel:` trigger), Light & Dark mode toggle (with visible moody botanical hero backdrop contrast in Dark Mode), search bar, encrypted client UI cache (`secureCache.ts`), **Welcome Onboarding** bar, and Cookie/Privacy consent banner gating third-party embeds.
- **Home Page (`/`):** Hero collection banner (`Give Your Skin The Real Soap.`), featured 5-soap collection cards on pastel stages (showing discount badges & wishlist toggle), **Deals & Festival Offers** banner, **Buy Again** shelf for repeat customers, *Why Choose Karnatik Organics?* 5-pillar strip, *Pure Care, Naturally* story, *Customer Voices*, FAQ accordion, and Trust badges.
- **Shop (`/shop`) & Product Details (`/products/:slug`):** Search, category & INR price range filters, in-stock filter, sorting, pagination (`X-Total-Count` / `X-Total-Pages`), multi-image gallery, low-stock urgency cues, verified ingredients/usage/storage, stock indicator, and **`Verified Purchase`** badged reviews.
- **Editorial & Support Pages:** *About Us* (`/about`), *Ingredients & Benefits* (`/ingredients`), *Contact Us* (`/contact` backed by DB persistence + optional SMTP forwarding + consent-gated Google Maps embed), *Terms* (`/terms`), *Privacy* (`/privacy`), *Refund & Cancellation Policy* (`/refund-policy`), and custom 404.
- **Cart, Checkout & Account (`/cart`, `/checkout`, `/account`, `/orders/:orderNumber/track`):** Persistent DB cart + AES-GCM encrypted guest-cart merge, **10–15 min exclusive low-stock reservation lock** (`POST /checkout/reserve`), **GPS + PIN serviceability verification** (`POST /checkout/verify-location`), **Single-use / member-limited festival & lucky 10%–15% coupons**, saved payment preferences (COD / Manual UPI VPA only), **Account Tabs** (Orders with active **6-Digit Doorstep Delivery OTP**, Notifications, Wishlist, Profile, Addresses, Payment Preferences, Change Password), printable tracking summary, granular tracking stages + delivery date, and a visible **24-hour cancel lock** (`Cancel Locked`).

### Isolated Administrator Console (`/admin/*`)
- **Strict 3-Tier RBAC & Unified Login:** Single storefront `/login` page (email **or** username) serves both customers and administrators (including newly created admins) with zero visible admin login link/tab; routes admins to `/admin/dashboard` with distinct `ko_admin_session` cookie (`SameSite=Strict`, `session_scope='admin'`), self-service admin username/password rotation (`PATCH /admin/auth/credentials`), multi-admin account management (`super_admin`), optional RFC 6238 TOTP 2FA, and backend permission enforcement separating **Super Admin** (`super_admin`), **Admin Manager** (`store_manager`), and **Delivery Person / Order Staff** (`order_staff`). Legacy `/admin/login` redirects to `/login`.
- **Dashboard (`/admin/dashboard`):** Live header **Notification Bell** + browser desktop alerts + optional `ntfy` mobile push, **Timed Top Storefront Offer Bar & Timer** editor (`coupons.manage`), **Super-Admin Investment vs Sales Ledger** (`investments.manage`) + **Profit & Loss P&L** summary (`reports.read`), **Super-Admin Data Reset & Factory Wipe** panel (`data.reset`), **10–25 Day CRM Follow-Up Queue**, **Change My Admin Username & Password** + **`5–6+` Admin Team Management**, 14-day revenue chart, low-stock alerts, recent orders, and interactive **Store Onboarding & Launch Checklist**.
- **Operations & Reporting:** Customer management & order history (`/admin/customers`), product/category/review moderation with Super-Admin-restricted `cost_price_inr` (`/admin/products`), coupon & lucky-range (`10%–15%`) promo manager (`/admin/coupons`), inventory ledger (`/admin/inventory`), **Order Confirmation with expected delivery date, tracking stage updates, Razorpay refunds & Shiprocket controls** (`/admin/orders`; *Doorstep Delivery Assignment & Auto OTP panel removed*), Daily/Weekly/Monthly reports with formula-safe CSV/Excel exports (`/admin/reports`), Settings & Contact Inbox (`/admin/settings`), and Security Audit Logs (`/admin/audit-logs`).

### Cryptographic Credential & PII Storage & End-to-End Platform Engine
- **Passwords (`users.password_hash`):** Keyed **HMAC-SHA512** pre-hash combined with memory-hard **Argon2id** (`argon2-cffi`) for both customer and administrator logins (with transparent verification compatibility for existing Argon2id hashes).
- **Login & Lookup Hashes (`users.email_hash`, `admin_users.username_hash`, `customer_profiles.mobile_hash`, `newsletter_subscribers.email_hash`):** Keyed 128-character **HMAC-SHA512** blind-index digests derived using `SECRET_KEY`. Customer login uses `email_hash`; Admin login supports both `email_hash` and `username_hash`.
- **At-Rest PII Protection (`ProtectedText` & `ProtectedJSON`):** Stored emails, admin usernames, names, mobile numbers, street addresses, contact messages, saved payment preferences (non-sensitive UPI VPA only), CRM follow-ups, notifications, and order contact/address snapshots are encrypted transparently via **Fernet (`AES-128-CBC + HMAC-SHA256`)** while keeping courier shipping labels, receipts, and admin search operational.
- **Session, Reset Tokens & Webhooks:** Stored strictly as 128-character **SHA-512** digests in `user_sessions` and `password_reset_tokens`; webhook payloads verify constant-time `HMAC-SHA512` / `HMAC-SHA256` signatures via `verify_webhook_signature`.
- **Transactional Stock, CRM, Tracking & Coupon Integrity:** Exclusive 10–15 minute low-stock holds (`inventory_reservations`), `SELECT ... FOR UPDATE` row locks for checkout and coupon slots, 24-hour customer cancellation cutoff (`can_cancel` / `cancel_locked_reason`), 10–25 day CRM reorder reminders (`admin_notifications`, `crm_followups`), friendly HTTP status guidance (`301`/`304`/`308`/`400`/`401`/`403`/`409`/`429`/`500`/`503`), and zero raw card/CVV/bank password storage.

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
- [Implementation Roadmap (Milestones 1–16)](docs/08-IMPLEMENTATION-ROADMAP.md)
- [Physical Server Installation & Public Access Guide](docs/SERVER-INSTALLATION.md)
- [Automated Backup & Recovery Guide](docs/BACKUP-AND-RECOVERY.md)
- [Docker & Kubernetes Deployment Guide](docs/DOCKER-AND-KUBERNETES.md)
- [Owner Onboarding & Launch Checklist](docs/ONBOARDING-CHECKLIST.md)
- [Client–Developer Payment & Handover Agreement (Markdown Draft)](docs/PROJECT-PAYMENT-AGREEMENT.md)
- [Project Valuation & INR Handover Agreement (Word .docx)](docs/Karnatik-Organics-Valuation-And-Agreement.docx)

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

> **Important `SECRET_KEY` Warning:** Do not rotate or discard `SECRET_KEY` on an initialized database without re-encrypting stored records — `HMAC-SHA512` login/username/mobile lookup hashes, `HMAC-SHA512 + Argon2id` password verification, Fernet PII encryption, and admin TOTP secrets depend on `SECRET_KEY`.

### 2. Backend Setup (FastAPI + MySQL / PostgreSQL + Alembic)
On **Windows PowerShell**, you can start **both** FastAPI (`127.0.0.1:8000`) and Vite (`localhost:5173`) together after configuring `backend/.env` and starting MySQL/PostgreSQL by running [start_dev.ps1](start_dev.ps1) (runs `scripts/sync_schema_and_seed.py`, boots Uvicorn on port `8000`, starts Vite on port `5173`, and stops the backend cleanly on Ctrl+C):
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

# Option B (Lightweight single-file SQLite / "LiteSQL" database):
# .\.venv\Scripts\python.exe scripts\init_local_sqlite.py

# Option C (PostgreSQL on port 5432):
# .\.venv\Scripts\python.exe scripts\init_local_postgres.py

# Option D (Export standalone phpMyAdmin MySQL & SQLite .sql files to deploy/sql/):
# .\.venv\Scripts\python.exe scripts\export_mysql_schema.py

# On an existing database after pulling updates (applies Alembic migrations through 0016_db_backups & seeds safely):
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

# Production build (TypeScript check + Vite bundle with sourcemap: false):
npm run build
```

### Local Development URLs
- **Storefront:** `http://localhost:5173`
- **Login (Customers & Admins):** `http://localhost:5173/login` (`/admin/login` redirects here)
- **Backend Health:** `http://127.0.0.1:8000/api/v1/health`
- **OpenAPI Docs (dev only):** `http://127.0.0.1:8000/api/docs`
- **Dynamic Sitemap:** `http://localhost:5173/sitemap.xml` (proxied to FastAPI)

---

## Running Automated Tests

```powershell
# Backend tests (78 passed — auth, unified login, dynamic per-admin RBAC, super-admin-only theme colours & DB backups, Ingredients & Our Story CRUD, IDOR, CSRF, uploads, rate limits, concurrency pool/cache, SHA-512 crypto, CRM, stock holds, coupons, GST, username, mocked Razorpay gating & Shiprocket, Delivery OTP, data reset)
cd "c:\Users\Sanjay G L\Desktop\new page karnatik"
.\backend\.venv\Scripts\python.exe -m pytest tests/backend -v

# Frontend component, routing, SEO/OG, cookie consent, spin wheel, festival themes, gallery & build checks (35 passed)
cd "c:\Users\Sanjay G L\Desktop\new page karnatik\frontend"
npm test
npm run build
```

*(Backend tests use isolated temporary SQLite databases and test-only fixtures inside `tests/backend/conftest.py` so local development data is untouched. When `RAZORPAY_*`, `SHIPROCKET_*`, and `SMTP_*` keys in `backend/.env` are blank, integrations safely run in mock mode.)*

---

## Homepage Banner Slider, Scrolling Ticker & Video Row

Managed entirely from the Admin Console (`homepage.manage` permission for `super_admin` and `store_manager`):
- **`/admin/banners`** — Scheduled hero banner slider (1–10 slides, desktop + optional mobile image, auto-converted to WebP, live preview, arrows/dots/autoplay settings).
- **`/admin/ticker`** — Seamless pure-CSS scrolling strip (`text`, live `product`, `offer`, click-to-copy `coupon` with automatic hiding when expired/inactive/exhausted).
- **`/admin/videos`** — Auto-playing muted video row (uploads up to 200 MB in MP4/MOV/AVI/MKV/WebM/3GP, queued sequentially for FFmpeg conversion to VP9 WebM + H.264 MP4 ≤720p + WebP poster, retry button on failure).
- **`/admin/festivals`** — Scheduled Festival Themes (24 built-in Indian/seasonal presets including Sankranti, Pongal, Holi, Yugadi, Ram Navami, Akshaya Tritiya, Buddha Purnima, Krishna Janmashtami, Raksha Bandhan, Ganesh Chaturthi, Gowri Ganesha, Dasara, Sharada Puja, Gandhi Jayanti, Guru Nanak Jayanti, Deepavali, Karthika Deepa, Christmas, Independence Day, Republic Day, Eid Milad, Ramzan, Ambedkar Jayanti, and Shivaratri, plus custom festivals). Includes theme colours, WebP banner backdrop, original inline SVG corner art, lightweight non-blocking `<canvas>` effects with cursor swirl (including tricolor flag walls and 3-jet flypasts on Independence Day & Republic Day), Christmas snow-pile CSS ledges, low-power phone throttling, `prefers-reduced-motion` respect, tab-hidden pause, and an admin-only on/off switch.
- **`/admin/pages`** — Elementor-style Page Builder for custom landing pages served at `/p/<slug>`. Build pages from 9 structured JSON section blocks (banner slider, heading & text, image, video, product grid, offer strip, scrolling strip, FAQ, contact form) with draft/preview/publish, duplicate, reorder, optional navigation menu visibility, SEO title/description, sitemap inclusion, strict sanitization, and zero raw scripts.
- **`/admin/settings` → Homepage Sections** — On/off switches for each section (hides publicly without deleting data).

### Optional Server Media Tools (FFmpeg & HEIC)
- **Ubuntu Server:** `sudo apt install -y ffmpeg` (and optionally `pip install pillow-heif` for HEIC banner conversion)
- **Windows Local Dev:** Install FFmpeg via `winget install Gyan.FFmpeg` (or Chocolatey `choco install ffmpeg`) and restart your terminal so `ffmpeg` and `ffprobe` are on `PATH` (or set `FFMPEG_PATH` / `FFPROBE_PATH` in `backend/.env`).

---

## Physical Server Deployment & Backups

All deployment assets live in `deploy/` and are designed for a self-hosted Linux server (no Docker/Kubernetes or paid cloud hosting required):
- **Nginx Configuration:** [deploy/nginx/karnatik-organics.conf](deploy/nginx/karnatik-organics.conf) (API gateway upstream load balancer `karnatik_api_pool`, `Permissions-Policy: geolocation=(self)`, gzip + ETag/`304` caching, non-executable `/media/products/`, HTTPS `301`/`308` redirect template, `/sitemap.xml` & `/robots.txt` proxying, strict rate limiting & security headers)
- **Systemd Service:** [deploy/systemd/karnatik-api.service](deploy/systemd/karnatik-api.service) (compatible with PostgreSQL or MySQL/MariaDB)
- **Backup & Restore Scripts:** `deploy/scripts/backup_db_and_media.sh`, `restore_db_and_media.sh` (PostgreSQL) and `backup_mysql_and_media.sh`, `restore_mysql_and_media.sh` (MySQL/MariaDB)

Follow [docs/SERVER-INSTALLATION.md](docs/SERVER-INSTALLATION.md), [docs/BACKUP-AND-RECOVERY.md](docs/BACKUP-AND-RECOVERY.md), and [docs/ONBOARDING-CHECKLIST.md](docs/ONBOARDING-CHECKLIST.md) before exposing the application to public traffic. Before deploying on your Linux server, also run `sudo nginx -t`, `npm audit --omit=dev` (in `frontend/`), and `pip-audit` (in a networked Python environment).
