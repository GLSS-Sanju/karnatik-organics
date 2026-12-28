# Implementation Roadmap — Karnatik Organics (Milestones 1–14)

**Document Version:** 1.1  
**Date:** 2026-12-12  
**Rule:** Each milestone builds strictly on verified prior milestones and concludes with clear acceptance criteria.

---

## Milestone 1: PRD, TRD, Architecture & Requirements
- **Deliverables:** `docs/01-PRD.md`, `docs/02-TRD.md`, `docs/03-SYSTEM-ARCHITECTURE.md`, `docs/05-DATABASE-SCHEMA.md`, `docs/06-API-SPECIFICATION.md`, `docs/07-SECURITY-ARCHITECTURE.md`, `docs/08-IMPLEMENTATION-ROADMAP.md`.
- **Acceptance Criteria:**
  - All requirements, 14 storefront pages, 8 admin routes, 25 PostgreSQL tables, REST API endpoints, and Mermaid diagrams are documented without paid cloud services, Docker, or Kubernetes.
  - Open business content & environment prerequisites are flagged and approved by the stakeholder before coding.

## Milestone 2: UI/UX Design & Page Structure
- **Deliverables:** `docs/04-UI-UX-SPECIFICATION.md`, design tokens (`tokens.css`), dark/light theme system, responsive navigation/footer/layout shells (`StorefrontLayout`, `AdminLayout`).
- **Acceptance Criteria:**
  - Complete typography, organic color tokens, responsive grid behavior (`360px`–`1440px`), accessible form/focus guidelines, and route skeleton established.

## Milestone 3: Database Design & Migrations
- **Deliverables:** SQLAlchemy 2.0 ORM models (`backend/app/models/*`), Alembic configuration & initial schema migration (`backend/alembic/versions/*`), idempotent seed script (`backend/app/seed.py`).
- **Acceptance Criteria:**
  - `alembic upgrade head` creates all normalized tables, constraints, and indexes cleanly on PostgreSQL or MySQL/MariaDB.
  - Seed script populates RBAC roles/permissions, `store_settings`, initial categories, and the initial 5 soap SKUs without fabricating medical claims.

## Milestone 4: Backend API Foundation & Public Endpoints
- **Deliverables:** FastAPI app factory, Pydantic settings, global sanitized exception handlers, CORS, CSRF middleware, rate limiter, `/health`, `/public/store-info`, `/public/contact`, `/public/newsletter`.
- **Acceptance Criteria:**
  - Invalid inputs return structured 422 responses; unhandled exceptions return sanitized 500 JSON without stack traces; rate-limiting blocks abuse bursts.

## Milestone 5: Customer Authentication & Security
- **Deliverables:** Argon2id password hashing, registration, login (`Remember Me`), logout, DB-backed `user_sessions`, `ko_customer_session` cookie, forgot/reset password tokens, change password, customer profile & address endpoints.
- **Acceptance Criteria:**
  - Duplicate email rejected, weak password rejected, non-enumerating forgot-password, single-use 15-min reset tokens enforced, cross-customer IDOR attempts return 403/404.

## Milestone 6: Frontend Website Development
- **Deliverables:** All 14 customer storefront pages + `/terms`, `/privacy`, `/404`, sticky header, dark mode toggle, FAQ accordion, back-to-top button, accessible forms, print receipt CSS.
- **Acceptance Criteria:**
  - Every link and button works or displays clear disabled state; zero horizontal overflow on mobile/tablet/desktop; zero console errors.

## Milestone 7: Product Catalogue & Product Management
- **Deliverables:** Public `/products`, `/products/{slug}`, `/categories`, reviews endpoints; Frontend `/shop`, `/products/:slug`, `/ingredients`; Admin `/admin/products` CRUD + secure multi-image Pillow upload & sanitization.
- **Acceptance Criteria:**
  - Search, category filtering, and sorting work smoothly; image uploads reject invalid MIME/magic bytes, strip EXIF, store outside code directories, and render on product pages.

