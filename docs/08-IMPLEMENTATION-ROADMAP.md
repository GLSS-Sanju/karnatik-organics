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
- **Deliverables:** Separate `/admin/login` (with optional TOTP MFA), `/admin/dashboard` analytics & SVG charts, `/admin/customers` (strictly excluding passwords/hashes/tokens), `/admin/products` CRUD + image upload + review moderation, `/admin/inventory` adjustments & alerts, `/admin/reports` (CSV + `.xlsx` export for sales, orders & customers), `/admin/settings` & contact inbox, and isolated `/admin/audit-logs` viewer.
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
