# Database Schema Specification — Karnatik Organics

**Database Engines Supported:** MySQL 8+ / MariaDB 10.6+ (local `127.0.0.1:3306`) or PostgreSQL 16+ (local `127.0.0.1:5432`)  
**ORM & Migrations:** SQLAlchemy 2.0 + Alembic (PyMySQL / Psycopg3 drivers via `DATABASE_URL`)

---

## 1. Entity-Relationship Overview (Mermaid)

```mermaid
erDiagram
    users ||--o| customer_profiles : has
    users ||--o| admin_users : has
    admin_users }o--|| roles : assigned
    roles ||--o{ role_permissions : grants
    permissions ||--o{ role_permissions : included_in
    users ||--o{ user_sessions : owns
    users ||--o{ password_reset_tokens : requests
    users ||--o{ addresses : saves
    users ||--o| carts : owns
    users ||--o{ orders : places
    users ||--o{ reviews : writes
    users ||--o{ audit_logs : performs

    categories ||--o{ products : contains
    products ||--o{ product_images : has
    products ||--|| inventory : tracked_by
    products ||--o{ inventory_transactions : logs
    products ||--o{ cart_items : in
    products ||--o{ order_items : ordered_as
    products ||--o{ reviews : receives

    carts ||--o{ cart_items : contains
    orders ||--o{ order_items : contains
    orders ||--o{ payments : paid_via
    orders ||--o{ order_status_history : tracks
```

---

## 2. Normalized Table Definitions

All primary keys use `UUID` (generated cleanly via `uuid.uuid4` / PostgreSQL `gen_random_uuid()`) unless sequential display/audit integer is appropriate. Every table carries explicit `NOT NULL`, `FOREIGN KEY`, `UNIQUE`, and `CHECK` constraints plus `created_at` / `updated_at` (`TIMESTAMP WITH TIME ZONE`).

### 2.1 Identity, RBAC & Sessions

*(Note: After Alembic migrations `0003_sha512_crm_coupons` and `0004_invest_otp_offer`, sensitive identity, PII, and active Delivery OTP fields use `ProtectedText` — encrypted at rest with Fernet AES-128-CBC + HMAC-SHA256 (`enc:v1:...`) — while searchable login credentials, OTP verification digests, and tokens use 128-character `HMAC-SHA512` / `SHA-512` digests. Standalone phpMyAdmin DDL lives in [deploy/sql/karnatik_organics_mysql.sql](../deploy/sql/karnatik_organics_mysql.sql).)*

1. **`users`**
   - `id` `UUID PK`
   - `email` `TEXT NOT NULL` (Fernet `enc:v1:...` ciphertext at rest)
   - `email_hash` `VARCHAR(128) NOT NULL UNIQUE` (`HMAC-SHA512` blind-index lookup digest of normalized lowercase email, indexed `ix_users_email_hash`)
   - `password_hash` `VARCHAR(255) NOT NULL` (`HMAC-SHA512` + Argon2id hash; **never** serialized in any API schema)
   - `user_type` `VARCHAR(20) NOT NULL CHECK (user_type IN ('customer', 'admin'))`
   - `is_active` `BOOLEAN NOT NULL DEFAULT TRUE`
   - `created_at`, `updated_at` `TIMESTAMPTZ NOT NULL`

2. **`customer_profiles`**
   - `id` `UUID PK`
   - `user_id` `UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE`
   - `full_name` `TEXT NOT NULL` (Fernet encrypted at rest)
   - `mobile_number` `TEXT NOT NULL` (Fernet encrypted at rest)
   - `mobile_hash` `VARCHAR(128) NULL` (`HMAC-SHA512` indexed lookup digest `ix_customer_profiles_mobile_hash`)
   - `terms_accepted_at` `TIMESTAMPTZ NOT NULL`
   - `created_at`, `updated_at` `TIMESTAMPTZ NOT NULL`