## Milestone 8: Shopping Cart & Checkout
- **Deliverables:** Persistent DB cart + guest cart login merge, backend price/shipping/total calculation, atomic `SELECT ... FOR UPDATE` checkout transaction, Cash on Delivery + optional Manual UPI workflow.
- **Acceptance Criteria:**
  - Manipulated client prices are ignored; concurrent checkout attempts cannot oversell stock; order confirmation displays verified order number and breakdown.

## Milestone 9: Order Management & Tracking
- **Deliverables:** Customer `/account` orders view, `/orders/:orderNumber/track` 6-step milestone UI, self-cancellation for eligible statuses (atomically restoring stock), Admin `/admin/orders` status & payment verification transitions with history log.
- **Acceptance Criteria:**
  - Invalid state transitions are blocked; cancellation restores exact `inventory.available_quantity` and logs `inventory_transactions`; status history records actor & timestamp.

## Milestone 10: Administrator Console
- **Deliverables:** Unified `/login` (with optional TOTP MFA & strict cookie isolation; `/admin/login` redirects here), `/admin/dashboard` analytics & SVG charts, `/admin/customers` (strictly excluding passwords/hashes/tokens), `/admin/products` CRUD + image upload + review moderation, `/admin/inventory` adjustments & alerts, `/admin/reports` (CSV + `.xlsx` export for sales, orders & customers), `/admin/settings` & contact inbox, and isolated `/admin/audit-logs` viewer.
- **Acceptance Criteria:**
  - Customer session tokens are rejected on all `/api/v1/admin/*` routes; staff roles respect RBAC permissions; CSV/XLSX exports sanitize formula characters.

## Milestone 11: Security Testing & Bug Fixing
- **Deliverables:** Automated security test suite in `tests/backend/` covering IDOR, privilege escalation, SQLi/XSS sanitization, CSRF enforcement, file upload rejection, rate limiting, password hashing, and race-condition stock safety, plus cleanup pass.
- **Acceptance Criteria:**
  - All security tests pass against real endpoints; zero dead buttons, broken routes, or debug leaks remain.

## Milestone 12: Performance, SEO & Accessibility
- **Deliverables:** Unique per-page `<title>`, `<meta description>`, canonical links, Open Graph, dynamic `sitemap.xml`, `robots.txt`, JSON-LD (`Organization`, `Product`, `BreadcrumbList`), lazy-loaded `<picture>` WebP images with JPG/PNG fallbacks, preloaded hero imagery, manual `react-vendor` + route-level `React.lazy` chunks, WCAG keyboard/focus audit.
- **Acceptance Criteria:**
  - Frontend production build compiles cleanly (`npm run build`); Lighthouse/axe accessibility & semantic structure pass core checks.

## Milestone 13: Physical Server Installation & Deployment Documentation
- **Deliverables:** `deploy/nginx/karnatik-organics.conf`, `deploy/systemd/karnatik-api.service`, `deploy/scripts/backup_db_and_media.sh`, `deploy/scripts/restore_db_and_media.sh`, `docs/SERVER-INSTALLATION.md`, `docs/BACKUP-AND-RECOVERY.md`, `README.md`.
- **Acceptance Criteria:**
  - Beginner-friendly step-by-step physical server instructions covering PostgreSQL local binding, Nginx + HTTPS (Certbot + LAN mode), UFW, SSH hardening, CGNAT/ISP/DDNS/port-forwarding guidance, and tested backup/recovery procedures.

## Milestone 14: Final Testing & Delivery Report
- **Deliverables:** Full automated unit/integration/E2E journey execution logs, actual test output summary, verified feature inventory, known limitations, and unverified items disclosure.
- **Acceptance Criteria:**
  - All runnable automated tests execute cleanly after the final edit with real observed output reported honestly.

