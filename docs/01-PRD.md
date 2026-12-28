# Product Requirements Document (PRD) — Karnatik Organics

**Document Version:** 1.2  
**Date:** 2026-12-16  
**Project Name:** Karnatik Organics  
**Location:** Shivamogga, Karnataka, India  
**Status:** Implemented & Verified (Phases 1–5 Complete)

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
- Price in INR (`₹`), optional Discount `%` (`discount_percent`), and Admin-private Cost Price (`cost_price_inr` for Dashboard P&L, never exposed publicly)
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

### 5.1 Public Storefront & Customer Journey (19 Storefront Routes)

1. **Home Page (`/`)**
   - Storefront shell: Sticky botanical navigation, announcement bar with one-tap `Call Us` link, dark mode toggle, live cart badge, dismissible **Getting Started** onboarding bar (`secureCache.ts`), floating bottom-right `Call Us` CTA, and **Cookie & Privacy Consent Banner**.
   - Hero section: Handmade botanical soap collection photography, main promotional headline (`Give Your Skin The Real Soap.`), `Shop Now` and `Explore Ingredients` CTAs.
   - Featured products, **Deals & Festival Offers** banner (`/api/v1/public/offers`), **Buy Again** shelf (`/api/v1/account/buy-again` for signed-in repeat customers), and Best-selling soaps sections (driven by live active database products).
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
   - Name, effective & discounted INR price (`discount_percent`), weight, stock count/status, full description, verified ingredients, verified benefits, usage instructions, storage instructions, and Wishlist heart toggle.
   - Quantity selector bounded by available stock.
   - **Add to Cart** and **Buy Now** buttons.
   - Approved customer reviews list + review submission form for verified buyers (or authenticated customers per business rule).

4. **About Us (`/about`)**
   - Brand introduction, company story, mission, vision, small-batch handmade production philosophy, and brand values (editable/configurable text without fabricated claims).

5. **Ingredients & Benefits (`/ingredients`)**
   - Ingredient glossary/explanations (admin-managed verified content), per-product ingredient lists fetched dynamically from active products, usage notes, and ingredient FAQs.

6. **Contact Us (`/contact`)**
   - Business email, phone, WhatsApp link/number, physical Karnataka address (sourced from configurable Store Settings).
   - Backend-validated Contact Form (name, email, phone optional, subject, message) persisted to MySQL/PostgreSQL (`contact_messages`) with rate limiting and optional SMTP forwarding.
   - Google Maps embed rendered **only if** a map embed URL/key is explicitly configured in Store Settings **and** accepted in Cookie & Privacy Consent (`thirdPartyMaps`).

7. **Customer Registration (`/register`)**
   - Fields: Full Name, Email Address, Mobile Number (10-digit Indian format validation), Password, Confirm Password, Terms & Conditions acceptance checkbox.
   - Strong password policy (minimum 10 chars, uppercase, lowercase, digit, special character), duplicate email prevention, Argon2id hashing, clear inline validation messages.

8. **Customer Login (`/login`)**
   - Fields: Email Address, Password (with show/hide toggle), Remember Me checkbox, Forgot Password link, Register link.
   - Brute-force lockout / rate limiting, secure HttpOnly cookie session, safe redirect back to requested page (no open-redirect vulnerabilities).

9. **Forgot Password & Reset (`/forgot-password`, `/reset-password`)**
   - Non-enumerating response ("If an account exists for that email, reset instructions have been prepared/sent").
   - Cryptographically random, time-limited (15 minutes), single-use **SHA-512** hashed reset token.
   - Configurable SMTP delivery; documents SMTP dependency clearly when unconfigured.

10. **Shopping Cart (`/cart`)**
    - Add, update quantity, remove items, clear cart.
    - Persistent DB-backed cart for logged-in customers (plus AES-GCM encrypted guest cart via `secureCache.ts` that merges on login, re-validated against server stock and prices).
    - Server-calculated subtotal, product discounts, configurable shipping charges (e.g., flat rate + free shipping threshold from Store Settings), and final total.
    - Explicit stock warnings if requested quantity exceeds live inventory.