3. **`roles`**
   - `id` `UUID PK`
   - `name` `VARCHAR(50) NOT NULL UNIQUE` (`super_admin`, `store_manager`, `order_staff`)
   - `description` `VARCHAR(255) NOT NULL`

4. **`permissions`**
   - `id` `UUID PK`
   - `code` `VARCHAR(80) NOT NULL UNIQUE` (`products.read`, `products.write`, `orders.read`, `orders.update`, `customers.read`, `customers.manage`, `inventory.read`, `inventory.adjust`, `reports.read`, `settings.manage`, `audit.read`, `admins.manage`, `coupons.manage`, `crm.manage`, `notifications.read`, `investments.manage`, `data.reset`, `delivery.otp_override` — with `reports.read`, `investments.manage`, `data.reset`, `delivery.otp_override`, `admins.manage`, `settings.manage`, `audit.read`, and `customers.manage` restricted exclusively to `super_admin`)
   - `description` `VARCHAR(255) NOT NULL`

5. **`role_permissions`**
   - `role_id` `UUID NOT NULL REFERENCES roles(id) ON DELETE CASCADE`
   - `permission_id` `UUID NOT NULL REFERENCES permissions(id) ON DELETE CASCADE`
   - `PK (role_id, permission_id)`

6. **`admin_users`**
   - `id` `UUID PK`
   - `user_id` `UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE`
   - `role_id` `UUID NOT NULL REFERENCES roles(id) ON DELETE RESTRICT`
   - `display_name` `VARCHAR(120) NOT NULL`
   - `username` `TEXT NULL` (Fernet encrypted at rest; optional short username alongside email)
   - `username_hash` `VARCHAR(128) NULL UNIQUE` (`HMAC-SHA512` indexed digest `ix_admin_users_username_hash`)
   - `totp_secret_encrypted` `VARCHAR(255) NULL` (server-side symmetric key encrypted if MFA enabled; never returned in APIs)
   - `totp_enabled` `BOOLEAN NOT NULL DEFAULT FALSE`
   - `last_login_at` `TIMESTAMPTZ NULL`
   - `created_at`, `updated_at` `TIMESTAMPTZ NOT NULL`

7. **`user_sessions`**
   - `id` `UUID PK`
   - `user_id` `UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`
   - `token_hash` `VARCHAR(128) NOT NULL UNIQUE` (`SHA-512` hex digest of cookie secret)
   - `session_scope` `VARCHAR(20) NOT NULL CHECK (session_scope IN ('customer', 'admin'))`
   - `remember_me` `BOOLEAN NOT NULL DEFAULT FALSE`
   - `ip_address` `VARCHAR(45) NULL`
   - `user_agent` `VARCHAR(512) NULL`
   - `expires_at` `TIMESTAMPTZ NOT NULL` (indexed)
   - `revoked_at` `TIMESTAMPTZ NULL`
   - `created_at` `TIMESTAMPTZ NOT NULL`

8. **`password_reset_tokens`**
   - `id` `UUID PK`
   - `user_id` `UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`
   - `token_hash` `VARCHAR(128) NOT NULL UNIQUE` (`SHA-512` hex digest)
   - `expires_at` `TIMESTAMPTZ NOT NULL`
   - `used_at` `TIMESTAMPTZ NULL`
   - `created_at` `TIMESTAMPTZ NOT NULL`

### 2.2 Product Catalogue & Inventory

9. **`categories`**
   - `id` `UUID PK`
   - `name` `VARCHAR(100) NOT NULL UNIQUE`
   - `slug` `VARCHAR(120) NOT NULL UNIQUE`
   - `description` `TEXT NULL`
   - `is_active` `BOOLEAN NOT NULL DEFAULT TRUE`
   - `created_at`, `updated_at` `TIMESTAMPTZ NOT NULL`

