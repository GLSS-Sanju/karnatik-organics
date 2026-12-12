# Product Requirements Document (PRD) — Karnatik Organics

**Document Version:** 1.1  
**Date:** 2026-12-12  
**Project Name:** Karnatik Organics  
**Location:** Shivamogga, Karnataka, India  
**Status:** Implemented & Verified (Core Platform Ready for Store Setup & Launch)

---

## 1. Executive Summary

Karnatik Organics is a handmade soap and natural skincare business based in Karnataka, India. This project delivers a production-oriented, multi-page e-commerce web application and separate administrator operations console designed to run **entirely on business-owned physical hardware** with **zero paid cloud hosting, cloud databases, cloud object storage, or container orchestration dependencies**.

The platform enables customers to discover handmade soaps, inspect verified product ingredients and usage details, register and manage accounts securely, place orders with Cash on Delivery (and optional UPI/gateway support), and track fulfillment end-to-end. Simultaneously, it provides business owners and authorized staff with a tightly controlled, audited Administrator Console to manage inventory, products, customers, orders, and sales reporting.

---

## 2. Business Goals & Principles

1. **Zero Paid Cloud Dependency:** Run reliably on a single physical Linux (or Windows) server controlled by the business using MySQL/MariaDB or PostgreSQL, FastAPI, React, Nginx, and local disk storage.
2. **LAN-First & Public-Ready:** Operate smoothly on the local business network even before public DNS/HTTPS/port-forwarding is configured, while providing a documented path to secure public internet deployment.
3. **Truthfulness & Content Integrity:** Never fabricate product prices, ingredients, certifications, medical claims, customer reviews, or business contact information. All initial product records without verified business inputs must be clearly flagged as editable sample placeholders managed by the Administrator.
4. **Security by Design:** Treat authentication, RBAC, data isolation, transaction safety, and upload security as foundational requirements—never trusting client-side validation or UI hiding.
5. **Maintainable Modularity:** Clean, well-documented code without unnecessary overengineering, Docker, or Kubernetes.

---

## 3. Target User Personas

| Persona | Description | Primary Goals | Access Surface |
|---|---|---|---|
| **Guest Visitor** | Prospective customer browsing the storefront | Explore brand story, browse/search soaps, inspect verified ingredients, view FAQs, submit contact inquiry | Storefront (`/`, `/shop`, `/products/:slug`, `/about`, `/ingredients`, `/contact`) |
| **Registered Customer** | Authenticated shopper | Manage profile & saved addresses, manage cart, place orders, check payment status, track/cancel eligible orders, post verified reviews | Storefront + `/cart`, `/checkout`, `/account`, `/orders/:orderNumber/track` |
| **Staff / Order Operator** | Authorized staff member with scoped RBAC permissions | View orders, update fulfillment statuses, view inventory levels | Admin Console (`/admin/*` restricted by permission) |
| **Business Owner / Super Admin** | Full operational & configuration owner | Manage products, pricing, images, inventory adjustments, customer account statuses, staff roles, sales reports, store settings, and audit logs | Full Admin Console (`/admin/*`) |

---

## 4. Initial Product Catalogue Scope

The system launches with the five core soap SKUs in the catalogue:

1. **Coconut Radiance** (`coconut-radiance`)
2. **Lemon Fresh** (`lemon-fresh`)
3. **Marine Green** (`marine-green`)
4. **French Rose** (`french-rose`)
5. **Lavender Meadow** (`lavender-meadow`)

### Required Product Data Model Fields
- Unique Product ID (UUID / internal key) & URL-safe Slug
- Product Name & Short Summary
- Full Description
- Multiple Product Photographs (uploaded and ordered by Admin; no fabricated real photos)
- Price in INR (`₹`)
- Weight (e.g., grams, stored explicitly as numeric value + unit)
- Verified Ingredients list (structured or rich text entered by Admin)
- Verified Product Benefits (entered by Admin; no unverified medical claims)
- Usage Instructions & Storage Instructions
- Category assignment
- Available Quantity & derived/controlled Stock Status (`in_stock`, `low_stock`, `out_of_stock`)
- Active / Inactive visibility flag
- Creation & Last Updated timestamps

> **Seed & Formulation Transparency Note:** Verified packaging photography (`/images/products/*.jpg` / `.webp`) and verified Shivamogga store contact details (`Karnatikorganics@gmail.com`, `+91-7899898719`) are active. Initial seed SKUs keep an explicit `is_placeholder_data` flag and clear placeholder notices where final INR pricing, full batch formulation lists, or verified cosmetic benefits are still pending owner confirmation via `/admin/products`.

---

## 5. Functional Requirements

### 5.1 Public Storefront & Customer Journey (14 Core Pages + Legal/Error Pages)

