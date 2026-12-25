# System Architecture & Self-Hosted Infrastructure — Karnatik Organics

**Document Version:** 1.1  
**Date:** 2026-12-12

---

## 1. High-Level Architecture Overview

Karnatik Organics uses a **3-tier modular monolith** architecture hosted entirely on a single business-owned physical computer or server:

1. **Presentation & Edge Tier (Nginx + React Static Bundle):**
   - Nginx binds to TCP `80` (HTTP redirect or LAN HTTP) and `443` (HTTPS TLS), with gzip compression enabled.
   - Serves the compiled React TypeScript bundle (`/opt/karnatik-organics/frontend/dist`), cached `.webp`/`.jpg`/`.png` public assets (`/images/`), and safe uploaded product images (`/opt/karnatik-organics/storage/products`) with strict security headers.
   - Proxies `/api/*`, `/sitemap.xml`, and `/robots.txt` via the `karnatik_api_pool` (`least_conn` + `keepalive`) upstream pool to FastAPI bound strictly to `127.0.0.1:8000` (forwarding `X-Real-IP`, `X-Forwarded-For`, and `X-Forwarded-Proto`), with `Permissions-Policy: geolocation=(self)` for checkout GPS verification.
2. **Application Tier (FastAPI + Uvicorn/Gunicorn):**
   - Stateless HTTP request workers backed by persistent MySQL/MariaDB or PostgreSQL state (sessions, carts, inventory, 10–15 min reservation holds, coupons, CRM follow-ups, notifications, orders, audit logs).
   - Enforces authentication via HMAC-SHA512 `email_hash`/`username_hash` + HMAC-SHA512+Argon2id `password_hash`, Fernet PII encryption at rest (`ProtectedText`/`ProtectedJSON`), RBAC, CSRF checks, anti-spoofed rate limiting (`X-Real-IP` / rightmost `X-Forwarded-For`), input validation, Pillow upload sanitization, and atomic database transactions.
3. **Data & Storage Tier (Local MySQL/PostgreSQL + Local Filesystem):**
   - Database listens **only on `127.0.0.1`** (`3306` or `5432` — never `0.0.0.0`, never exposed through router or firewall).
   - Local storage directory sits **outside** web/code execution paths.
   - Automated daily backup script dumps PostgreSQL (`pg_dump -Fc`) or MySQL (`mysqldump`) and archives `storage/` to local backup disk + optional attached USB/NAS drive.

---

## 2. System & Network Topology Diagram (Mermaid)

```mermaid
flowchart LR
    subgraph PublicOrLAN["Customer & Admin Browsers (Public Internet or Business LAN)"]
        Cust["Customer Browser"]
        Adm["Admin Browser"]
    end

    subgraph NetworkEdge["Business Router / Gateway"]
        Router["ISP Router / Firewall<br/>Port Forward 80 & 443 Only<br/>(Port 5432 & 8000 Blocked)"]
    end

    subgraph PhysicalServer["Business Physical Server (Ubuntu Server / Local Host)"]
        UFW["OS Firewall (UFW)<br/>Allow 80, 443, Hardened SSH"]
        Nginx["Nginx Reverse Proxy & Static Server<br/>TLS Termination + Gzip + Security Headers"]
        StaticFE["React Production Build<br/>(/opt/karnatik-organics/frontend/dist)"]
        MediaDir["Local Image Storage<br/>(/opt/karnatik-organics/storage/products)"]
        FastAPI["FastAPI Application Server<br/>127.0.0.1:8000 (Internal Only)"]
        DB["MySQL / MariaDB (3306) or PostgreSQL (5432)<br/>127.0.0.1 Only"]
        Backup["Cron Backup Scripts<br/>pg_dump/mysqldump + tar -> Local/USB Backup"]
    end

    Cust -->|"HTTPS (443) or LAN HTTP"| Router
    Adm -->|"HTTPS (443) + Separate Auth"| Router
    Router --> UFW --> Nginx
    Nginx -->|"Static Assets"| StaticFE
    Nginx -->|"GET /media/products/* (nosniff)"| MediaDir
    Nginx -->|"Proxy /api/* -> 127.0.0.1:8000"| FastAPI
    FastAPI -->|"Local TCP 127.0.0.1"| DB
    FastAPI -->|"Validated Image Writes"| MediaDir
    DB --> Backup
    MediaDir --> Backup
```