10. **`products`**
    - `id` `UUID PK`
    - `category_id` `UUID NOT NULL REFERENCES categories(id) ON DELETE RESTRICT`
    - `sku` `VARCHAR(60) NOT NULL UNIQUE`
    - `name` `VARCHAR(150) NOT NULL`
    - `slug` `VARCHAR(180) NOT NULL UNIQUE` (indexed)
    - `short_description` `VARCHAR(320) NOT NULL`
    - `description` `TEXT NOT NULL`
    - `price_inr` `NUMERIC(10, 2) NOT NULL CHECK (price_inr >= 0)`
    - `discount_percent` `NUMERIC(5, 2) NOT NULL DEFAULT 0.00 CHECK (discount_percent BETWEEN 0 AND 90)`
    - `cost_price_inr` `NUMERIC(10, 2) NOT NULL DEFAULT 0.00 CHECK (cost_price_inr >= 0)` (admin-only for P&L profit/loss)
    - `weight_grams` `INTEGER NOT NULL CHECK (weight_grams > 0)`
    - `ingredients` `TEXT NOT NULL`
    - `benefits` `TEXT NOT NULL`
    - `usage_instructions` `TEXT NOT NULL`
    - `storage_instructions` `TEXT NOT NULL`
    - `is_featured` `BOOLEAN NOT NULL DEFAULT FALSE`
    - `is_bestseller` `BOOLEAN NOT NULL DEFAULT FALSE`
    - `is_active` `BOOLEAN NOT NULL DEFAULT TRUE` (indexed)
    - `is_placeholder_data` `BOOLEAN NOT NULL DEFAULT TRUE` (explicit flag so Admin/UI clearly knows whether verified business copy has been entered)
    - `created_at`, `updated_at` `TIMESTAMPTZ NOT NULL`

11. **`product_images`**
    - `id` `UUID PK`
    - `product_id` `UUID NOT NULL REFERENCES products(id) ON DELETE CASCADE` (indexed)
    - `file_path` `VARCHAR(255) NOT NULL` (relative path under safe local media store or clearly tagged sample SVG)
    - `alt_text` `VARCHAR(255) NOT NULL`
    - `display_order` `INTEGER NOT NULL DEFAULT 0`
    - `is_primary` `BOOLEAN NOT NULL DEFAULT FALSE`
    - `created_at` `TIMESTAMPTZ NOT NULL`

12. **`inventory`**
    - `id` `UUID PK`
    - `product_id` `UUID NOT NULL UNIQUE REFERENCES products(id) ON DELETE CASCADE`
    - `available_quantity` `INTEGER NOT NULL DEFAULT 0 CHECK (available_quantity >= 0)`
    - `low_stock_threshold` `INTEGER NOT NULL DEFAULT 5 CHECK (low_stock_threshold >= 0)`
    - `updated_at` `TIMESTAMPTZ NOT NULL`

13. **`inventory_transactions`**
    - `id` `UUID PK`
    - `product_id` `UUID NOT NULL REFERENCES products(id) ON DELETE CASCADE` (indexed)
    - `quantity_delta` `INTEGER NOT NULL` (negative for order deductions, positive for restocks/cancellations)
    - `quantity_after` `INTEGER NOT NULL CHECK (quantity_after >= 0)`
    - `reason` `VARCHAR(50) NOT NULL` (`initial_seed`, `restock`, `manual_adjustment`, `order_placed`, `order_cancelled`, `damage_writeoff`)
    - `reference_order_id` `UUID NULL REFERENCES orders(id) ON DELETE SET NULL`
    - `performed_by_user_id` `UUID NULL REFERENCES users(id) ON DELETE SET NULL`
    - `note` `VARCHAR(255) NULL`
    - `created_at` `TIMESTAMPTZ NOT NULL`

### 2.3 Cart, Addresses, Orders & Payments

