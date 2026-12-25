# Software Development, Handover & Payment Agreement — Karnatik Organics

> **Important Legal Notice:** This document is a commercial **draft agreement template** prepared for convenience around the Karnatik Organics project deliverables. Before signing or relying on it as a binding contract, both parties should have it reviewed by a qualified advocate or Chartered Accountant in Karnataka, India (including applicable Stamp Duty under the Karnataka Stamp Act, GST invoicing rules, and TDS provisions if applicable).

---

## 1. Parties & Effective Date

This **Software Development, Handover & Payment Agreement** ("Agreement") is entered into on **`[DD/MM/YYYY]`** ("Effective Date") by and between:

1. **Client / Business Owner:**  
   - **Trade / Business Name:** Karnatik Organics (`[Legal Entity Type: Proprietorship / Partnership / LLP / Pvt Ltd]`)  
   - **Authorized Representative:** `[Owner / Authorized Signatory Full Name]`  
   - **Address:** 118/119, Manohar Layout, Abbalagere 1st Hobli, Basavana Ganguru, Shivamogga, Karnataka 577204, India *(or `[Update Registered Business Address]`)*  
   - **Contact Email / Phone:** `[Karnatikorganics@gmail.com]` / `[+91-7899898719]`  
   - **GSTIN / PAN (if applicable):** `[ENTER GSTIN / PAN or N/A]`  

2. **Developer / Service Provider:**  
   - **Full Name / Studio Name:** `[Developer / Contractor Full Name]`  
   - **Address:** `[Developer Street Address, City, State, PIN]`  
   - **Contact Email / Phone:** `[Developer Email]` / `[Developer Mobile Number]`  
   - **PAN / GSTIN (if applicable):** `[ENTER PAN / GSTIN or N/A]`  

*(Collectively referred to as the **"Parties"** and individually as a **"Party"**.)*

---

## 2. Project Scope & Agreed Deliverables

The Developer agrees to deliver, and the Client engages the Developer for, the custom e-commerce web application and isolated administrator platform for **Karnatik Organics**, built for **self-hosted physical server or local business network deployment** (with zero mandatory paid cloud services, Docker, or Kubernetes):

1. **Customer Storefront Web Application (`frontend/`, React + TypeScript + Vite):**
   - Multi-page storefront (`19` customer/public routes including Home, Shop, Product Details `/products/:slug`, About Us, Ingredients & Benefits, Contact Us, Registration/Login/Password Reset, Cart, Checkout, Order Confirmation, Customer Account Dashboard, Order Tracking, Terms, Privacy, Refund Policy `/refund-policy`, and Custom 404).
   - Storefront features: Getting Started onboarding banner, Deals & Festival Offers display, Wishlist, Buy Again shelf, Cookie & Privacy consent controls, encrypted client UI cache (`AES-GCM`), HTTP status error guidance, and SEO/Open Graph metadata (`og-preview.jpg`, dynamic `/sitemap.xml`, `/robots.txt`).
2. **Backend API, Database & Security Architecture (`backend/`, Python + FastAPI + SQLAlchemy + Alembic):**
   - Dual database support for local **MySQL / MariaDB** or **PostgreSQL** (`0001`, `0002`, `0003_sha512_crm_coupons` migrations + bootstrap seed scripts).
   - Cryptographic security controls: `HMAC-SHA512 + Argon2id` passwords, keyed 128-character `HMAC-SHA512` lookup digests, Fernet at-rest PII encryption (`ProtectedText`/`ProtectedJSON`), `SHA-512` session/reset tokens, dual-scope cookies (`ko_customer_session`, `ko_admin_session`), CSRF + Origin checks, `verify_webhook_signature()`, sliding-window anti-spoofed rate limiting, and Pillow upload sanitization.
   - Commerce & operations logic: transactional checkout (`SELECT ... FOR UPDATE`), 10–15 minute low-stock checkout hold locks, PIN & browser GPS serviceability checks, single-use & member-limited festival/lucky coupons, 24-hour customer cancellation cutoff lock, two-stage `10–25` day CRM follow-up reminders, and live order notifications.
3. **Isolated Administrator Console (`/admin/*`, `10` admin routes):**
   - Admin login (email or username + optional TOTP 2FA), Admin team creation & RBAC (`super_admin`, `store_manager`, `order_staff`), self-service admin credential rotation, Dashboard Notification Bell + browser alerts + optional `ntfy` mobile push, Dashboard Profit & Loss (P&L) metrics, CRM follow-up queue, Coupon manager, Product/Discount/Cost/Image/Review management, Order confirmation with expected delivery date & dispatch stage/location updates, Inventory ledger, Sales CSV/Excel reports, Settings, and Audit Logs.