1. **Home Page (`/`)**
   - Storefront shell: Sticky botanical navigation, announcement bar with one-tap `Call Us` link, dark mode toggle, live cart badge, and floating bottom-right `Call Us` CTA.
   - Hero section: Handmade botanical soap collection photography, main promotional headline (`Give Your Skin The Real Soap.`), `Shop Now` and `Explore Ingredients` CTAs.
   - Featured products & Best-selling soaps sections (driven by live active database products).
   - "Why Choose Karnatik Organics?" 5-pillar strip (`Cold-Pressed Oils`, `Small-Batch Control`, `Gentle Cleansing`, `Clean Formulation`, `Real Oils & Butters`) & Handmade soap craft editorial section.
   - Natural ingredients highlight section (linked to `/ingredients`).
   - Customer testimonials (`Customer Voices` displaying only approved DB reviews, or explicit review-policy state when none are published yet).
   - Interactive FAQ accordion with `Call Us` support CTA + Quality Badges & Trust strip + dynamic Footer (with Sitemap link, verified contact details, and conditional Newsletter subscription).

2. **Shop / Products Page (`/shop`)**
   - Grid of all active soaps showing image (`.webp` `<picture>` with fallback), name, INR price, weight, short description, and stock status badge.
   - Real-time/URL-synced keyword search, category filter, min/max INR price-range filters, in-stock-only toggle, price/newest sorting, and pagination (`page` / `page_size`).
   - Functional **Add to Cart** and **Buy Now** actions (disabled cleanly when out of stock).

3. **Product Details Page (`/products/:slug`)**
   - Multi-image gallery with thumbnails and zoom/preview support.
   - Name, INR price, weight, stock count/status, full description, verified ingredients, verified benefits, usage instructions, storage instructions.
   - Quantity selector bounded by available stock.
   - **Add to Cart** and **Buy Now** buttons.
   - Approved customer reviews list + review submission form for verified buyers (or authenticated customers per business rule).

4. **About Us (`/about`)**
   - Brand introduction, company story, mission, vision, small-batch handmade production philosophy, and brand values (editable/configurable text without fabricated claims).

5. **Ingredients & Benefits (`/ingredients`)**
   - Ingredient glossary/explanations (admin-managed verified content), per-product ingredient lists fetched dynamically from active products, usage notes, and ingredient FAQs.

6. **Contact Us (`/contact`)**
   - Business email, phone, WhatsApp link/number, physical Karnataka address (sourced from configurable Store Settings).
   - Backend-validated Contact Form (name, email, phone optional, subject, message) persisted to PostgreSQL (`contact_messages`) with rate limiting and optional SMTP forwarding.
   - Google Maps embed rendered **only if** a map embed URL/key is explicitly configured in Store Settings.

7. **Customer Registration (`/register`)**
   - Fields: Full Name, Email Address, Mobile Number (10-digit Indian format validation), Password, Confirm Password, Terms & Conditions acceptance checkbox.
   - Strong password policy (minimum 10 chars, uppercase, lowercase, digit, special character), duplicate email prevention, Argon2id hashing, clear inline validation messages.

8. **Customer Login (`/login`)**
   - Fields: Email Address, Password (with show/hide toggle), Remember Me checkbox, Forgot Password link, Register link.
   - Brute-force lockout / rate limiting, secure HttpOnly cookie session, safe redirect back to requested page (no open-redirect vulnerabilities).

9. **Forgot Password & Reset (`/forgot-password`, `/reset-password`)**
   - Non-enumerating response ("If an account exists for that email, reset instructions have been prepared/sent").
   - Cryptographically random, time-limited (15 minutes), single-use SHA-256 hashed reset token.
   - Configurable SMTP delivery; documents SMTP dependency clearly when unconfigured.

10. **Shopping Cart (`/cart`)**
    - Add, update quantity, remove items, clear cart.
    - Persistent DB-backed cart for logged-in customers (plus safe guest local cart that merges on login, re-validated against server stock and prices).
    - Server-calculated subtotal, configurable shipping charges (e.g., flat rate + free shipping threshold from Store Settings), and final total.
    - Explicit stock warnings if requested quantity exceeds live inventory.

11. **Checkout (`/checkout`)**
    - Requires authenticated customer session (prompt/redirect cleanly from Cart/Buy Now).
    - Customer contact details, saved delivery address selector + new address form (Karnataka / Indian PIN code validation).
    - Complete itemized order summary, shipping calculation, final total.
    - Payment method selection:
      - **Cash on Delivery (COD)** — enabled by default.
      - **Manual UPI / Payment Gateway** — optional, controlled via Admin Settings; never stores card numbers, CVV, or banking credentials; payment status verified server-side.
    - Atomic PostgreSQL transaction creating order, decrementing stock (`SELECT ... FOR UPDATE`), creating payment record, clearing cart, and recording initial status history.

12. **Order Confirmation (`/order-confirmation/:orderNumber`)**
    - Displays order number, customer details, shipping address, itemized products, payment method, payment status, order date, current status, and print-friendly receipt button.
    - Protected by strict ownership check.