14. **`addresses`**
    - `id` `UUID PK`
    - `user_id` `UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE` (indexed)
    - `recipient_name` `TEXT NOT NULL` (Fernet encrypted at rest)
    - `mobile_number` `TEXT NOT NULL` (Fernet encrypted at rest)
    - `address_line1` `TEXT NOT NULL` (Fernet encrypted at rest)
    - `address_line2` `TEXT NULL` (Fernet encrypted at rest)
    - `landmark` `TEXT NULL` (Fernet encrypted at rest)
    - `city` `VARCHAR(100) NOT NULL`
    - `state` `VARCHAR(100) NOT NULL DEFAULT 'Karnataka'`
    - `postal_code` `VARCHAR(10) NOT NULL`
    - `is_default` `BOOLEAN NOT NULL DEFAULT FALSE`
    - `created_at`, `updated_at` `TIMESTAMPTZ NOT NULL`

15. **`carts`**
    - `id` `UUID PK`
    - `user_id` `UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE`
    - `created_at`, `updated_at` `TIMESTAMPTZ NOT NULL`

16. **`cart_items`**
    - `id` `UUID PK`
    - `cart_id` `UUID NOT NULL REFERENCES carts(id) ON DELETE CASCADE`
    - `product_id` `UUID NOT NULL REFERENCES products(id) ON DELETE CASCADE`
    - `quantity` `INTEGER NOT NULL CHECK (quantity > 0)`
    - `UNIQUE (cart_id, product_id)`

17. **`orders`**
    - `id` `UUID PK`
    - `order_number` `VARCHAR(30) NOT NULL UNIQUE` (e.g., `KO-20261210-A1B2C3`, indexed)
    - `user_id` `UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT` (indexed)
    - `customer_name_snapshot` `TEXT NOT NULL` (Fernet encrypted at rest)
    - `customer_email_snapshot` `TEXT NOT NULL` (Fernet encrypted at rest)
    - `customer_mobile_snapshot` `TEXT NOT NULL` (Fernet encrypted at rest)
    - `shipping_address_snapshot` `JSONB / JSON NOT NULL` (Fernet-encrypted `{"_enc": ...}` snapshot of delivery address at purchase time via `ProtectedJSON`)
    - `subtotal_inr` `NUMERIC(10, 2) NOT NULL CHECK (subtotal_inr >= 0)`
    - `discount_inr` `NUMERIC(10, 2) NOT NULL DEFAULT 0.00 CHECK (discount_inr >= 0)`
    - `coupon_code` `VARCHAR(40) NULL`
    - `coupon_discount_percent` `NUMERIC(5, 2) NULL`
    - `shipping_charge_inr` `NUMERIC(10, 2) NOT NULL CHECK (shipping_charge_inr >= 0)`
    - `total_inr` `NUMERIC(10, 2) NOT NULL CHECK (total_inr >= 0)`
    - `status` `VARCHAR(30) NOT NULL CHECK (status IN ('order_placed', 'order_confirmed', 'processing', 'shipped', 'out_for_delivery', 'delivered', 'cancelled'))` (indexed)
    - `tracking_stage` `VARCHAR(60) NULL` (`Confirmed`, `Packing`, `Shipped`, `Near Your Location / Out for Delivery`, `Delivered`)
    - `tracking_location` `VARCHAR(200) NULL`
    - `expected_delivery_date`, `confirmed_at`, `delivered_at` `TIMESTAMPTZ NULL`
    - `assigned_delivery_user_id` `UUID NULL REFERENCES users(id) ON DELETE SET NULL` (assigned `order_staff` delivery agent)
    - `delivery_otp_encrypted` `TEXT NULL` (Fernet-encrypted active 6-digit OTP exposed strictly to owning customer APIs)
    - `delivery_otp_hash` `VARCHAR(128) NULL` (`HMAC-SHA512` digest for constant-time delivery person OTP verification)
    - `delivery_otp_generated_at`, `delivery_otp_verified_at` `TIMESTAMPTZ NULL`
    - `delivery_otp_attempts` `INTEGER NOT NULL DEFAULT 0`
    - `delivery_override_reason` `VARCHAR(255) NULL` (`super_admin` emergency override note)
    - `gps_latitude`, `gps_longitude` `NUMERIC(10, 7) NULL`, `gps_verified` `BOOLEAN NOT NULL DEFAULT FALSE`
    - `payment_method` `VARCHAR(30) NOT NULL CHECK (payment_method IN ('cod', 'upi_manual', 'gateway'))`
    - `payment_status` `VARCHAR(30) NOT NULL CHECK (payment_status IN ('pending_collection', 'verification_pending', 'paid', 'failed', 'refunded'))`
    - `customer_notes` `VARCHAR(500) NULL`
    - `cancelled_reason` `VARCHAR(255) NULL`
    - `created_at`, `updated_at` `TIMESTAMPTZ NOT NULL` (indexed `created_at`)

