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
| `GET` | `/api/v1/public/store-info` | Public | Safe public store settings (contact info, shipping rules, support hours, hold minutes, feature toggles—excludes admin `ntfy_topic_url` & secrets) |
| `GET` | `/api/v1/public/offers` | Public | Active promoted festival/lucky 10–15% coupons with remaining member slots |
| `GET` | `/api/v1/public/home-banners` | Public | Active, in-schedule homepage banner slides & slider settings (`Cache-Control: public, max-age=60`) |
| `GET` | `/api/v1/public/ticker` | Public | Active, in-schedule scrolling ticker items; auto-hides inactive, expired, or exhausted coupons (`Cache-Control: public, max-age=60`) |
| `GET` | `/api/v1/public/home-videos` | Public | Active, fully converted (`ready`) homepage video row items & settings (`Cache-Control: public, max-age=60`) |
| `POST` | `/api/v1/public/contact` | Public (Rate-limited) | Validates & stores contact inquiry |
| `POST` | `/api/v1/public/newsletter` | Public (Rate-limited) | Subscribes email ONLY if `newsletter_enabled=true` |
| `GET` | `/api/v1/seo/sitemap.xml` | Public | Dynamic XML sitemap (proxied at `/sitemap.xml`) listing public routes (`/refund-policy` included), active categories, active products, and `<image:image>` tags |
| `GET` | `/api/v1/seo/robots.txt` | Public | Crawler directives disallowing `/admin/`, `/api/`, account/cart/checkout routes, and pointing to `/sitemap.xml` |

---

## 3. Storefront Product & Review Endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/categories` | Public | List active categories |
| `GET` | `/api/v1/products` | Public | List active products with `search`, `category`, `discounted`, `min_price`, `max_price`, `in_stock`, `sort` (`price_asc`, `price_desc`, `newest`, `featured`), `featured`, `bestseller`, `page`, `page_size` (sets `X-Total-Count` / `X-Total-Pages` headers) |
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
| `GET` / `POST` / `DELETE` | `/api/v1/account/wishlist` (`/wishlist/{product_id}`) | Customer | Save, list, or remove favorite products in personal wishlist |
| `GET` / `PUT` | `/api/v1/account/payment-preference` | Customer | Manage saved non-sensitive preferred payment mode & UPI VPA |
| `GET` / `POST` | `/api/v1/account/notifications` (`/read-all`) | Customer | Read order confirmation, delivery date, & tracking alerts |
| `GET` | `/api/v1/account/buy-again` | Customer | Active soaps previously ordered by the authenticated customer |
| `POST` / `DELETE` | `/api/v1/checkout/reserve` | Customer | Acquire or release a 10–15 minute exclusive low-stock checkout lock (`409` countdown if held by another shopper) |
| `POST` | `/api/v1/checkout/apply-coupon` | Customer | Validate & preview single-use / member-limited / lucky 10–15% discount coupon |
| `POST` | `/api/v1/checkout/verify-location` | Customer | Validate 6-digit Indian PIN code and Karnataka/India GPS coordinates |
| `POST` | `/api/v1/checkout` | Customer | Atomic DB-transaction checkout: checks stock + holds (`FOR UPDATE`), applies discounts/coupons, stores GPS snapshot, creates order/notifications/CRM schedule, clears cart |
| `GET` | `/api/v1/orders` | Customer | List of customer's own orders with 24h `can_cancel` & lock reasons |
| `GET` | `/api/v1/orders/{order_number}` | Customer (Owner) | Detailed order confirmation & tracking timeline (`Confirmed`, `Packing`, `Near Location`, `Delivered`, `expected_delivery_date`) |
| `POST` | `/api/v1/orders/{order_number}/cancel` | Customer (Owner) | Cancel order within **24 hours** when status is `order_placed` or `order_confirmed`; returns `409` locked error after 24 hours |

---

## 6. Administrator Console Endpoints (`/api/v1/admin/*`)

All routes below enforce `ko_admin_session` (`session_scope = 'admin'`) AND specific RBAC permission checks:

