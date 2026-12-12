# REST API Specification — Karnatik Organics

**Base Prefix:** `/api/v1`  
**Content-Type:** `application/json` (except `multipart/form-data` for admin image uploads and `text/csv` / `.xlsx` exports)

---

## 1. Global API Conventions

- **CSRF Protection:** All `POST`, `PUT`, `PATCH`, `DELETE` endpoints (except initial login/register/forgot-password/reset-password/contact/newsletter or gated via CSRF cookie + Origin verification—actually we issue `GET /api/v1/auth/csrf` or set `ko_csrf_token` so even login/register can carry CSRF + Origin protection cleanly!).
- **Error Envelope:** Standardized sanitized JSON error format without stack traces or internal SQL details:
  ```json
  {
    "error": {
      "code": "validation_error",
      "message": "Human-readable message",
      "details": []
    }
  }
  ```
- **Data Isolation:** Customer endpoints derive `user_id` strictly from the validated `ko_customer_session` cookie—never from request bodies or unchecked URL IDs.

---

## 2. Public & SEO Endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/health` | Public | Returns service & DB liveness (`{"status": "ok"}`, no sensitive info) |
| `GET` | `/api/v1/auth/csrf` | Public | Issues/refreshes `ko_csrf_token` cookie |
| `GET` | `/api/v1/public/store-info` | Public | Safe public store settings (contact info, shipping rules, feature toggles—excludes secrets) |
| `POST` | `/api/v1/public/contact` | Public (Rate-limited) | Validates & stores contact inquiry |
| `POST` | `/api/v1/public/newsletter` | Public (Rate-limited) | Subscribes email ONLY if `newsletter_enabled=true` |
| `GET` | `/api/v1/seo/sitemap.xml` | Public | Dynamic XML sitemap (proxied at `/sitemap.xml`) listing public routes, active categories, active products, and `<image:image>` tags |
| `GET` | `/api/v1/seo/robots.txt` | Public | Crawler directives disallowing `/admin/`, `/api/`, account/cart/checkout routes, and pointing to `/sitemap.xml` |

---

## 3. Storefront Product & Review Endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/categories` | Public | List active categories |
| `GET` | `/api/v1/products` | Public | List active products with `search`, `category`, `min_price`, `max_price`, `in_stock`, `sort` (`price_asc`, `price_desc`, `newest`, `featured`), `featured`, `bestseller`, `page`, `page_size` (sets `X-Total-Count` / `X-Total-Pages` headers) |
| `GET` | `/api/v1/products/{slug}` | Public | Full product details, image gallery, stock status, verified ingredients/benefits, average rating & approved reviews |
| `POST` | `/api/v1/products/{slug}/reviews` | Customer | Create/update review for product (validated 1–5 rating + text) |

---

## 4. Customer Authentication Endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `POST` | `/api/v1/auth/register` | Public (Rate-limited) | Register customer (name, email, mobile, password, confirm_password, terms_accepted) |
| `POST` | `/api/v1/auth/login` | Public (Rate-limited) | Authenticate customer, set `ko_customer_session` cookie |
| `POST` | `/api/v1/auth/logout` | Customer | Revoke current customer session & clear cookie |
| `GET` | `/api/v1/auth/session` | Public | Non-401 SPA bootstrap session status returning authenticated flag + safe user profile |
| `GET` | `/api/v1/auth/me` | Customer | Return current safe customer profile (never password hash) |
| `POST` | `/api/v1/auth/forgot-password` | Public (Rate-limited) | Generate 15-min hashed token; uniform non-enumerating response |
| `POST` | `/api/v1/auth/reset-password` | Public (Rate-limited) | Verify token + set new strong password + revoke existing sessions |
| `POST` | `/api/v1/auth/change-password` | Customer | Verify current password + update password + revoke other sessions |

---

## 5. Customer Account, Cart, Checkout & Order Endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/account/profile` | Customer | Fetch customer profile details |
| `PATCH` | `/api/v1/account/profile` | Customer | Update permitted fields (`full_name`, `mobile_number`) |
| `GET` | `/api/v1/account/addresses` | Customer | List customer's own saved addresses |
| `POST` | `/api/v1/account/addresses` | Customer | Add saved delivery address |
| `PATCH` | `/api/v1/account/addresses/{id}` | Customer (Owner) | Update own address |
| `DELETE` | `/api/v1/account/addresses/{id}` | Customer (Owner) | Delete own address |
| `GET` | `/api/v1/cart` | Customer | Retrieve cart items with live prices, stock caps, shipping & total |
| `POST` | `/api/v1/cart/items` | Customer | Add or increment product quantity (validated against stock) |
| `PATCH` | `/api/v1/cart/items/{product_id}` | Customer | Update exact quantity (0 removes item) |
| `DELETE` | `/api/v1/cart/items/{product_id}` | Customer | Remove line item |
| `POST` | `/api/v1/cart/sync` | Customer | Merge guest cart items safely on login, clamping to available stock |
| `POST` | `/api/v1/checkout` | Customer | Atomic DB-transaction checkout: validates stock (`FOR UPDATE`), computes totals, creates order/payment/history, clears cart |
| `GET` | `/api/v1/orders` | Customer | Paginated list of customer's own orders |
| `GET` | `/api/v1/orders/{order_number}` | Customer (Owner) | Detailed order confirmation & tracking history (404/403 if not owned by caller) |
| `POST` | `/api/v1/orders/{order_number}/cancel` | Customer (Owner) | Cancel order if status is `order_placed` or `order_confirmed`; restores stock atomically |