18. **`order_items`**
    - `id` `UUID PK`
    - `order_id` `UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE` (indexed)
    - `product_id` `UUID NOT NULL REFERENCES products(id) ON DELETE RESTRICT`
    - `product_name_snapshot` `VARCHAR(150) NOT NULL`
    - `weight_grams_snapshot` `INTEGER NOT NULL`
    - `original_unit_price_inr` `NUMERIC(10, 2) NULL`
    - `unit_price_inr` `NUMERIC(10, 2) NOT NULL CHECK (unit_price_inr >= 0)`
    - `unit_cost_inr` `NUMERIC(10, 2) NOT NULL DEFAULT 0.00`
    - `quantity` `INTEGER NOT NULL CHECK (quantity > 0)`
    - `line_total_inr` `NUMERIC(10, 2) NOT NULL CHECK (line_total_inr >= 0)`

19. **`payments`**
    - `id` `UUID PK`
    - `order_id` `UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE` (indexed)
    - `method` `VARCHAR(30) NOT NULL`
    - `amount_inr` `NUMERIC(10, 2) NOT NULL CHECK (amount_inr >= 0)`
    - `status` `VARCHAR(30) NOT NULL`
    - `reference_id` `VARCHAR(120) NULL` (UPI UTR or gateway transaction ID—never card/CVV/PIN)
    - `verified_by_admin_id` `UUID NULL REFERENCES users(id) ON DELETE SET NULL`
    - `verified_at` `TIMESTAMPTZ NULL`
    - `created_at`, `updated_at` `TIMESTAMPTZ NOT NULL`

20. **`order_status_history`**
    - `id` `UUID PK`
    - `order_id` `UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE` (indexed)
    - `status` `VARCHAR(30) NOT NULL`
    - `note` `VARCHAR(300) NULL`
    - `location` `VARCHAR(200) NULL`
    - `changed_by_user_id` `UUID NULL REFERENCES users(id) ON DELETE SET NULL`
    - `created_at` `TIMESTAMPTZ NOT NULL`

### 2.4 Engagement, Auditing & Store Configuration

21. **`reviews`**
    - `id` `UUID PK`
    - `product_id` `UUID NOT NULL REFERENCES products(id) ON DELETE CASCADE` (indexed)
    - `user_id` `UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`
    - `rating` `SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5)`
    - `title` `VARCHAR(120) NULL`
    - `comment` `TEXT NOT NULL`
    - `is_approved` `BOOLEAN NOT NULL DEFAULT TRUE`
    - `created_at`, `updated_at` `TIMESTAMPTZ NOT NULL`
    - `UNIQUE (product_id, user_id)`

22. **`audit_logs`**
    - `id` `UUID PK`
    - `actor_user_id` `UUID NULL REFERENCES users(id) ON DELETE SET NULL` (indexed)
    - `actor_role` `VARCHAR(50) NULL`
    - `action` `VARCHAR(100) NOT NULL` (indexed, e.g., `admin.login`, `product.update`, `order.status_change`, `customer.suspend`, `inventory.adjust`, `settings.update`)
    - `resource_type` `VARCHAR(60) NOT NULL`
    - `resource_id` `VARCHAR(100) NULL`
    - `details` `JSONB NULL` (sanitized before/after summary—never contains passwords/secrets)
    - `ip_address` `VARCHAR(45) NULL`
    - `created_at` `TIMESTAMPTZ NOT NULL` (indexed)

