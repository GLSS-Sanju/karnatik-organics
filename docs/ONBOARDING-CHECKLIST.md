# Karnatik Organics — Owner Onboarding & Launch Checklist

Use this step-by-step checklist before switching your **Karnatik Organics** storefront to live customer traffic on your local network or public domain.  
A live automated view of steps **2–5** also appears inside your **Admin Console → Dashboard (`/admin/dashboard`)**.

---

## 1. Environment, Secrets & Database Verification

- [ ] **Copy & secure `.env`:** Ensure `backend/.env` exists (copied from `.env.example`), is **not** tracked in Git, and has file permissions restricted (`chmod 600` on Linux).
- [ ] **Rotate `SECRET_KEY`:** Generate a unique cryptographically random secret (`python -c "import secrets; print(secrets.token_urlsafe(48))"`).
- [ ] **Local DB Binding:** Verify MySQL (`3306`) or PostgreSQL (`5432`) listens **only on `127.0.0.1`** and has a unique password in `DATABASE_URL`.
- [ ] **Schema & Bootstrap Seed:** Confirm `alembic upgrade head` and `python -m app.seed` have run cleanly.

## 2. Administrator Security & Two-Factor Authentication

- [ ] **Rotate Initial Admin Password:** Sign in at `/admin/login` using your `BOOTSTRAP_ADMIN_EMAIL` and change the bootstrap password immediately if still using an initial value.
- [ ] **Enable TOTP 2FA:** Open **Admin Console → Settings & 2FA (`/admin/settings`)**, scan the TOTP QR/secret in an authenticator app (Google Authenticator / Aegis / Authy), and verify your 6-digit code.
- [ ] **Create Staff Accounts Carefully:** Keep staff on least-privilege roles (`order_staff` or `store_manager`), reserving `super_admin` for owners.
- [ ] **Inspect Audit Logs:** Verify sign-ins and configuration updates appear in `/admin/audit-logs`.

## 3. Store Identity, Legal & Customer Contact Setup

- [ ] **Verify Business Details (`/admin/settings`):** Confirm `business_name`, `business_email`, `business_phone` (used for one-tap **Call Us** links), `whatsapp_number`, and `business_address`.
- [ ] **Configure Optional Map & Newsletter:** Only leave `newsletter_enabled = true` or set a valid `https://www.google.com/maps/embed...` URL once verified.
- [ ] **Review Legal Pages:** Read through `/terms` and `/privacy` to verify business policies match your real dispatch, return, and support practices.
- [ ] **Test Contact Form (`/contact`):** Submit a test inquiry and verify it appears under **Contact Messages** inside `/admin/settings`.

## 4. Product Catalogue, Photography & Pricing

- [ ] **Replace Sample Placeholders (`/admin/products`):** Inspect all 5 seeded soap bars (`Coconut Radiance`, `Lavender Meadow`, `Marine Green`, `French Rose`, `Lemon Fresh`), update final prices (INR), batch stock quantities, verified ingredients, and uncheck **Sample Placeholder Data** once verified.
- [ ] **Upload High-Res Soap Photography:** Upload real crisp soap/packaging images via `/admin/products` (automatically Pillow-verified, EXIF-stripped, and converted to `.webp`).
- [ ] **Set Low-Stock Thresholds (`/admin/inventory`):** Set realistic reorder alert thresholds for every SKU.

## 5. Payments & End-to-End Test Order

- [ ] **Configure Delivery & Shipping:** Verify `shipping_fee_inr` and `free_shipping_threshold_inr` in `/admin/settings`.
- [ ] **Verify Payment Options:** Leave **Cash on Delivery (COD)** enabled if supported, and/or enable **Manual UPI** with your verified `upi_vpa` and `upi_payee_name`.
- [ ] **Run One Full Order Drill:**
  1. Register a test customer at `/register`.
  2. Add soaps to cart, place a test order at `/checkout`, and inspect `/order-confirmation/...`.
  3. Confirm & progress the order status inside `/admin/orders` (and verify UPI status if testing UPI).
  4. Verify inventory drops properly and cancels cleanly back into stock.

## 6. SEO, Social Link Previews & `sitemap.xml`

- [ ] **Verify Preview Image (Open Graph):** Confirm `/images/brand/og-preview.jpg` (`1200×630`) renders cleanly and set `PUBLIC_BASE_URL=https://yourdomain.in` in `backend/.env` when going live.
- [ ] **Verify Dynamic Sitemap & Robots:** Visit `https://yourdomain.in/sitemap.xml` and `https://yourdomain.in/robots.txt` and ensure every active `/products/{slug}` URL appears and `/admin/` is disallowed.
- [ ] **Submit Sitemap to Search Engines:** Add your verified domain in Google Search Console & Bing Webmaster Tools and submit `/sitemap.xml`.

## 7. Production Server, HTTPS & Backups

- [ ] **Production Flags (`backend/.env`):** Set `APP_ENV=production`, `DEBUG=false`, `COOKIE_SECURE=true` (after HTTPS TLS certificate activation), and exact `CORS_ALLOWED_ORIGINS`.
- [ ] **Firewall & TLS:** Follow [SERVER-INSTALLATION.md](SERVER-INSTALLATION.md) so only ports `80`/`443` (plus restricted SSH) are reachable and Certbot TLS is active.
- [ ] **Test Backup & Restore:** Run `deploy/scripts/backup_db_and_media.sh` (or `backup_mysql_and_media.sh`) once and test restore per [BACKUP-AND-RECOVERY.md](BACKUP-AND-RECOVERY.md).