13. **Customer Dashboard (`/account`)**
    - View and update permitted profile fields (name, mobile) and manage delivery addresses.
    - View previous orders and detailed order breakdowns, payment status, and delivery tracking links.
    - Change password (requires current password verification; invalidates other active sessions).
    - Log out (invalidates server session and clears cookies).
    - Strict isolation: customers can only read/mutate their own records.

14. **Order Tracking (`/orders/:orderNumber/track`)**
    - Visual milestone progress bar:
      `Order Placed` → `Order Confirmed` → `Processing` → `Shipped` → `Out for Delivery` → `Delivered` (plus `Cancelled` branch).
    - Displays timestamped status history entries.
    - Allows customer self-cancellation **only** when order status is `order_placed` or `order_confirmed` (before `processing`/`shipped`), atomically restoring product inventory inside a DB transaction.

15. **Supporting Pages:** Custom 404 Not Found, Terms & Conditions (`/terms`), Privacy Policy (`/privacy`).

---

### 5.2 Administrator Console (`/admin/*`)

Completely separate route tree, UI layout, authentication session cookie/scope, and backend API namespace (`/api/v1/admin/*`):

1. **Admin Login (`/admin/login`)**: Separate login endpoint, Argon2id verification, optional TOTP MFA (configurable), strict rate limiting, audit-logged success/failure.
2. **Admin Dashboard (`/admin/dashboard`)**: KPI summary cards (Total Customers, Total Orders, Total Products, Total Revenue, Pending/Completed/Cancelled Orders, Low-Stock count), recent orders table, 14-day revenue bar chart, and live `Store Onboarding & Launch Checklist`.
3. **Customer Management (`/admin/customers`)**: Search/filter customer accounts, view ID, full name, email, mobile, registration date, account status, total orders, and order history; activate/suspend accounts (with audit log). **Absolute Privacy Rule:** Admin APIs and UI never expose password hashes, plain passwords, reset tokens, or session tokens, while stored PII is encrypted at rest (`ProtectedText`).
4. **Product & Review Management (`/admin/products`)**: Create/edit/delete (with confirmation modal) products, create categories, upload/reorder/delete multiple product photos, moderate customer product reviews (approve/hide), manage INR prices, weights, ingredients, benefits, usage/storage instructions, stock counts, and active/inactive toggles.
5. **Order Management (`/admin/orders`)**: View all orders with customer contact details, shipping address, line items, totals, payment method/status, update payment verification status (for UPI/COD), transition order statuses with optional tracking note, view full timestamped history.
6. **Inventory Management (`/admin/inventory`)**: Monitor live stock, perform audited stock adjustments (restock, damage/write-off, correction) with mandatory reason note, filter low-stock (`<= threshold`) and out-of-stock SKUs, inspect `inventory_transactions` ledger.
7. **Sales Reports (`/admin/reports`)**: Daily/weekly/monthly sales aggregation, total revenue, product-wise sales, best-selling products, order status breakdown, and server-generated **CSV** and **Excel (`.xlsx`)** exports for sales, orders, and customers.
8. **Store Settings, Contact Inbox & Security (`/admin/settings`, `/admin/audit-logs`)**: Manage business contact details, shipping fee & free-shipping threshold, optional feature toggles (Newsletter, Google Maps embed, UPI/COD config, SMTP status), inspect submitted contact form messages, manage Admin TOTP 2FA, and inspect Security Audit Logs (`/admin/audit-logs`).

---

## 6. Non-Functional Requirements

- **Performance:** Route-based `React.lazy` splitting + `react-vendor` chunking, `.webp` `<picture>` assets with preloaded hero imagery, gzip compression and static caching via Nginx.
- **Security:** Argon2id password hashing, keyed `HMAC-SHA256` lookup hashes (`email_hash`, `mobile_hash`), Fernet (`AES-128-CBC + HMAC-SHA256`) at-rest PII encryption, HttpOnly/SameSite revocable DB sessions, parameterized ORM queries, CSRF + Origin protection, Pillow upload sanitization, and 3-role RBAC.
- **Accessibility:** WCAG 2.1 AA contrast, semantic landmarks, full keyboard navigation, visible focus outlines, proper form labels and ARIA states.
- **SEO & GEO:** Unique meta titles & descriptions, static + dynamic Open Graph (`og-preview.jpg`) and Twitter Card tags, canonical URLs, dynamic `sitemap.xml` (with active products & `<image:image>` tags), `robots.txt`, JSON-LD (`Organization`, `WebSite`, `FAQPage`, `CollectionPage`, `Product`, `BreadcrumbList`) without fabricated claims or ranking guarantees.
- **Reliability:** Transactional stock updates with row-level locking (`FOR UPDATE`) to prevent overselling; automated PostgreSQL & MySQL/MariaDB + media backup/restore scripts.

---

## 7. Explicit Scope Exclusions & Constraints

- No paid cloud hosting, managed RDS/S3, or SaaS dependencies required to run the core storefront and admin console.
- No Docker, Docker Compose, or Kubernetes.
- No deployment to a live public server without explicit user authorization.
- No invented business legal registrations, certifications (e.g., AYUSH/organic seals), or medical efficacy claims.