## Milestone 15: Post-Audit Hardening, SEO/OG, Onboarding & Cryptographic PII Upgrade
- **Deliverables:** Reverse-proxy IP anti-spoofing (`rate_limit.py`), `1200×630` Open Graph social banner (`og-preview.jpg`), static + dynamic Twitter/OG/JSON-LD SEO metadata, rich `/sitemap.xml` with categories & `<image:image>` tags, live Admin Dashboard Store Onboarding Checklist + `docs/ONBOARDING-CHECKLIST.md`, one-tap `Call Us` controls, and Alembic `0002_crypto_credentials_pii` (`HMAC-SHA256` lookup hashes + Fernet `ProtectedText`/`ProtectedJSON` encryption at rest).
- **Acceptance Criteria:**
  - Raw database assertions prove zero plaintext passwords, emails, names, phone numbers, or street addresses in DB rows (`test_auth_and_isolation.py`).
  - Full backend pytest, TypeScript build, Vite production build, and Vitest suites pass cleanly after all changes.

## Milestone 16: SHA-512 Upgrades, Notifications, 10–25d CRM, 15m Stock Locks, Coupons, 24h Cancel Lock & Multi-Admin (Completed)
- **Phases 1 & 2 (Completed & Verified — 21 `pytest` tests passing):**
  - `HMAC-SHA512 + Argon2id` password hashing, `128`-char `HMAC-SHA512` credential/username/mobile lookup hashes, `SHA-512` session/reset tokens, `Cache-Control: no-store` on private APIs, and `verify_webhook_signature()`.
  - Alembic migration `0003_sha512_crm_coupons` adding `admin_users.username`, `admin_notifications`, `customer_notifications`, `crm_followups`, `inventory_reservations`, `coupons`, `coupon_redemptions`, `wishlist_items`, `customer_payment_preferences`, order delivery dates, granular tracking stages (`Packing`, `Near Your Location`, `Delivered`), GPS snapshots, and product discount/cost fields.
  - Admin credential changes + multi-admin management, Dashboard Profit/Loss P&L metrics, 15-minute concurrent low-stock hold APIs, 24-hour customer cancellation lock, single-use & member-limited lucky `10%–15%` coupons, GPS/PIN validation, wishlist, payment preferences, and `Buy Again`.
- **Phase 3 (Completed — Admin Console UI):**
  - Header Notification Bell + browser desktop system alerts, optional `ntfy` mobile push & SMTP/support config, 10–25d CRM follow-up workspace, Order Confirm with expected delivery date + tracking stage/location editor, `/admin/coupons` & Product discount/cost fields, P&L KPI strip, Admin login by username or email, and Admin Team & Credentials management.
- **Phase 4 (Completed — Customer Storefront & Checkout UI):**
  - Welcome Onboarding banner, Deals & Offers, Buy Again, Wishlist, My Account tabs (Orders, Notifications, Wishlist, Profile, Addresses, Payment Preferences, Change Password), Checkout 15-min countdown hold & GPS/PIN location verification, Festival/Lucky Coupon application, visible `Cancel Locked` button after 24h, `/refund-policy`, Cookie Consent banner, encrypted `secureCache.ts`, and friendly HTTP status guidance (`httpStatus.ts`).
- **Phase 5 (Completed — Nginx Gateway, Security/SEO Audit & Final Verification):**
  - `deploy/nginx/karnatik-organics.conf` updated with `karnatik_api_pool` upstream load balancing, `Permissions-Policy: geolocation=(self)`, ETag/`304` static caching + private API no-cache guarantees, and HTTPS `443` / `308` redirect template.
  - Full codebase route, secret, source-map, dependency, SEO, and automated backend (`pytest`) + frontend (`tsc -b`, `vite build`, `vitest`) verification pass.

## Milestone 17: Post-Release UI Polish, Dashboard Admin Access & Commercial Handover (Completed)
- **Dark-Mode Hero Backdrop Visibility:** Refined `HomePage.tsx` dark-mode opacity/brightness/contrast filters, dark forest gradient scrim, warm collection frame, and corner leaf accents so botanical imagery stays crisp in both Light and Dark themes.
- **Dashboard Admin Credentials & `5–6+` Multi-Admin Management (`AdminAccessManager`):** Added direct **Change My Admin Username & Password** and **Super Admin-Only Create & Maintain Admin Accounts (`5–6+` Team Seats)** cards directly onto `/admin/dashboard` alongside `/admin/settings`, added `username` editing in `PATCH /api/v1/admin/users/{id}`, and ensured `seed.py` persists `username_hash` on bootstrap super-admin accounts.
- **Commercial Valuation & INR Payment Agreement Package:** Authored editable `docs/PROJECT-PAYMENT-AGREEMENT.md` and formatted `docs/Karnatik-Organics-Valuation-And-Agreement.docx` with verified repository metrics, INR pricing benchmarks, module breakdown, IP transfer rules, and milestone receipt ledger.