---

## 3. Core Business & Security Workflows (Mermaid)

### 3.1 Customer Registration, Login & Password Reset Flow

```mermaid
sequenceDiagram
    autonumber
    actor C as Customer Browser
    participant N as Nginx
    participant API as FastAPI Auth Service
    participant DB as MySQL / PostgreSQL
    participant Mail as Optional SMTP

    C->>N: POST /api/v1/auth/register (Name, Email, Mobile, Password, T&C)
    N->>API: Forward over localhost + Origin check
    API->>API: Validate strength + HMAC-SHA512+Argon2id password + HMAC-SHA512 email_hash + Fernet PII encrypt
    API->>DB: INSERT users + customer_profiles (UNIQUE email_hash)
    DB-->>API: User created (role=customer)
    API-->>C: 201 Created (Safe user summary, no password hash)

    C->>N: POST /api/v1/auth/login (Email, Password, RememberMe)
    API->>DB: Lookup email_hash (HMAC-SHA512) & verify HMAC-SHA512+Argon2id hash
    API->>DB: INSERT user_sessions (SHA-512 token hash, scope=customer, expiry)
    API-->>C: 200 OK + Set-Cookie ko_customer_session (HttpOnly, SameSite=Lax) + ko_csrf_token

    Note over C,Mail: Forgot Password Flow (Non-Enumerating)
    C->>API: POST /api/v1/auth/forgot-password (Email)
    API->>DB: If active customer exists, store SHA-512(token) with 15m expiry
    API->>Mail: Send reset link (if SMTP configured)
    API-->>C: 200 OK ("If account exists, instructions have been processed")
```

### 3.2 End-to-End Checkout & Transactional Stock Reservation

```mermaid
flowchart TD
    A["Customer clicks Place Order on /checkout"] --> B["Frontend sends POST /api/v1/checkout<br/>with X-CSRF-Token + ko_customer_session"]
    B --> C{"Session Valid &<br/>CSRF Verified?"}
    C -- No --> D["401 / 403 Unauthorized"]
    C -- Yes --> E["Begin PostgreSQL Transaction"]
    E --> F["Lock Cart Items & Sort Product IDs"]
    F --> G["SELECT ... FROM inventory WHERE product_id IN (...) FOR UPDATE"]
    G --> H{"All Products Active &<br/>available_quantity >= qty?"}
    H -- No --> I["ROLLBACK Transaction -> 409 Conflict<br/>Return exact insufficient stock details"]
    H -- Yes --> J["Recalculate Line Totals, Shipping & Grand Total<br/>from Server DB Prices & Store Settings"]
    J --> K["Decrement inventory.available_quantity<br/>Insert inventory_transactions (order_placed)"]
    K --> L["Create orders, order_items, payments,<br/>order_status_history (order_placed)"]
    L --> M["Clear customer cart_items"]
    M --> N["COMMIT Transaction"]
    N --> O["201 Created -> Redirect to /order-confirmation/:orderNumber"]
```

### 3.3 Order Lifecycle & Cancellation State Machine