23. **`contact_messages`**
    - `id` `UUID PK`
    - `name` `TEXT NOT NULL` (Fernet encrypted at rest)
    - `email` `TEXT NOT NULL` (Fernet encrypted at rest)
    - `phone` `TEXT NULL` (Fernet encrypted at rest)
    - `subject` `VARCHAR(160) NOT NULL`
    - `message` `TEXT NOT NULL`
    - `status` `VARCHAR(20) NOT NULL DEFAULT 'new'`
    - `created_at` `TIMESTAMPTZ NOT NULL`

24. **`newsletter_subscribers`** (used only if newsletter feature is enabled in `store_settings`)
    - `id` `UUID PK`
    - `email` `TEXT NOT NULL` (Fernet encrypted at rest)

### 2.5 Homepage Media & Merchandising Sections (Migration `0005_homepage_sections`)

25. **`home_banners`**
    - `id` `UUID PK`
    - `title` `VARCHAR(160) NOT NULL`, `heading` `VARCHAR(200) NULL`, `subtext` `VARCHAR(400) NULL`
    - `button_label` `VARCHAR(80) NULL`, `button_link` `VARCHAR(500) NULL`
    - `desktop_image_path` `VARCHAR(500) NOT NULL`, `mobile_image_path` `VARCHAR(500) NULL`, `alt_text` `VARCHAR(255) NOT NULL`
    - `display_order` `INTEGER NOT NULL DEFAULT 0`, `is_active` `BOOLEAN NOT NULL DEFAULT TRUE`
    - `starts_at`, `ends_at` `TIMESTAMPTZ NULL`, `created_at`, `updated_at` `TIMESTAMPTZ NOT NULL`
    - Index: `ix_home_banners_active_order (is_active, display_order)`

26. **`ticker_items`**
    - `id` `UUID PK`
    - `item_type` `VARCHAR(20) NOT NULL CHECK (item_type IN ('text', 'product', 'offer', 'coupon'))`
    - `label` `VARCHAR(200) NOT NULL`, `link_url` `VARCHAR(500) NULL`
    - `product_id` `UUID NULL REFERENCES products(id) ON DELETE SET NULL`
    - `coupon_id` `UUID NULL REFERENCES coupons(id) ON DELETE SET NULL`
    - `display_order` `INTEGER NOT NULL DEFAULT 0`, `is_active` `BOOLEAN NOT NULL DEFAULT TRUE`
    - `starts_at`, `ends_at` `TIMESTAMPTZ NULL`, `created_at`, `updated_at` `TIMESTAMPTZ NOT NULL`
    - Index: `ix_ticker_items_active_order (is_active, display_order)`

27. **`home_videos`**
    - `id` `UUID PK`
    - `title` `VARCHAR(160) NOT NULL`
    - `product_id` `UUID NULL REFERENCES products(id) ON DELETE SET NULL`
    - `source_path`, `webm_path`, `mp4_path`, `poster_path` `VARCHAR(500) NULL`
    - `custom_poster` `BOOLEAN NOT NULL DEFAULT FALSE`, `duration_seconds` `FLOAT NULL`
    - `processing_status` `VARCHAR(20) NOT NULL CHECK (processing_status IN ('uploading', 'converting', 'ready', 'failed'))`
    - `processing_error` `VARCHAR(500) NULL`
    - `display_order` `INTEGER NOT NULL DEFAULT 0`, `is_active` `BOOLEAN NOT NULL DEFAULT TRUE`
    - `created_at`, `updated_at` `TIMESTAMPTZ NOT NULL`
    - Index: `ix_home_videos_active_status_order (is_active, processing_status, display_order)`