| Method | Path | Permission | Purpose |
|---|---|---|---|
| `POST` | `/api/v1/admin/auth/login` | Public (Rate-limited) | Admin email **or username** + password + optional TOTP login; writes `audit_logs` |
| `PATCH` | `/api/v1/admin/auth/credentials` | Admin | Update own admin `username`, `email`, `display_name`, and/or password (requires current password + TOTP if active) |
| `GET` / `POST` / `PATCH` | `/api/v1/admin/users` (`/{id}`) | `admins.manage` | List, create additional admin/staff accounts (`5–6+` team logins), update usernames/display names/roles/active state, or reset passwords (prevents self-lockout) |
| `GET` / `POST` | `/api/v1/admin/notifications` (`/{id}/read`, `/read-all`) | `notifications.read` | Live order alerts & auto-evaluated 10–25 day CRM reminders |
| `GET` / `PATCH` | `/api/v1/admin/crm/followups` (`/{id}`) | `crm.manage` | List & update 10–25 day two-stage customer reorder follow-ups |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/admin/coupons` (`/{id}`) | `coupons.manage` | Manage festival coupons (single-use, member limits, lucky 10–15% mode) |
| `POST` | `/api/v1/admin/auth/logout` | Admin | Revoke admin session |
| `GET` | `/api/v1/admin/auth/session` | Public | Non-401 SPA admin session check returning `authenticated` + safe admin identity |
| `GET` | `/api/v1/admin/auth/me` | Admin | Admin identity, username, role, permission list |
| `GET` | `/api/v1/admin/dashboard` | `reports.read` | KPI counts, confirmed orders, gross sales, discounts, costs, net **Profit/Loss**, unread notification & CRM counts, low-stock items, sales timeseries |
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
| `PATCH` | `/api/v1/admin/orders/{id}/status` | `orders.update` | Transition delivery status with `expected_delivery_date`, `tracking_stage` (`Packing`, `Near Location`, etc.), `tracking_location`, and customer notification |
| `PATCH` | `/api/v1/admin/orders/{id}/payment` | `orders.update` | Server-side verification of UPI/COD payment status (`paid`, `failed`, `refunded`) |
| `GET` | `/api/v1/admin/reports/sales` | `reports.read` | Daily/weekly/monthly sales, product-wise breakdown, best-sellers |
| `GET` | `/api/v1/admin/reports/export` | `reports.read` (+ `orders.read` / `customers.read` per report) | Stream CSV (`format=csv`) or Excel (`format=xlsx`) report for `report_type=sales\|orders\|customers` |
| `GET` / `PATCH` | `/api/v1/admin/settings` | `settings.manage` | Read/update store settings (address, shipping, COD/UPI toggles, promo strip, newsletter, maps) |
| `PATCH` | `/api/v1/admin/promo-banner` | `coupons.manage` | Quick-publish timed top storefront offer bar (`promo_offer_percent`, `promo_offer_code`, `promo_starts_at`, `promo_ends_at`, text) |
| `GET` / `POST` / `DELETE` | `/api/v1/admin/investments` (`/{id}`) | `investments.manage` | Super-Admin only soap/batch investment ledger & ROI comparison against net sales & stock cost value |
| `POST` | `/api/v1/admin/data-reset` | `data.reset` | Super-Admin guarded `orders_and_logs`, `customers_and_orders`, or `full_factory_wipe` (password + TOTP + typed phrase) |
| `GET` | `/api/v1/admin/orders/delivery-agents` | `orders.update` | List active delivery staff / admin accounts assignable to orders |
| `PATCH` | `/api/v1/admin/orders/{id}/assign-delivery` | `orders.update` | Assign delivery person and optionally auto-issue Customer 6-digit Delivery OTP |
| `POST` | `/api/v1/admin/orders/{id}/generate-delivery-otp` | `delivery.otp_override` | Super-Admin generation/regeneration of Customer 6-digit Delivery OTP |
| `POST` | `/api/v1/admin/orders/{id}/verify-delivery-otp` | `orders.update` | Verify Customer 6-digit Delivery OTP at doorstep (constant-time HMAC-SHA512 check) and mark order `delivered` |
| `GET` | `/api/v1/admin/contact-messages` | `settings.manage` | View customer inquiries submitted via `/contact` |
| `POST` | `/api/v1/admin/auth/totp/setup`, `verify`, `disable` | Admin | Enable, verify, or disable TOTP 2FA for own admin account |
| `GET` | `/api/v1/admin/audit-logs` | `audit.read` | View paginated security & admin audit trail |
| `GET` / `PATCH` | `/api/v1/admin/homepage-settings` | `homepage.manage` | Read/update Homepage Sections visibility switches & slider/ticker/video settings |
| `GET` | `/api/v1/admin/homepage-options` | `homepage.manage` | Live product & coupon dropdown options for ticker and video linking |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/admin/home-banners` (`/{id}`, `/reorder`, `/{id}/toggle`) | `homepage.manage` | Manage homepage banner slides (multipart upload auto-converted to desktop/mobile WebP) |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/admin/ticker` (`/{id}`, `/reorder`, `/{id}/toggle`) | `homepage.manage` | Manage scrolling strip items (`text`, `product`, `offer`, `coupon`) |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/admin/home-videos` (`/{id}`, `/reorder`, `/{id}/toggle`, `/{id}/retry`) | `homepage.manage` | Upload (up to 200 MB) & manage videos with sequential FFmpeg background conversion to WebM/MP4/WebP poster |
| `GET` | `/api/v1/public/active-festival` | Public | Return highest-priority active & in-schedule festival theme (colours, greeting, effect, corner art, banner, offer link) or `null` (cached 60s) |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/admin/festivals` (`/{id}`, `/{id}/toggle`) | `homepage.manage` | Manage 24 seeded + custom festival themes with scheduling, hex colours, effect & corner art presets, and optional WebP banner upload |
| `GET` | `/api/v1/public/pages/menu` & `/api/v1/public/pages/{slug}` | Public | Menu-enabled published custom pages & published snapshot (`404` for drafts, expired coupons auto-hidden in `offer_strip`, cached 60s) |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/admin/pages` (`/{id}`, `/preview`, `/publish`, `/unpublish`, `/duplicate`, `/media/image`) | `homepage.manage` | Elementor-style Page Builder CRUD with 9 safe JSON block types, draft/publish isolation, and WebP image upload |
| `PATCH` | `/api/v1/account/profile` | Customer | Update `full_name`, `mobile_number`, and optional unique `username` (usable for login) |
| `GET` / `PUT` | `/api/v1/public/spin-wheel`, `/api/v1/admin/spin-wheel` | Public / `coupons.manage` | Lucky spin wheel config (4–15 slices, on/off, spins per customer, server-side draw) |
| `POST` | `/api/v1/payments/razorpay/create-order` | Customer | Idempotent Razorpay order creation (returns `503` when keys are unconfigured unless `ALLOW_MOCK_PAYMENTS=true` in local dev) |
| `POST` | `/api/v1/payments/razorpay/verify` | Customer | Constant-time HMAC-SHA256 payment verification with double-pay protection |
| `POST` | `/api/v1/payments/razorpay/mock-signature` | Customer | Dev/test-only mock signature helper (`403` by default unless `ALLOW_MOCK_PAYMENTS=true` outside production and Vercel) |
| `POST` | `/api/v1/payments/razorpay/webhook` | Webhook (`X-Razorpay-Signature`) | Verified `payment.captured`, `payment.failed`, and `refund.processed` webhook |
| `POST` | `/api/v1/admin/orders/{id}/refund` | `orders.update` | Idempotent Razorpay / mock refund marking `payment_status='refunded'` |
| `POST` | `/api/v1/admin/orders/{id}/shiprocket/create` | `orders.update` | Create Shiprocket shipment (safe mock mode when keys blank) |
| `POST` | `/api/v1/admin/orders/{id}/shiprocket/awb` | `orders.update` | Assign courier AWB code & tracking link |
| `GET` | `/api/v1/orders/{order_number}/shiprocket/track` | Owning Customer / Admin | Fetch Shiprocket tracking status (`403` for non-owners) |
| `POST` | `/api/v1/admin/orders/{id}/shiprocket/cancel` | `orders.update` | Cancel Shiprocket shipment |
| `POST` | `/api/v1/shipping/shiprocket/webhook` | Webhook (`x-api-key`) | Token-verified Shiprocket tracking update webhook |
| `POST` / `DELETE` | `/api/v1/admin/settings/branding/{logo,favicon,og-image}` | `super_admin` only | Upload/restore/remove branding logo, independent favicon, and OG image (`403` for non-super-admins) |
| `GET` | `/api/v1/public/ingredients` | Public | List active admin-managed Ingredient highlights displayed on `/ingredients` |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/admin/ingredients` (`/{id}`) | `content.manage` | Full CRUD for `/ingredients` highlight cards (order, active toggle, optional product link) |
| `GET` / `PATCH` | `/api/v1/admin/content/product-ingredients` (`/{product_id}`) | `content.manage` | List and edit ingredients, benefits, weight, and placeholder flag on existing products |
| `GET` / `PATCH` | `/api/v1/admin/our-story` | `content.manage` | Read/update editable main Our Story content displayed on `/about` |
| `GET` | `/api/v1/public/story-sections` | Public | List active multi-section Our Story blocks displayed on `/about` |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/admin/story-sections` (`/{section_id}`) | `content.manage` | Full CRUD for additional Our Story sections on `/about` |
| `GET` / `PATCH` | `/api/v1/admin/backups/settings` | `super_admin` only | Read/update monthly automated backup schedule, recipient email, and retention count |
| `GET` / `DELETE` | `/api/v1/admin/backups` (`/{backup_id}`) | `super_admin` only | List backup history / delete backup archive and record |
| `POST` | `/api/v1/admin/backups/run` | `super_admin` only | Trigger manual compressed DB backup (`5 / 15 min` rate limit, optional SMTP attachment) |
| `GET` | `/api/v1/admin/backups/{backup_id}/download` | `super_admin` only | Download backup archive (`no-store`, `nosniff`, `attachment`, path-traversal guarded) |