```mermaid
stateDiagram-v2
    [*] --> order_placed: Checkout Committed
    order_placed --> order_confirmed: Admin Confirms Order
    order_placed --> cancelled: Customer or Admin Cancels (Restores Stock)
    order_confirmed --> processing: Admin Starts Packing
    order_confirmed --> cancelled: Customer or Admin Cancels (Restores Stock)
    processing --> shipped: Admin Dispatches Shipment
    processing --> cancelled: Admin Cancels Only (Restores Stock)
    shipped --> out_for_delivery: Out for Local/Courier Delivery
    out_for_delivery --> delivered: Customer Receives Order (COD marked Paid if applicable)
    delivered --> [*]
    cancelled --> [*]
```

### 3.4 Admin Console Operations & Audit Flow

```mermaid
sequenceDiagram
    autonumber
    actor A as Admin / Staff
    participant API as FastAPI /api/v1/admin/*
    participant RBAC as RBAC Guard & CSRF Check
    participant DB as PostgreSQL

    A->>API: POST /api/v1/admin/auth/login (Email, Password, [TOTP])
    API->>DB: Verify admin_users + Argon2id + role + optional TOTP
    API->>DB: Write audit_logs (admin_login_success) + create admin session
    API-->>A: Set-Cookie ko_admin_session (HttpOnly, SameSite=Strict)

    A->>API: PATCH /api/v1/admin/orders/{id}/status (new_status, note)
    API->>RBAC: Verify admin session + permission("orders.update") + CSRF
    RBAC-->>API: Authorized
    API->>DB: BEGIN TX -> Validate state transition -> Update order -> Append order_status_history -> Append audit_logs
    DB-->>API: COMMIT
    API-->>A: 200 OK Updated Order + History
```

---

## 4. Physical Self-Hosting & Public Access Realities

A local computer running on a home or shop broadband connection is **not automatically reachable from the public internet**. Our deployment design accounts explicitly for both operating modes:

### Mode A: Local Business Network Only (Zero Internet Exposure)
- Works immediately out-of-the-box without a domain name, public IP, or router changes.
- Devices on the shop/office Wi-Fi or LAN connect via `http://<server-lan-ip>` or mDNS (`http://karnatik-server.local`).
- Admin manages products, takes walk-in/phone orders, tracks inventory, and tests all features safely inside the private LAN.

### Mode B: Public Internet Access from the Physical Server
To allow outside customers worldwide to visit `https://karnatikorganics.in` (example domain), the business must verify and configure:
1. **ISP Public IP vs CGNAT Check:**
   - Many Indian residential fiber plans (JioFiber, Airtel Xstream, ACT) place customers behind **Carrier-Grade NAT (CGNAT)**, meaning the router's WAN IP (`100.64.x.x` or private) does not match a public IP (`curl ifconfig.me`). Under CGNAT, standard router port forwarding **will not work** for IPv4.
   - Solutions without paid cloud VMs: request a **public static IPv4** (or non-CGNAT dynamic IPv4) from the ISP, OR use native **IPv6** if supported by ISP + clients.
2. **Domain & DNS / DDNS:**
   - Register a domain and point its `A` (and/or `AAAA`) DNS record to the business's public IP.
   - If the ISP assigns a dynamic public IPv4, configure a lightweight **DDNS updater** (`ddclient` or ISP/registrar script) on the physical server/router.
3. **Router Port Forwarding & Isolation:**
   - Assign a static DHCP reservation (fixed LAN IP) to the physical server.
   - Forward **ONLY TCP `80` and TCP `443`** from the router to the server's LAN IP.
   - **NEVER** forward TCP `5432` (PostgreSQL) or `8000` (FastAPI) or `22` (SSH, unless explicitly restricted by allowlist/VPN).
4. **HTTPS Certificates:**
   - Use **Let's Encrypt Certbot** (`certbot --nginx`, completely free) once domain + port `80`/`443` reach the server, with automatic systemd renewal timer.
5. **Remote Administration Security:**
   - Disable SSH password login (`PasswordAuthentication no`), disable root SSH login (`PermitRootLogin no`), enable Ed25519 SSH keys + `fail2ban`, and restrict SSH access to LAN or WireGuard VPN running on the router/server.