## Milestone 18: Super-Admin Investments, Guarded Reset, Delivery OTP, Timed Offers & Dual SQL (In Progress / Verified Core)
- **Alembic `0004_invest_otp_offer` & 3-Tier RBAC Lockdown:** Restricted `reports.read`, `investments.manage`, `data.reset`, and `delivery.otp_override` exclusively to `super_admin`; added `investment_records`, `orders.delivery_otp_*` / `assigned_delivery_user_id`, and `store_settings.promo_offer_*`.
- **Storefront & Admin UI:** Added timed Top Offer announcement bar (`promo_offer_percent`, `promo_offer_code`, countdown), `Verified Purchase` review badge, Customer 6-digit Delivery OTP cards & print summary, Delivery Person OTP completion flow, Super-Admin Soap Investment vs Sales ledger, and password/TOTP-guarded Reset / Factory Wipe.
- **Database Scripts & Exports:** Added standalone phpMyAdmin `deploy/sql/karnatik_organics_mysql.sql`, standalone SQLite `deploy/sql/karnatik_organics_sqlite.sql` via `export_mysql_schema.py`, and single-command `init_local_sqlite.py`.

## Milestone 19: Branding, GST, Username, Our Story, Razorpay, Shiprocket, `#9C2220` Theme & Docker/K8s (Completed)
- **Migrations `0011`–`0013`:** Added branding/theme columns, full GST billing + live Cart/Checkout breakdown, customer `username` (set/change + login by username), editable Our Story (`/admin/settings` → `/about`), and Razorpay/Shiprocket order columns.
- **Integrations (Safe Mock Mode):** Added `razorpay_service.py` / `payments.py` (order create, HMAC-SHA256 verify, idempotent double-pay guard, webhook, refund) and `shiprocket_service.py` / `shipping.py` (create shipment, AWB, tracking, cancel, webhook).
- **Theme & Mobile/Bug Fixes:** Replaced all greens with `#9C2220` dark red (`58` files), fixed `/admin/coupons` `400`, removed manual `Regenerate OTP` button, defined `.btn-outline`, added `16px` mobile inputs, `viewport-fit=cover`, `dvh` modals, `sw.js` video range bypass, and cookie banner float hiding.
- **Docker & Kubernetes:** Added non-root multi-stage `Dockerfile`s, `docker-compose.yml`, `k8s/` manifests (PVCs, StatefulSet, migration Job, HPA, TLS Ingress), backup script, and `docs/DOCKER-AND-KUBERNETES.md`.
- **Testing, Security Hardening & Cleanup:** Removed Playwright, `BotanicalOrnaments.tsx` decorative image overlays, unused `AdminLoginPage.tsx`, `"Local Usage Analytics"` consent toggle (`CookieConsentBanner.tsx`), and the `Doorstep Delivery Assignment & Auto OTP` UI panel on `/admin/orders`; merged admin login into `/login`; restricted Indian flag wall/jet flypast strictly to `independence-day`/`republic-day`; locked branding/theme colour changes to `super_admin`; added migrations `0014_custom_perms_ingredients`, `0015_story_sections`, & `0016_db_backups` (per-admin selectable sidebar tab permissions, `/admin/content` old/new Ingredients CRUD & multi-section Our Story CRUD, and `super_admin`-only automated monthly DB backups with download & SMTP attachment); added `ALLOW_MOCK_PAYMENTS=false` default (disabled in production/Vercel), SQLite `NullPool` + 30s product list cache, Vercel client IP rate-limit handling, and Google Maps + Razorpay Checkout CSP updates; updated live MySQL brand colour to `#9C2220`; added `192×192`/`512×512` PWA icons; verified with `pytest` (`78 passed`), `vitest` (`35/35 passed`), and `npm run build` (`13.96s`).