- **`store_settings` additions (`0005_homepage_sections`):** `home_banners_enabled`, `home_banner_autoplay_seconds`, `home_banner_show_arrows`, `home_banner_show_dots`, `home_ticker_enabled`, `home_ticker_direction`, `home_ticker_speed_seconds`, `home_ticker_separator`, `home_videos_enabled`, `home_video_visible_count`, `home_video_autoplay_seconds`.
- **RBAC permission addition:** `homepage.manage` granted to `super_admin` and `store_manager`.
    - `email_hash` `VARCHAR(128) NOT NULL UNIQUE` (`HMAC-SHA512` indexed digest `ix_newsletter_subscribers_email_hash`)
    - `created_at` `TIMESTAMPTZ NOT NULL`

25. **`store_settings`**
    - `id` `INTEGER PK CHECK (id = 1)` (singleton configuration row)
    - `business_name`, `business_email`, `business_phone`, `whatsapp_number`, `business_address`
    - `shipping_fee_inr` `NUMERIC(10, 2) NOT NULL DEFAULT 60.00`
    - `free_shipping_threshold_inr` `NUMERIC(10, 2) NOT NULL DEFAULT 799.00`
    - `cod_enabled`, `upi_manual_enabled`, `upi_vpa`, `upi_payee_name`, `newsletter_enabled`, `google_maps_embed_url`
    - `reservation_hold_minutes` `INTEGER NOT NULL DEFAULT 15` (10–15 min low-stock checkout lock duration)
    - `crm_reminder_min_days` `INTEGER NOT NULL DEFAULT 10`, `crm_reminder_max_days` `INTEGER NOT NULL DEFAULT 25`
    - `ntfy_topic_url`, `promo_banner_enabled`, `promo_banner_text`, `promo_offer_percent`, `promo_offer_code`, `promo_starts_at`, `promo_ends_at`, `support_hours`, `support_notes`
    - `updated_at` `TIMESTAMPTZ NOT NULL`

### 2.5 Added Commerce, Locking, CRM, Investment & Delivery OTP Tables (`0003` & `0004_invest_otp_offer`)

26. **`wishlist_items`** — Saved favorite products per customer (`UNIQUE (user_id, product_id)`).
27. **`inventory_reservations`** — Exclusive 10–15 minute low-stock checkout holds (`status IN ('active', 'converted', 'released', 'expired')`, `expires_at`).
28. **`coupons`** & **`coupon_redemptions`** — Festival / limited-member promo codes (`discount_mode IN ('fixed', 'lucky_range')`, e.g. 10%–15%, `max_redemptions`, `single_use_per_user`).
29. **`customer_payment_preferences`** — Saved non-sensitive customer payment method & encrypted UPI ID (never card/CVV/bank secrets).
30. **`admin_notifications`** & **`customer_notifications`** — Order placed alerts (with encrypted customer name/mobile & soap count), order status/delivery updates, and CRM reminders.
31. **`crm_followups`** — Two-stage reorder reminder schedule (`reminder_1_due_at` at Day 10, `reminder_2_due_at` at Day 22 inside the 10–25 day window) linked to customer mobile number and soaps ordered.
32. **`investment_records`** — Super-Admin capital & soap batch expense ledger (`title`, `category IN ('raw_materials', 'packaging', 'equipment', 'marketing', 'operations', 'other')`, `amount_inr`, `notes`, `invested_at`, `created_by_user_id`) added in `0004_invest_otp_offer`.

### 2.6 Festival Themes Table (`0008_festival_themes`)

33. **`festival_themes`** — Admin-controlled seasonal storefront themes (`id`, unique `slug`, `name`, `greeting_text`, `starts_at`, `ends_at`, `is_active`, `priority`, hex colours `primary_color`, `accent_color`, `surface_tint`, `banner_bg_color`, `banner_text_color`, `effect_type`, `effect_intensity`, `snow_pile_enabled`, `corner_art`, `banner_image_path`, `offer_label`, `offer_link`, `is_builtin`, `created_at`, `updated_at`). Index: `ix_festival_themes_active_priority`. Seeded idempotently with 24 built-in Indian/seasonal festivals (inactive by default).