4. **Deployment Configuration & Handover Documentation (`deploy/`, `docs/`, `README.md`):**
   - Nginx reverse-proxy/load-balancer template (`deploy/nginx/karnatik-organics.conf`), systemd service unit (`deploy/systemd/karnatik-api.service`), local PostgreSQL & MySQL backup/restore shell scripts (`deploy/scripts/`), Windows local launcher (`start_dev.ps1`), and complete architectural, API, schema, security, server installation, backup/recovery, and onboarding guides.

---

## 3. Commercial Consideration & Payment Schedule (INR)

### 3.1 Total Agreed Project Fee
- **Base Project Fee:** `INR ₹[TOTAL_AMOUNT]` *(Rupees `[Amount in Words]` Only)*
- **Taxes (if applicable):** `[Inclusive / Exclusive of GST @ 18% if Service Provider is GST-registered; TDS deductible per Income Tax rules if applicable]`
- **Payment Currency:** Indian Rupees (`INR ₹`)

### 3.2 Milestone-Based Payment Schedule

| Milestone | Deliverable / Stage Trigger | Percentage | Amount (`INR ₹`) | Due Date / Trigger | Status |
|---|---|---|---|---|---|
| **Milestone 1** | Agreement Signing & Project Commencement / Codebase Setup | `[e.g., 30%]` | `₹[AMOUNT_1]` | Upon signing this Agreement | `[Pending / Paid]` |
| **Milestone 2** | Core Storefront, Database Schema, Admin Console & Local UAT Build Walkthrough | `[e.g., 40%]` | `₹[AMOUNT_2]` | `[DD/MM/YYYY]` or UAT Review | `[Pending / Paid]` |
| **Milestone 3** | Final Handover, Local Server / LAN Walkthrough & Delivery Sign-Off | `[e.g., 30%]` | `₹[AMOUNT_3]` | Within `[3 / 5 / 7]` business days of Final Sign-Off | `[Pending / Paid]` |
| **Total** | **Complete Project Delivery** | **100%** | **`₹[TOTAL_AMOUNT]`** | | |

### 3.3 Accepted Payment Methods & Account Details
Payments shall be cleared strictly via verifiable electronic banking channels against written receipt/invoice:

- **Account Holder Name:** `[Developer / Business Bank Account Holder]`
- **Bank Name & Branch:** `[Bank Name, Branch]`
- **Account Number:** `[Account Number]`
- **IFSC Code:** `[IFSC Code]`
- **Verified UPI ID (Optional):** `[developer@upi]`

*(Neither Party shall share ATM PINs, card numbers, CVV, or net-banking passwords.)*

### 3.4 Delayed Payment Terms
- Milestone invoices are payable within **`[5 / 7]` calendar days** of receipt and milestone verification.
- Source code repository transfer / production credential handover for final deployment occurs concurrently with or promptly after clearance of **Milestone 3**.
- Optional late-fee or pause clause (if mutually agreed): If any undisputed milestone payment remains overdue beyond **`[14]` days**, the Developer may pause non-delivered subsequent work with written notice until cleared.

---

## 4. Acceptance Testing, Revisions & Change Requests

1. **Acceptance Window:** Upon notice that a milestone is ready, the Client shall have **`[7]` business days** to verify functionality against Section 2, `tests/backend` (`pytest`), frontend build checks, and `docs/ONBOARDING-CHECKLIST.md`, and report any defects in writing.
2. **Defect Resolution:** Confirmed defects breaking agreed functionality in Section 2 will be resolved by the Developer at no extra cost within `[5]` business days.
3. **Included UI/Text Adjustments:** Up to **`[2]` rounds** of reasonable copy, label, styling, or pricing/product configuration adjustments within the agreed pages are included before Milestone 3 sign-off.
4. **Out-of-Scope Additions (Change Requests):** Major new features not covered in Section 2 (such as custom third-party ERP sync, native Android/iOS mobile apps, paid external SMS/WhatsApp BSP gateway integration, or new modules added post-sign-off) shall be scoped and priced separately via a written Change Request approved by both Parties before execution.

---

## 5. Intellectual Property Rights, Credentials & Third-Party Costs

1. **Custom Code Ownership Transfer:** Upon receipt of **100% of all cleared payments** under Section 3, all intellectual property rights in the custom source code, UI layouts, database schema migrations, deployment scripts, and project documentation authored specifically for **Karnatik Organics** assign exclusively to the **Client (Karnatik Organics)**. *(Until final payment clears, the Developer retains title to undelivered/unpaid milestone code, while Client retains ownership of all Client-supplied brand marks, packaging artwork, product names, and photography.)*
2. **Open-Source Dependencies:** Underlying open-source frameworks and libraries (such as React, FastAPI, SQLAlchemy, PostgreSQL/MariaDB, Nginx, Tailwind CSS) remain licensed to the Client under their respective open-source licenses (`MIT`, `BSD`, `Apache-2.0`, etc.).
3. **Client Content & Branding:** All trademarks, product labels (`Karnatik Organic Cosmetics`, `Coconut Radiance`, `Lavender Meadow`, `Marine Green`, `French Rose`, `Lemon Fresh`), logos, photographs, and customer records belong solely to the Client.
4. **Credential & Secret Rotation at Handover:** Immediately following deployment handover:
   - The Client shall generate fresh production credentials for `backend/.env` (`SECRET_KEY`, `DATABASE_URL` password), database admin users, and `/admin/settings` accounts (`username`, password, TOTP 2FA).
   - No `SECRET_KEY`, `.env`, customer personal data, or production database dump shall be retained by the Developer after verified handover unless authorized in writing for ongoing support.