---

## 6. Administrator Console Endpoints (`/api/v1/admin/*`)

All routes below enforce `ko_admin_session` (`session_scope = 'admin'`) AND specific RBAC permission checks:

| Method | Path | Permission | Purpose |
|---|---|---|---|
| `POST` | `/api/v1/admin/auth/login` | Public (Rate-limited) | Admin email + password + optional TOTP login; writes `audit_logs` |
| `POST` | `/api/v1/admin/auth/logout` | Admin | Revoke admin session |
| `GET` | `/api/v1/admin/auth/session` | Public | Non-401 SPA admin session check returning `authenticated` + safe admin identity |
| `GET` | `/api/v1/admin/auth/me` | Admin | Admin identity, role, permission list |
| `GET` | `/api/v1/admin/dashboard` | `reports.read` | KPI counts, revenue totals, order breakdown, low-stock items, sales timeseries |
| `GET` | `/api/v1/admin/customers` | `customers.read` | List/search customers (ID, name, email, mobile, status, reg date, order count—**never passwords/hashes/tokens**) |
| `GET` | `/api/v1/admin/customers/{id}` | `customers.read` | Customer profile + order history (strictly sanitized) |
| `PATCH` | `/api/v1/admin/customers/{id}/status` | `customers.manage` | Activate/suspend customer account + revoke sessions on suspend + audit log |
| `GET` | `/api/v1/admin/products` | `products.read` | List all products (active + inactive) with stock |
| `POST` | `/api/v1/admin/products` | `products.write` | Create product + initial inventory record |
| `PATCH` | `/api/v1/admin/products/{id}` | `products.write` | Update product details, pricing, ingredients, active flag |
| `DELETE` | `/api/v1/admin/products/{id}` | `products.write` | Delete product (blocked if referenced by orders—instructs admin to deactivate instead, or safe soft-archive) |
| `POST` | `/api/v1/admin/products/{id}/images` | `products.write` | Upload & sanitize product image (JPG/PNG/WebP validated via Pillow) |
| `DELETE` | `/api/v1/admin/products/{id}/images/{img_id}` | `products.write` | Delete product image & remove local file |
| `PATCH` | `/api/v1/admin/products/{id}/images/reorder` | `products.write` | Set primary image & display ordering |
| `GET` | `/api/v1/admin/reviews` | `products.read` | List customer product reviews for moderation |
| `PATCH` | `/api/v1/admin/reviews/{id}` | `products.write` | Approve or hide customer product review with audit log |
| `GET` | `/api/v1/admin/categories` / `POST` | `products.read` / `products.write` | List or create product categories |
| `GET` | `/api/v1/admin/inventory` | `inventory.read` | List stock levels, low-stock & out-of-stock alerts |
| `GET` | `/api/v1/admin/inventory/transactions` | `inventory.read` | Recent immutable inventory movement ledger |
| `POST` | `/api/v1/admin/inventory/{product_id}/adjust` | `inventory.adjust` | Atomic stock adjustment with reason + transaction log + audit log |
| `GET` | `/api/v1/admin/orders` | `orders.read` | Filterable list of all customer orders |
| `GET` | `/api/v1/admin/orders/{id}` | `orders.read` | Full order details, payment record, status history |
| `PATCH` | `/api/v1/admin/orders/{id}/status` | `orders.update` | Transition delivery status (`order_confirmed`..`delivered` / `cancelled`, restoring stock on cancel) |
| `PATCH` | `/api/v1/admin/orders/{id}/payment` | `orders.update` | Server-side verification of UPI/COD payment status (`paid`, `failed`, `refunded`) |
| `GET` | `/api/v1/admin/reports/sales` | `reports.read` | Daily/weekly/monthly sales, product-wise breakdown, best-sellers |
| `GET` | `/api/v1/admin/reports/export` | `reports.read` (+ `orders.read` / `customers.read` per report) | Stream CSV (`format=csv`) or Excel (`format=xlsx`) report for `report_type=sales\|orders\|customers` |
| `GET` / `PATCH` | `/api/v1/admin/settings` | `settings.manage` | Read/update store settings (address, shipping, COD/UPI toggles, newsletter, maps) |
| `GET` | `/api/v1/admin/contact-messages` | `settings.manage` | View customer inquiries submitted via `/contact` |
| `POST` | `/api/v1/admin/auth/totp/setup`, `verify`, `disable` | Admin | Enable, verify, or disable TOTP 2FA for own admin account |
| `GET` | `/api/v1/admin/audit-logs` | `audit.read` | View paginated security & admin audit trail |
