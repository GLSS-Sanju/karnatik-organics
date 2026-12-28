# Karnatik Organics — Handmade Soap & Skincare E-Commerce Platform

> **Feel the real. Be the real.**  
> Multi-page e-commerce storefront and isolated administrator console crafted for **Karnatik Organics** (Shivamogga, Karnataka, India). Configured for **Hosty Care / cPanel PHP 8.1+ + MySQL/MariaDB** hosting with **zero Python, zero Node.js, and zero Composer** required on the server, while keeping the editable React + TypeScript UI source in `frontend/` for local builds.

## Technology Stack

| Layer | Technology | Details |
|---|---|---|
| **Storefront & Admin UI** | React 18, TypeScript, Vite, Tailwind CSS, React Router, `react-helmet-async` | Pre-built static bundle (`deploy/hostycare/public_html/`) served directly by LiteSpeed/Apache with `.htaccess` SPA routing, dark red `#9C2220` theme (Light & Dark modes), mobile-first UI |
| **Backend REST API** | Pure PHP 8.1+ (PDO MySQL/MariaDB, zero Composer) | Dependency-free front controller ([php_backend/index.php](php_backend/index.php)) behind `/api/v1/*`, `/media/*`, `/sitemap.xml`, `/robots.txt`, GST engine, fail-closed Razorpay (`ALLOW_MOCK_PAYMENTS=false`), Shiprocket & STARTTLS SMTP mailer |
| **Database & Schema** | MySQL 8+ / MariaDB 10.6+ (or SQLite for local tests) | Full `0001`–`0016_db_backups` phpMyAdmin DDL at [deploy/sql/karnatik_organics_mysql.sql](deploy/sql/karnatik_organics_mysql.sql) + idempotent CLI seeder [php_backend/seed_once.php](php_backend/seed_once.php) |
| **Security & Crypto** | Argon2id (`PASSWORD_ARGON2ID`), OpenSSL `AES-128-CBC + HMAC-SHA256` (Fernet `enc:v1:`), `HMAC-SHA512` | Password pre-hashing, blind lookup indexes, encrypted PII at rest, CSRF double-submit + Origin validation, sliding-window rate limiting, RFC 6238 TOTP 2FA, CSP for Google Maps & Razorpay |

---

## Key Features

- **Customer Storefront (`19` Routes):** Home, Shop (search/filter/sort/pagination), Product Detail (multi-photo/video gallery, verified reviews), Ingredients (`/ingredients`), Our Story (`/about`), Contact (`/contact` with consent-gated Google Maps), Cart & Checkout (GST CGST/SGST/IGST math, Razorpay, COD, Shiprocket tracking, 24-hr cancel cutoff), Unified Login (`/login` for both customers and admins), Account (`/account`), Lucky Spin Wheel, Custom Pages (`/p/:slug`), Legal pages & 404.
- **Isolated Admin Console (`/admin/*`):** 3-tier RBAC (`super_admin`, `store_manager`, `order_staff`) with dynamic per-admin `custom_permissions`, Dashboard KPIs, Products/Categories/Media uploads, Ingredients & Our Story CRUD, Banners/Ticker/Videos/Festivals/Page Builder, Coupons, Spin Wheel, Orders/Inventory, Customers, formula-safe CSV reports, Audit Logs, Settings/Branding (`super_admin`-locked colours & logo), and **Super-Admin Monthly Database Backups** (`.sql.gz` download + SMTP email attachment up to 18 MB + [php_backend/backup_cron.php](php_backend/backup_cron.php)).

---

## Directory Layout

```text
karnatik-organics/
├── php_backend/                   # Zero-dependency PHP 8.1+ REST API (deploy OUTSIDE public_html)
│   ├── index.php                  # Front controller
│   ├── seed_once.php              # Idempotent CLI seeder (roles, permissions, 5 soaps, #9C2220 settings)
│   ├── backup_cron.php            # Monthly automated DB backup cron script
│   ├── test_smoke.php             # Pure PHP CLI smoke test
│   ├── core/                      # config.php, db.php, crypto.php, http.php, mail.php, auth.php
│   └── routes/                    # public.php, auth.php, shop.php, shipping_and_orders.php, admin.php, admin_extra.php
├── deploy/
│   ├── hostycare/                 # Ready-to-upload Hosty Care bundle & DEPLOY-HOSTYCARE.md
│   │   ├── .env.hostycare.example
│   │   └── public_html/           # Compiled static React assets + .htaccess + api/index.php bridge
│   └── sql/
│       ├── karnatik_organics_mysql.sql    # phpMyAdmin-importable MySQL/MariaDB schema (0001..0016)
│       └── karnatik_organics_sqlite.sql   # SQLite schema for local testing
├── frontend/                      # Editable React + TypeScript source (rebuild locally after UI edits)
├── docs/                          # PRD, TRD, Schema, API, Security, Test Cases & Client Confirmation
└── .env.example                   # Environment template (place filled .env outside public_html)
```

---

## Hosty Care Deployment (Zero Python / Zero Node.js / Zero Composer)

Follow [deploy/hostycare/DEPLOY-HOSTYCARE.md](deploy/hostycare/DEPLOY-HOSTYCARE.md):
1. Create a **MySQL / MariaDB** database in cPanel and import [deploy/sql/karnatik_organics_mysql.sql](deploy/sql/karnatik_organics_mysql.sql) via **phpMyAdmin**.
2. Upload `php_backend/` to `/home/<cpanel-user>/php_backend/` and `deploy/hostycare/public_html/` to `/home/<cpanel-user>/public_html/`.
3. Save `.env` (copied from `.env.hostycare.example`) at `/home/<cpanel-user>/.env` (`chmod 600`) with `SECRET_KEY`, `PUBLIC_BASE_URL`, `DB_*`, SMTP (Hosty Care Email or Gmail App Password), and Razorpay/Shiprocket keys.
4. Enable **PHP 8.2 / 8.3** in cPanel (`pdo_mysql`, `openssl`, `curl`, `mbstring`, `fileinfo`, `zlib`) and run `php /home/<cpanel-user>/php_backend/seed_once.php` once.
5. Schedule monthly DB backups in **cPanel → Cron Jobs** (daily at `02:30`): `php /home/<cpanel-user>/php_backend/backup_cron.php`.

---

## Local Build & Testing (Windows PowerShell)

```powershell
# 1. Lint all PHP files & run pure PHP CLI smoke test (requires PHP 8.1+ with pdo_sqlite, openssl, zlib)
php php_backend/test_smoke.php

# 2. Rebuild frontend after UI edits and update deploy/hostycare/public_html/
cd frontend
npm install
npm test
npm run build
Copy-Item -Path "dist\*" -Destination "..\deploy\hostycare\public_html\" -Recurse -Force
```