---

## 6. Self-Hosted Physical Server & Out-of-Pocket Costs

Consistent with the project requirements:
- **Software Hosting Responsibility:** The software requires **zero paid cloud hosting subscriptions**. The Client bears direct responsibility and any hardware/utility costs for their own physical server/PC, uninterrupted power/UPS, local USB/NAS backup drives, domain name registration (if choosing public access), and ISP broadband connection (including obtaining a non-CGNAT Static IPv4/IPv6 plan if public access is desired, per `docs/SERVER-INSTALLATION.md`).
- **Optional Paid Services:** Any optional paid third-party tools chosen later by the Client (e.g., paid SMTP relay, SMS/WhatsApp Business API, or paid online payment gateway transaction fees) are contracted directly by the Client in the Client's own name and billed directly by those providers, never marked up without written agreement.

---

## 7. Confidentiality & Data Protection

Both Parties agree to keep confidential all non-public business data exchanged under this Agreement, including:
- Internal unit costs (`cost_price_inr`), profit/loss metrics, coupon campaigns, customer lists, mobile numbers, order histories, database credentials, and `SECRET_KEY` / TOTP recovery secrets.
- Customer records are stored using cryptographic protection (`HMAC-SHA512`, `Argon2id`, Fernet encryption) and shall never be exported, sold, or reused by the Developer for any purpose outside Client-authorized support.

---

## 8. Post-Handover Support & Optional Maintenance (AMC)

- **Complimentary Bug-Fix Warranty:** **`[30 / 60]` calendar days** from Final Handover (Milestone 3), covering reproducible defects in originally delivered features under the documented environment (`docs/SERVER-INSTALLATION.md`). Excludes issues caused by unapproved manual edits to server config, hardware failure, accidental database deletion, or ISP/CGNAT network changes.
- **Optional Ongoing Maintenance / Retainer (AMC) *(Strike out if not selected)*:**
  - **Selected?** `[Yes — Optional / No — One-time Delivery Only]`
  - **Monthly / Annual Support Fee:** `INR ₹[MAINTENANCE_FEE]` per `[Month / Year]`
  - **Covered Tasks:** `[e.g., Dependency/security patch updates, backup restore drills, Nginx/Certbot SSL verification, minor UI/catalog assistance]`

---

## 9. Termination & Dispute Resolution

1. **Termination:** Either Party may terminate this Agreement with **`[15]` days' prior written notice** in the event of an uncured material breach (failed payment or failure to deliver agreed scope after `[7]` days' cure notice). Upon termination without Developer fault, Client shall compensate the Developer pro-rata for completed, verified deliverables and receive the corresponding codebase state.
2. **Governing Law & Jurisdiction:** This Agreement is governed by the **laws of India**, and any disputes not resolved amicably through good-faith discussion within `[15]` days shall be subject to the exclusive jurisdiction of the competent courts in **Shivamogga, Karnataka, India** *(or `[Other Agreed City, Karnataka]`)*.

---

## 10. Execution & Milestone Sign-Off

### Signatures

| For **Karnatik Organics (Client)** | For **Service Provider (Developer)** |
|---|---|
| Signature: `___________________________` | Signature: `___________________________` |
| Name: `[Client Authorized Signatory]` | Name: `[Developer Full Name]` |
| Designation: `[Owner / Partner]` | Designation: `[Full-Stack Developer / Consultant]` |
| Date & Place: `[DD/MM/YYYY]`, Shivamogga | Date & Place: `[DD/MM/YYYY]`, `[City]` |

### Payment Receipt & Milestone Clearance Ledger *(For Records Upon Payment)*

| Milestone | Reference / UTR / Bank Txn ID | Amount Paid (`INR ₹`) | Payment Date | Client Initials | Developer Receipt Initials |
|---|---|---|---|---|---|
| Milestone 1 | `[UTR / Ref]` | `₹[AMOUNT_1]` | `[DD/MM/YYYY]` | `______` | `______` |
| Milestone 2 | `[UTR / Ref]` | `₹[AMOUNT_2]` | `[DD/MM/YYYY]` | `______` | `______` |
| Milestone 3 (Final) | `[UTR / Ref]` | `₹[AMOUNT_3]` | `[DD/MM/YYYY]` | `______` | `______` |