11. **Checkout (`/checkout`)**
    - Requires authenticated customer session (prompt/redirect cleanly from Cart/Buy Now).
    - Exclusive **10–15 minute low-stock reservation hold** countdown (`POST /checkout/reserve`) blocking concurrent overselling of scarce bars (`409` countdown conflict banner when held by another shopper).
    - **Delivery Location & GPS Verification:** Browser geolocation (`navigator.geolocation`) and 6-digit Indian PIN code validation (`POST /checkout/verify-location`) required before order submission.
    - **Festival & Lucky 10%–15% Coupons:** Coupon validation & member-slot check (`POST /checkout/apply-coupon`), plus prefill from saved customer payment preferences (`COD` or Manual UPI ID).
    - Atomic DB transaction verifying inventory + active holds (`SELECT ... FOR UPDATE`), applying discounts/coupons, recording GPS coordinates/verification flag, creating order/notifications/2-stage CRM follow-up, and clearing cart.

12. **Order Confirmation (`/order-confirmation/:orderNumber`)**
    - Displays order number, customer details, shipping address, itemized products, applied discounts/coupons, payment method, payment status, order date, current status, and print-friendly receipt button.
    - Protected by strict ownership check.

13. **Customer Dashboard (`/account`)**
    - Seven sidebar sections: **My Orders** (with expected delivery date, dispatch stage, location & lock status), **Notifications** (live delivery alerts + mark all read), **Wishlist** (save/remove/add-to-cart), **Profile Details**, **Saved Addresses**, **Payment Preferences** (COD / UPI ID only, never cards/CVV), and **Change Password** (requires current password; invalidates other active sessions) + Log out.
    - Strict isolation: customers can only read/mutate their own records.

14. **Order Tracking (`/orders/:orderNumber/track`)**
    - Visual milestone progress bar:
      `Order Placed` → `Order Confirmed` → `Processing` → `Shipped` → `Out for Delivery` → `Delivered` (plus `Cancelled` branch), alongside `expected_delivery_date`, `tracking_stage` (`Confirmed`, `Packing`, `Near Your Location`, `Delivered`), `tracking_location`, and `GPS Verified` badge.
    - Displays timestamped status history entries (including checkpoint locations).
    - Allows customer self-cancellation **only within 24 hours** when status is `order_placed` or `order_confirmed`, atomically restoring stock inside a DB transaction; afterwards displays a visible disabled **`Cancel Locked`** button with the backend lock reason.

15. **Supporting Pages & Error Handling:** Custom 404 Not Found, Terms & Conditions (`/terms`), Privacy Policy (`/privacy`), Refund & Cancellation Policy (`/refund-policy`), Cookie & Privacy Consent banner, and user-friendly HTTP status guidance (`httpStatus.ts`).

---

### 5.2 Administrator Console (`/admin/*`)

Completely separate route tree, UI layout, authentication session cookie/scope, and backend API namespace (`/api/v1/admin/*`):