### 2.7 Custom Pages Table (`0009_custom_pages`)

34. **`custom_pages`** — Elementor-style page builder storage (`id`, `title`, unique `slug`, `status IN ('draft', 'published')`, `show_in_menu`, `menu_label`, `menu_order`, `seo_title`, `seo_description`, `draft_blocks_json`, `published_blocks_json`, `published_at`, `created_at`, `updated_at`). Index: `ix_custom_pages_status_menu_order`.

### 2.8 Spin Wheel, Branding, GST Billing, Username, Our Story, Razorpay & Shiprocket (`0010`–`0013`)

35. **`spin_wheel_config`**, **`spin_wheel_slices`**, **`spin_wheel_entries`** (`0010_spin_wheel`) — Admin-controlled lucky spin wheel (on/off, 4–15 slices, max spins per customer, server-side draw log).
36. **`store_settings` branding columns** (`0011_branding_theme`) — `tagline`, `logo_url`, `previous_logo_url`, `favicon_url`, `og_image_url`, `brand_primary_hex` (default `#9C2220`), `brand_hover_hex` (default `#7E1B19`), `branding_version`.
37. **GST billing columns** (`0012_gst_billing`) — `store_settings` (`gst_enabled`, `gstin`, `business_state`, `default_gst_percent`, `gst_price_mode`, `invoice_prefix`), `products` (`gst_percent`, `hsn_code`), `orders` & `order_items` immutable taxable/CGST/SGST/IGST snapshots.
38. **Username, Our Story, Razorpay & Shiprocket columns** (`0013_username_story_rzp_sr`):
    - `customer_profiles`: `username` (`ProtectedText`), `username_hash` (unique blind index)
    - `store_settings`: `our_story_heading`, `our_story_body`, `our_story_mission`, `our_story_vision`
    - `orders`: `razorpay_order_id`, `razorpay_payment_id`, `razorpay_signature`, `razorpay_refund_id`, `shiprocket_order_id`, `shiprocket_shipment_id`, `shiprocket_awb_code`, `shiprocket_courier_name`, `shiprocket_tracking_status`, `shiprocket_tracking_url`

### 2.9 Per-Admin Custom Permissions & Ingredients / Story CRUD (`0014`–`0015`)

39. **`admin_users.custom_permissions`** (`0014_custom_perms_ingredients`, `JSON NULL`) — Nullable per-admin permission override list enabling Super Admin to check/uncheck sidebar tabs & features dynamically for each non-`super_admin` account (live-enforced on frontend and backend; `NULL` uses role defaults).
40. **`ingredient_entries`** (`0014_custom_perms_ingredients`) — Admin-managed highlight cards rendered on `/ingredients` (`id`, `title`, `subtitle`, `description`, `benefits`, optional `product_id` FK `SET NULL`, `display_order`, `is_active`, `created_at`, `updated_at`). Index: `ix_ingredient_entries_order_active`.
41. **`story_sections`** (`0015_story_sections`) — Multi-section **Our Story** blocks rendered alongside the main story on `/about` (`id`, `title`, optional `tag`, `body`, `display_order`, `is_active`, `created_at`, `updated_at`). Index: `ix_story_sections_order_active`.

### 2.10 Automated Monthly Database Backups (`0016_db_backups`)

42. **`backup_runs`** — Metadata for compressed manual and scheduled database backup archives stored in non-public `storage/backups/` (`id`, `trigger_type`, `engine`, unique `filename`, `file_size_bytes`, `sha256_checksum`, `status`, `email_sent`, `email_recipient` [`ProtectedText`], `email_note`, `error_message`, `created_by_user_id` FK `SET NULL`, `created_at`). Indexes: `ix_backup_runs_created_at`, `ix_backup_runs_trigger_status`.
43. **`store_settings` backup columns** — `backup_enabled`, `backup_day_of_month` (`1..28`), `backup_recipient_email`, `backup_retention_count` (`1..36`), `backup_last_run_at`.
