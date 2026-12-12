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

*(Note: After Alembic migration `0002_crypto_credentials_pii`, sensitive identity and PII text fields use `ProtectedText` — encrypted at rest with Fernet AES-128-CBC + HMAC-SHA256 (`enc:v1:...`) — while searchable login credentials use keyed 64-char `HMAC-SHA256` lookup digests.)*

1. **`users`**
   - `id` `UUID PK`
   - `email` `TEXT NOT NULL` (Fernet `enc:v1:...` ciphertext at rest)
   - `email_hash` `VARCHAR(64) NOT NULL UNIQUE` (`HMAC-SHA256` blind-index lookup digest of normalized lowercase email, indexed `ix_users_email_hash`)
   - `password_hash` `VARCHAR(255) NOT NULL` (Argon2id hash; **never** serialized in any API schema)
   - `user_type` `VARCHAR(20) NOT NULL CHECK (user_type IN ('customer', 'admin'))`
   - `is_active` `BOOLEAN NOT NULL DEFAULT TRUE`
   - `created_at`, `updated_at` `TIMESTAMPTZ NOT NULL`

2. **`customer_profiles`**
   - `id` `UUID PK`
   - `user_id` `UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE`
   - `full_name` `TEXT NOT NULL` (Fernet encrypted at rest)
   - `mobile_number` `TEXT NOT NULL` (Fernet encrypted at rest)
   - `mobile_hash` `VARCHAR(64) NULL` (`HMAC-SHA256` indexed lookup digest `ix_customer_profiles_mobile_hash`)
   - `terms_accepted_at` `TIMESTAMPTZ NOT NULL`
   - `created_at`, `updated_at` `TIMESTAMPTZ NOT NULL`

3. **`roles`**
   - `id` `UUID PK`
   - `name` `VARCHAR(50) NOT NULL UNIQUE` (`super_admin`, `store_manager`, `order_staff`)
   - `description` `VARCHAR(255) NOT NULL`

4. **`permissions`**
   - `id` `UUID PK`
   - `code` `VARCHAR(80) NOT NULL UNIQUE` (e.g., `products.read`, `products.write`, `orders.read`, `orders.update`, `customers.read`, `customers.manage`, `inventory.adjust`, `reports.read`, `settings.manage`, `audit.read`)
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
   - `totp_secret_encrypted` `VARCHAR(255) NULL` (server-side symmetric key encrypted if MFA enabled; never returned in APIs)
   - `totp_enabled` `BOOLEAN NOT NULL DEFAULT FALSE`
   - `last_login_at` `TIMESTAMPTZ NULL`
   - `created_at`, `updated_at` `TIMESTAMPTZ NOT NULL`

7. **`user_sessions`**
   - `id` `UUID PK`
   - `user_id` `UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`
   - `token_hash` `CHAR(64) NOT NULL UNIQUE` (SHA-256 hex digest of cookie secret)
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
   - `token_hash` `CHAR(64) NOT NULL UNIQUE` (SHA-256 hex digest)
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
    - `shipping_charge_inr` `NUMERIC(10, 2) NOT NULL CHECK (shipping_charge_inr >= 0)`
    - `total_inr` `NUMERIC(10, 2) NOT NULL CHECK (total_inr >= 0)`
    - `status` `VARCHAR(30) NOT NULL CHECK (status IN ('order_placed', 'order_confirmed', 'processing', 'shipped', 'out_for_delivery', 'delivered', 'cancelled'))` (indexed)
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
    - `unit_price_inr` `NUMERIC(10, 2) NOT NULL CHECK (unit_price_inr >= 0)`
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
    - `email_hash` `VARCHAR(64) NOT NULL UNIQUE` (`HMAC-SHA256` indexed digest `ix_newsletter_subscribers_email_hash`)
    - `created_at` `TIMESTAMPTZ NOT NULL`

25. **`store_settings`**
    - `id` `INTEGER PK CHECK (id = 1)` (singleton configuration row)
    - `business_name` `VARCHAR(150) NOT NULL DEFAULT 'Karnatik Organics'`
    - `business_email` `VARCHAR(255) NOT NULL DEFAULT ''`
    - `business_phone` `VARCHAR(30) NOT NULL DEFAULT ''`
    - `whatsapp_number` `VARCHAR(30) NOT NULL DEFAULT ''`
    - `business_address` `TEXT NOT NULL DEFAULT 'Karnataka, India'`
    - `shipping_fee_inr` `NUMERIC(10, 2) NOT NULL DEFAULT 60.00`
    - `free_shipping_threshold_inr` `NUMERIC(10, 2) NOT NULL DEFAULT 799.00`
    - `cod_enabled` `BOOLEAN NOT NULL DEFAULT TRUE`
    - `upi_manual_enabled` `BOOLEAN NOT NULL DEFAULT FALSE`
    - `upi_vpa` `VARCHAR(120) NOT NULL DEFAULT ''`
    - `upi_payee_name` `VARCHAR(120) NOT NULL DEFAULT 'Karnatik Organics'`
    - `newsletter_enabled` `BOOLEAN NOT NULL DEFAULT FALSE`
    - `google_maps_embed_url` `VARCHAR(500) NOT NULL DEFAULT ''`
    - `updated_at` `TIMESTAMPTZ NOT NULL`