1. **Unified Login (`/login`)**: Single login page supporting email **or username** for both customers and admins (including newly created admins) with `HMAC-SHA512 + Argon2id` verification, optional TOTP MFA, strict session cookie isolation, rate limiting, and audit-logged success/failure. Legacy `/admin/login` redirects to `/login`.
2. **Admin Dashboard (`/admin/dashboard`)**: Header **Notification Bell** + Windows/Browser desktop alerts, **Timed Top Storefront Offer Bar & Timer** (`promo_offer_percent`, `promo_offer_code`, `promo_starts_at`, `promo_ends_at`), **Super-Admin Investment vs Sales Ledger** (`investments.manage`), **Profit & Loss (P&L)** metrics (`reports.read`), **Super-Admin Data Reset & Factory Wipe** (`data.reset`), **10–25 Day Two-Time CRM Follow-Up Queue**, `AdminAccessManager` (`5–6+` team accounts), recent orders table, 14-day revenue bar chart, and live `Store Onboarding & Launch Checklist`.
3. **Customer Management (`/admin/customers`)**: Search/filter customer accounts, view ID, full name, email, mobile, registration date, account status, total orders, and order history; activate/suspend accounts (with audit log). **Absolute Privacy Rule:** Admin APIs and UI never expose password hashes, plain passwords, reset tokens, or session tokens, while stored PII is encrypted at rest (`ProtectedText`).
4. **Product & Review Management (`/admin/products`)**: Create/edit/delete (with confirmation modal) products, discount `%`, Super-Admin-only wholesale `cost_price_inr` (`investments.manage`), create categories, upload/reorder/delete multiple product photos, moderate customer product reviews (approve/hide), and badge `Verified Purchase` reviews.
5. **Coupons & Festival Promos (`/admin/coupons`)**: Manage fixed `%` and lucky-range (`10%–15%`) promo codes, single-use per customer rules, maximum member slot caps, minimum INR order thresholds, validity windows, and storefront promotional banner visibility.
6. **Order & Delivery OTP Management (`/admin/orders`)**: View all orders with customer contact details, shipping address, GPS badge, applied coupon, line items, totals, payment method/status verification, **Order Confirm with Expected Delivery Date**, **Delivery Person assignment (`order_staff`)**, **Super-Admin 6-digit Delivery OTP generation**, **Customer OTP verification before marking Delivered** (only `super_admin` has `delivery.otp_override` with audited reason), and granular **Tracking Stage / Hub Location** updates that notify customers automatically.
7. **Inventory Management (`/admin/inventory`)**: Monitor live stock, perform audited stock adjustments (restock, damage/write-off, correction) with mandatory reason note, filter low-stock (`<= threshold`) and out-of-stock SKUs, inspect `inventory_transactions` ledger.
8. **Sales Reports (`/admin/reports`)**: Daily/weekly/monthly sales aggregation, total revenue, product-wise sales, best-selling products, order status breakdown, and server-generated **CSV** and **Excel (`.xlsx`)** exports for sales, orders, and customers.
9. **Store Settings, Team Governance, Contact Inbox & Security (`/admin/settings`, `/admin/audit-logs`)**: Manage business contact details, shipping fee & free-shipping threshold, hold duration, CRM 10–25d reminder days, optional `ntfy` mobile push, promo strip & support hours, Newsletter/Maps/UPI/COD/SMTP toggles, self-service Admin username/email/password rotation, `super_admin` multi-admin account creation & role governance, inspect Contact Messages, manage TOTP 2FA, and audit Security Audit Logs (`/admin/audit-logs`).

---

## 6. Non-Functional Requirements

- **Performance:** Route-based `React.lazy` splitting + `react-vendor` chunking, `.webp` `<picture>` assets with preloaded hero imagery, Nginx upstream keepalive pooling (`karnatik_api_pool`), gzip compression, and ETag/`304` static caching.
- **Security:** `HMAC-SHA512 + Argon2id` password hashing, keyed 128-character `HMAC-SHA512` lookup hashes (`email_hash`, `username_hash`, `mobile_hash`), `SHA-512` session/reset tokens, `verify_webhook_signature()` HMAC verification, Fernet (`AES-128-CBC + HMAC-SHA256`) at-rest PII encryption, AES-GCM encrypted client cache (`secureCache.ts`), HttpOnly/SameSite revocable DB sessions, parameterized ORM queries, CSRF + Origin protection, Pillow upload sanitization, and multi-role RBAC.
- **Accessibility:** WCAG 2.1 AA contrast, semantic landmarks, full keyboard navigation, visible focus outlines, proper form labels and ARIA states.
- **SEO & GEO:** Unique meta titles & descriptions, static + dynamic Open Graph (`og-preview.jpg`) and Twitter Card tags, canonical URLs, dynamic `sitemap.xml` (with active products & `<image:image>` tags), `robots.txt`, JSON-LD (`Organization`, `WebSite`, `FAQPage`, `CollectionPage`, `Product`, `BreadcrumbList`) without fabricated claims or ranking guarantees.
- **Reliability:** Transactional stock updates with row-level locking (`FOR UPDATE`) to prevent overselling; automated PostgreSQL & MySQL/MariaDB + media backup/restore scripts.

---

## 7. Explicit Scope Exclusions & Constraints

- No paid cloud hosting, managed RDS/S3, or SaaS dependencies required to run the core storefront and admin console.
- No Docker, Docker Compose, or Kubernetes.
- No deployment to a live public server without explicit user authorization.
- No invented business legal registrations, certifications (e.g., AYUSH/organic seals), or medical efficacy claims.
