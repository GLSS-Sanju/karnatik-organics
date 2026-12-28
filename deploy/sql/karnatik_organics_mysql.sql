-- =============================================================================
-- Karnatik Organics — Standalone MySQL / MariaDB Schema Export (phpMyAdmin)
-- Alembic Head Revision: 0007_product_videos
-- Generated: 2026-12-28 05:57:42 UTC
-- Compatible with: MySQL 8.0+, MariaDB 10.6+ (XAMPP phpMyAdmin)
-- =============================================================================

SET NAMES utf8mb4;
SET time_zone = '+00:00';
SET FOREIGN_KEY_CHECKS = 0;

CREATE DATABASE IF NOT EXISTS `karnatik_organics`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
USE `karnatik_organics`;

-- Table: `categories`
CREATE TABLE IF NOT EXISTS categories (
	id CHAR(32) NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	slug VARCHAR(120) NOT NULL, 
	description TEXT, 
	is_active BOOL NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name), 
	UNIQUE (slug)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `contact_messages`
CREATE TABLE IF NOT EXISTS contact_messages (
	id CHAR(32) NOT NULL, 
	name TEXT NOT NULL, 
	email TEXT NOT NULL, 
	phone TEXT, 
	subject VARCHAR(160) NOT NULL, 
	message TEXT NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `coupons`
CREATE TABLE IF NOT EXISTS coupons (
	id CHAR(32) NOT NULL, 
	code VARCHAR(40) NOT NULL, 
	description VARCHAR(255) NOT NULL, 
	discount_mode VARCHAR(20) NOT NULL, 
	discount_percent NUMERIC(5, 2) NOT NULL, 
	lucky_min_percent NUMERIC(5, 2) NOT NULL, 
	lucky_max_percent NUMERIC(5, 2) NOT NULL, 
	min_order_inr NUMERIC(10, 2) NOT NULL, 
	max_redemptions INTEGER, 
	redemptions_count INTEGER NOT NULL, 
	single_use_per_user BOOL NOT NULL, 
	is_promoted BOOL NOT NULL, 
	is_active BOOL NOT NULL, 
	valid_from DATETIME NOT NULL, 
	valid_until DATETIME, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_coupons_mode_valid CHECK (discount_mode IN ('fixed', 'lucky_range')), 
	CONSTRAINT ck_coupons_disc_range CHECK (discount_percent >= 0 AND discount_percent <= 90), 
	CONSTRAINT ck_coupons_lucky_min CHECK (lucky_min_percent >= 0 AND lucky_min_percent <= 90), 
	CONSTRAINT ck_coupons_lucky_max CHECK (lucky_max_percent >= 0 AND lucky_max_percent <= 90), 
	CONSTRAINT ck_coupons_min_order_nonneg CHECK (min_order_inr >= 0), 
	CONSTRAINT ck_coupons_redemptions_nonneg CHECK (redemptions_count >= 0), 
	UNIQUE (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_coupons_code ON coupons (code);

-- Table: `custom_pages`
CREATE TABLE IF NOT EXISTS custom_pages (
	id CHAR(32) NOT NULL, 
	title VARCHAR(160) NOT NULL, 
	slug VARCHAR(120) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	show_in_menu BOOL NOT NULL, 
	menu_label VARCHAR(60), 
	menu_order INTEGER NOT NULL, 
	seo_title VARCHAR(160), 
	seo_description VARCHAR(320), 
	draft_blocks_json TEXT NOT NULL, 
	published_blocks_json TEXT, 
	published_at DATETIME, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_custom_pages_status CHECK (status IN ('draft', 'published')), 
	UNIQUE (slug)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_custom_pages_status_menu_order ON custom_pages (status, show_in_menu, menu_order);

-- Table: `festival_themes`
CREATE TABLE IF NOT EXISTS festival_themes (
	id CHAR(32) NOT NULL, 
	slug VARCHAR(80) NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	greeting_text VARCHAR(240) NOT NULL, 
	starts_at DATETIME, 
	ends_at DATETIME, 
	is_active BOOL NOT NULL, 
	priority INTEGER NOT NULL, 
	primary_color VARCHAR(7) NOT NULL, 
	accent_color VARCHAR(7) NOT NULL, 
	surface_tint VARCHAR(7) NOT NULL, 
	banner_bg_color VARCHAR(7) NOT NULL, 
	banner_text_color VARCHAR(7) NOT NULL, 
	effect_type VARCHAR(30) NOT NULL, 
	effect_intensity VARCHAR(12) NOT NULL, 
	snow_pile_enabled BOOL NOT NULL, 
	corner_art VARCHAR(30) NOT NULL, 
	banner_image_path VARCHAR(500), 
	offer_label VARCHAR(80), 
	offer_link VARCHAR(500), 
	is_builtin BOOL NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_festival_themes_effect_type CHECK (effect_type IN ('none', 'snow', 'diyas_sparkles', 'petals', 'colors_holi', 'sugarcane_kolam', 'kites', 'tricolor', 'crescents_stars', 'lanterns')), 
	CONSTRAINT ck_festival_themes_intensity CHECK (effect_intensity IN ('low', 'medium', 'high')), 
	CONSTRAINT ck_festival_themes_corner_art CHECK (corner_art IN ('none', 'kolam', 'diya', 'holly', 'tricolor_ribbon', 'marigold', 'crescent', 'lotus', 'sugarcane', 'bell')), 
	UNIQUE (slug)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_festival_themes_active_priority ON festival_themes (is_active, priority, starts_at, ends_at);

-- Table: `home_banners`
CREATE TABLE IF NOT EXISTS home_banners (
	id CHAR(32) NOT NULL, 
	title VARCHAR(160) NOT NULL, 
	heading VARCHAR(200), 
	subtext VARCHAR(400), 
	button_label VARCHAR(80), 
	button_link VARCHAR(500), 
	desktop_image_path VARCHAR(500) NOT NULL, 
	mobile_image_path VARCHAR(500), 
	alt_text VARCHAR(255) NOT NULL, 
	display_order INTEGER NOT NULL, 
	is_active BOOL NOT NULL, 
	starts_at DATETIME, 
	ends_at DATETIME, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_home_banners_active_order ON home_banners (is_active, display_order);

-- Table: `newsletter_subscribers`
CREATE TABLE IF NOT EXISTS newsletter_subscribers (
	id CHAR(32) NOT NULL, 
	email TEXT NOT NULL, 
	email_hash VARCHAR(128) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (email_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_newsletter_subscribers_email_hash ON newsletter_subscribers (email_hash);

-- Table: `permissions`
CREATE TABLE IF NOT EXISTS permissions (
	id CHAR(32) NOT NULL, 
	code VARCHAR(80) NOT NULL, 
	description VARCHAR(255) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `roles`
CREATE TABLE IF NOT EXISTS roles (
	id CHAR(32) NOT NULL, 
	name VARCHAR(50) NOT NULL, 
	description VARCHAR(255) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `spin_wheel_config`
CREATE TABLE IF NOT EXISTS spin_wheel_config (
	id INTEGER NOT NULL, 
	is_enabled BOOL NOT NULL, 
	title VARCHAR(120) NOT NULL, 
	subtitle VARCHAR(240) NOT NULL, 
	max_spins_per_customer INTEGER NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_spin_wheel_config_singleton CHECK (id = 1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `spin_wheel_slices`
CREATE TABLE IF NOT EXISTS spin_wheel_slices (
	id CHAR(32) NOT NULL, 
	label VARCHAR(80) NOT NULL, 
	prize_type VARCHAR(20) NOT NULL, 
	discount_percent NUMERIC(5, 2) NOT NULL, 
	reward_note VARCHAR(160), 
	color_hex VARCHAR(7) NOT NULL, 
	weight INTEGER NOT NULL, 
	display_order INTEGER NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_spin_wheel_slices_prize_type CHECK (prize_type IN ('percent_off', 'free_item', 'better_luck'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_spin_wheel_slices_order ON spin_wheel_slices (display_order);

-- Table: `store_settings`
CREATE TABLE IF NOT EXISTS store_settings (
	id INTEGER NOT NULL, 
	business_name VARCHAR(150) NOT NULL, 
	tagline VARCHAR(160) NOT NULL, 
	logo_url VARCHAR(300), 
	previous_logo_url VARCHAR(300), 
	favicon_url VARCHAR(300), 
	og_image_url VARCHAR(300), 
	brand_primary_hex VARCHAR(7) NOT NULL, 
	brand_hover_hex VARCHAR(7) NOT NULL, 
	branding_version INTEGER NOT NULL, 
	gst_enabled BOOL NOT NULL, 
	gstin VARCHAR(20) NOT NULL, 
	business_state VARCHAR(100) NOT NULL, 
	default_gst_percent NUMERIC(5, 2) NOT NULL, 
	gst_price_mode VARCHAR(16) NOT NULL, 
	invoice_prefix VARCHAR(16) NOT NULL, 
	our_story_heading VARCHAR(200), 
	our_story_body TEXT, 
	our_story_mission TEXT, 
	our_story_vision TEXT, 
	business_email VARCHAR(255) NOT NULL, 
	business_phone VARCHAR(30) NOT NULL, 
	whatsapp_number VARCHAR(30) NOT NULL, 
	business_address VARCHAR(500) NOT NULL, 
	shipping_fee_inr NUMERIC(10, 2) NOT NULL, 
	free_shipping_threshold_inr NUMERIC(10, 2) NOT NULL, 
	cod_enabled BOOL NOT NULL, 
	upi_manual_enabled BOOL NOT NULL, 
	upi_vpa VARCHAR(120) NOT NULL, 
	upi_payee_name VARCHAR(120) NOT NULL, 
	newsletter_enabled BOOL NOT NULL, 
	google_maps_embed_url VARCHAR(500) NOT NULL, 
	reservation_hold_minutes INTEGER NOT NULL, 
	crm_reminder_min_days INTEGER NOT NULL, 
	crm_reminder_max_days INTEGER NOT NULL, 
	ntfy_topic_url VARCHAR(300) NOT NULL, 
	promo_banner_enabled BOOL NOT NULL, 
	promo_banner_text VARCHAR(255) NOT NULL, 
	promo_offer_percent NUMERIC(5, 2) NOT NULL, 
	promo_offer_code VARCHAR(40) NOT NULL, 
	promo_starts_at DATETIME, 
	promo_ends_at DATETIME, 
	support_hours VARCHAR(120) NOT NULL, 
	support_notes VARCHAR(500) NOT NULL, 
	home_banners_enabled BOOL NOT NULL, 
	home_banner_autoplay_seconds INTEGER NOT NULL, 
	home_banner_show_arrows BOOL NOT NULL, 
	home_banner_show_dots BOOL NOT NULL, 
	home_ticker_enabled BOOL NOT NULL, 
	home_ticker_direction VARCHAR(10) NOT NULL, 
	home_ticker_speed_seconds INTEGER NOT NULL, 
	home_ticker_separator VARCHAR(12) NOT NULL, 
	home_videos_enabled BOOL NOT NULL, 
	home_video_visible_count INTEGER NOT NULL, 
	home_video_autoplay_seconds INTEGER NOT NULL, 
	backup_enabled BOOL NOT NULL, 
	backup_day_of_month INTEGER NOT NULL, 
	backup_recipient_email VARCHAR(255) NOT NULL, 
	backup_retention_count INTEGER NOT NULL, 
	backup_last_run_at DATETIME, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_store_settings_singleton CHECK (id = 1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `story_sections`
CREATE TABLE IF NOT EXISTS story_sections (
	id CHAR(32) NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	tag VARCHAR(80), 
	body TEXT NOT NULL, 
	display_order INTEGER NOT NULL, 
	is_active BOOL NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_story_sections_order_active ON story_sections (is_active, display_order);

-- Table: `users`
CREATE TABLE IF NOT EXISTS users (
	id CHAR(32) NOT NULL, 
	email TEXT NOT NULL, 
	email_hash VARCHAR(128) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	user_type VARCHAR(20) NOT NULL, 
	is_active BOOL NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_users_user_type CHECK (user_type IN ('customer', 'admin')), 
	UNIQUE (email_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_users_email_hash ON users (email_hash);
CREATE INDEX ix_users_type_active_created ON users (user_type, is_active, created_at);

-- Table: `addresses`
CREATE TABLE IF NOT EXISTS addresses (
	id CHAR(32) NOT NULL, 
	user_id CHAR(32) NOT NULL, 
	recipient_name TEXT NOT NULL, 
	mobile_number TEXT NOT NULL, 
	address_line1 TEXT NOT NULL, 
	address_line2 TEXT, 
	landmark TEXT, 
	city VARCHAR(100) NOT NULL, 
	state VARCHAR(100) NOT NULL, 
	postal_code VARCHAR(10) NOT NULL, 
	is_default BOOL NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_addresses_user_id ON addresses (user_id);

-- Table: `admin_users`
CREATE TABLE IF NOT EXISTS admin_users (
	id CHAR(32) NOT NULL, 
	user_id CHAR(32) NOT NULL, 
	role_id CHAR(32) NOT NULL, 
	display_name VARCHAR(120) NOT NULL, 
	username TEXT, 
	username_hash VARCHAR(128), 
	totp_secret_encrypted VARCHAR(255), 
	totp_enabled BOOL NOT NULL, 
	custom_permissions JSON, 
	last_login_at DATETIME, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(role_id) REFERENCES roles (id) ON DELETE RESTRICT, 
	UNIQUE (username_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_admin_users_username_hash ON admin_users (username_hash);

-- Table: `audit_logs`
CREATE TABLE IF NOT EXISTS audit_logs (
	id CHAR(32) NOT NULL, 
	actor_user_id CHAR(32), 
	actor_role VARCHAR(50), 
	action VARCHAR(100) NOT NULL, 
	resource_type VARCHAR(60) NOT NULL, 
	resource_id VARCHAR(100), 
	details JSON, 
	ip_address VARCHAR(45), 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(actor_user_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_audit_logs_action ON audit_logs (action);
CREATE INDEX ix_audit_logs_actor_user_id ON audit_logs (actor_user_id);
CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at);

-- Table: `backup_runs`
CREATE TABLE IF NOT EXISTS backup_runs (
	id CHAR(32) NOT NULL, 
	trigger_type VARCHAR(20) NOT NULL, 
	engine VARCHAR(24) NOT NULL, 
	filename VARCHAR(180) NOT NULL, 
	file_size_bytes BIGINT NOT NULL, 
	sha256_checksum VARCHAR(64) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	email_sent BOOL NOT NULL, 
	email_recipient TEXT, 
	email_note VARCHAR(255), 
	error_message VARCHAR(500), 
	created_by_user_id CHAR(32), 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (filename), 
	FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_backup_runs_created_at ON backup_runs (created_at);
CREATE INDEX ix_backup_runs_trigger_status ON backup_runs (trigger_type, status);

-- Table: `carts`
CREATE TABLE IF NOT EXISTS carts (
	id CHAR(32) NOT NULL, 
	user_id CHAR(32) NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `customer_payment_preferences`
CREATE TABLE IF NOT EXISTS customer_payment_preferences (
	id CHAR(32) NOT NULL, 
	user_id CHAR(32) NOT NULL, 
	preferred_method VARCHAR(30) NOT NULL, 
	saved_upi_vpa TEXT, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `customer_profiles`
CREATE TABLE IF NOT EXISTS customer_profiles (
	id CHAR(32) NOT NULL, 
	user_id CHAR(32) NOT NULL, 
	full_name TEXT NOT NULL, 
	username TEXT, 
	username_hash VARCHAR(128), 
	mobile_number TEXT NOT NULL, 
	mobile_hash VARCHAR(128), 
	terms_accepted_at DATETIME NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	UNIQUE (username_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_customer_profiles_mobile_hash ON customer_profiles (mobile_hash);
CREATE UNIQUE INDEX ix_customer_profiles_username_hash ON customer_profiles (username_hash);

-- Table: `investment_records`
CREATE TABLE IF NOT EXISTS investment_records (
	id CHAR(32) NOT NULL, 
	title VARCHAR(160) NOT NULL, 
	category VARCHAR(60) NOT NULL, 
	amount_inr NUMERIC(12, 2) NOT NULL, 
	notes VARCHAR(500), 
	invested_at DATETIME NOT NULL, 
	recorded_by_user_id CHAR(32), 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_investments_amount_pos CHECK (amount_inr > 0), 
	FOREIGN KEY(recorded_by_user_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_investment_records_invested_at ON investment_records (invested_at);

-- Table: `orders`
CREATE TABLE IF NOT EXISTS orders (
	id CHAR(32) NOT NULL, 
	order_number VARCHAR(30) NOT NULL, 
	user_id CHAR(32) NOT NULL, 
	customer_name_snapshot TEXT NOT NULL, 
	customer_email_snapshot TEXT NOT NULL, 
	customer_mobile_snapshot TEXT NOT NULL, 
	shipping_address_snapshot JSON NOT NULL, 
	subtotal_inr NUMERIC(10, 2) NOT NULL, 
	discount_inr NUMERIC(10, 2) NOT NULL, 
	coupon_code VARCHAR(40), 
	coupon_discount_percent NUMERIC(5, 2), 
	shipping_charge_inr NUMERIC(10, 2) NOT NULL, 
	total_inr NUMERIC(10, 2) NOT NULL, 
	invoice_number VARCHAR(40), 
	gst_enabled_snapshot BOOL NOT NULL, 
	gstin_snapshot VARCHAR(20) NOT NULL, 
	gst_price_mode_snapshot VARCHAR(16) NOT NULL, 
	gst_place_of_supply VARCHAR(100) NOT NULL, 
	taxable_value_inr NUMERIC(10, 2) NOT NULL, 
	cgst_inr NUMERIC(10, 2) NOT NULL, 
	sgst_inr NUMERIC(10, 2) NOT NULL, 
	igst_inr NUMERIC(10, 2) NOT NULL, 
	total_gst_inr NUMERIC(10, 2) NOT NULL, 
	razorpay_order_id VARCHAR(100), 
	razorpay_payment_id VARCHAR(100), 
	razorpay_signature VARCHAR(255), 
	razorpay_refund_id VARCHAR(100), 
	shiprocket_order_id VARCHAR(100), 
	shiprocket_shipment_id VARCHAR(100), 
	shiprocket_awb_code VARCHAR(100), 
	shiprocket_courier_name VARCHAR(120), 
	shiprocket_tracking_status VARCHAR(120), 
	shiprocket_tracking_url VARCHAR(500), 
	status VARCHAR(30) NOT NULL, 
	tracking_stage VARCHAR(60), 
	tracking_location VARCHAR(200), 
	expected_delivery_date DATETIME, 
	confirmed_at DATETIME, 
	delivered_at DATETIME, 
	gps_latitude NUMERIC(10, 7), 
	gps_longitude NUMERIC(10, 7), 
	gps_verified BOOL NOT NULL, 
	assigned_delivery_user_id CHAR(32), 
	delivery_otp_encrypted TEXT, 
	delivery_otp_hash VARCHAR(128), 
	delivery_otp_generated_at DATETIME, 
	delivery_otp_verified_at DATETIME, 
	delivery_otp_attempts INTEGER NOT NULL, 
	delivery_override_reason VARCHAR(255), 
	payment_method VARCHAR(30) NOT NULL, 
	payment_status VARCHAR(30) NOT NULL, 
	customer_notes VARCHAR(500), 
	cancelled_reason VARCHAR(255), 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_orders_subtotal_nonneg CHECK (subtotal_inr >= 0), 
	CONSTRAINT ck_orders_discount_nonneg CHECK (discount_inr >= 0), 
	CONSTRAINT ck_orders_shipping_nonneg CHECK (shipping_charge_inr >= 0), 
	CONSTRAINT ck_orders_total_nonneg CHECK (total_inr >= 0), 
	CONSTRAINT ck_orders_status_valid CHECK (status IN ('order_placed', 'order_confirmed', 'processing', 'shipped', 'out_for_delivery', 'delivered', 'cancelled')), 
	CONSTRAINT ck_orders_payment_method_valid CHECK (payment_method IN ('cod', 'upi_manual', 'gateway')), 
	CONSTRAINT ck_orders_payment_status_valid CHECK (payment_status IN ('pending_collection', 'verification_pending', 'paid', 'failed', 'refunded')), 
	UNIQUE (order_number), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE RESTRICT, 
	FOREIGN KEY(assigned_delivery_user_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_orders_assigned_delivery ON orders (assigned_delivery_user_id);
CREATE INDEX ix_orders_created_at ON orders (created_at);
CREATE INDEX ix_orders_order_number ON orders (order_number);
CREATE INDEX ix_orders_status ON orders (status);
CREATE INDEX ix_orders_status_created ON orders (status, created_at);
CREATE INDEX ix_orders_user_created ON orders (user_id, created_at);
CREATE INDEX ix_orders_user_id ON orders (user_id);

-- Table: `password_reset_tokens`
CREATE TABLE IF NOT EXISTS password_reset_tokens (
	id CHAR(32) NOT NULL, 
	user_id CHAR(32) NOT NULL, 
	token_hash VARCHAR(128) NOT NULL, 
	expires_at DATETIME NOT NULL, 
	used_at DATETIME, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	UNIQUE (token_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_password_reset_tokens_user_id ON password_reset_tokens (user_id);

-- Table: `products`
CREATE TABLE IF NOT EXISTS products (
	id CHAR(32) NOT NULL, 
	category_id CHAR(32) NOT NULL, 
	sku VARCHAR(60) NOT NULL, 
	name VARCHAR(150) NOT NULL, 
	slug VARCHAR(180) NOT NULL, 
	short_description VARCHAR(320) NOT NULL, 
	description TEXT NOT NULL, 
	price_inr NUMERIC(10, 2) NOT NULL, 
	discount_percent NUMERIC(5, 2) NOT NULL, 
	cost_price_inr NUMERIC(10, 2) NOT NULL, 
	gst_percent NUMERIC(5, 2), 
	hsn_code VARCHAR(20), 
	weight_grams INTEGER NOT NULL, 
	ingredients TEXT NOT NULL, 
	benefits TEXT NOT NULL, 
	usage_instructions TEXT NOT NULL, 
	storage_instructions TEXT NOT NULL, 
	is_featured BOOL NOT NULL, 
	is_bestseller BOOL NOT NULL, 
	is_active BOOL NOT NULL, 
	is_placeholder_data BOOL NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_products_price_nonneg CHECK (price_inr >= 0), 
	CONSTRAINT ck_products_discount_range CHECK (discount_percent >= 0 AND discount_percent <= 90), 
	CONSTRAINT ck_products_cost_nonneg CHECK (cost_price_inr >= 0), 
	CONSTRAINT ck_products_weight_pos CHECK (weight_grams > 0), 
	FOREIGN KEY(category_id) REFERENCES categories (id) ON DELETE RESTRICT, 
	UNIQUE (sku), 
	UNIQUE (slug)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_products_is_active ON products (is_active);
CREATE INDEX ix_products_slug ON products (slug);

-- Table: `role_permissions`
CREATE TABLE IF NOT EXISTS role_permissions (
	role_id CHAR(32) NOT NULL, 
	permission_id CHAR(32) NOT NULL, 
	PRIMARY KEY (role_id, permission_id), 
	FOREIGN KEY(role_id) REFERENCES roles (id) ON DELETE CASCADE, 
	FOREIGN KEY(permission_id) REFERENCES permissions (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `spin_wheel_entries`
CREATE TABLE IF NOT EXISTS spin_wheel_entries (
	id CHAR(32) NOT NULL, 
	user_id CHAR(32) NOT NULL, 
	slice_id CHAR(32), 
	prize_label VARCHAR(80) NOT NULL, 
	prize_type VARCHAR(20) NOT NULL, 
	discount_percent NUMERIC(5, 2) NOT NULL, 
	reward_note VARCHAR(160), 
	is_redeemed BOOL NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(slice_id) REFERENCES spin_wheel_slices (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_spin_wheel_entries_user_created ON spin_wheel_entries (user_id, created_at);

-- Table: `user_sessions`
CREATE TABLE IF NOT EXISTS user_sessions (
	id CHAR(32) NOT NULL, 
	user_id CHAR(32) NOT NULL, 
	token_hash VARCHAR(128) NOT NULL, 
	session_scope VARCHAR(20) NOT NULL, 
	remember_me BOOL NOT NULL, 
	ip_address VARCHAR(45), 
	user_agent VARCHAR(512), 
	expires_at DATETIME NOT NULL, 
	revoked_at DATETIME, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_user_sessions_scope CHECK (session_scope IN ('customer', 'admin')), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	UNIQUE (token_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_user_sessions_active_lookup ON user_sessions (user_id, session_scope, revoked_at, expires_at);
CREATE INDEX ix_user_sessions_expires_at ON user_sessions (expires_at);
CREATE INDEX ix_user_sessions_user_id ON user_sessions (user_id);

-- Table: `admin_notifications`
CREATE TABLE IF NOT EXISTS admin_notifications (
	id CHAR(32) NOT NULL, 
	order_id CHAR(32), 
	notification_type VARCHAR(40) NOT NULL, 
	title VARCHAR(180) NOT NULL, 
	message TEXT NOT NULL, 
	customer_name TEXT, 
	customer_mobile TEXT, 
	soap_count INTEGER NOT NULL, 
	items_summary VARCHAR(500), 
	is_read BOOL NOT NULL, 
	created_at DATETIME NOT NULL, 
	read_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_admin_notifications_created_at ON admin_notifications (created_at);
CREATE INDEX ix_admin_notifications_is_read ON admin_notifications (is_read);
CREATE INDEX ix_admin_notifications_read_created ON admin_notifications (is_read, created_at);

-- Table: `cart_items`
CREATE TABLE IF NOT EXISTS cart_items (
	id CHAR(32) NOT NULL, 
	cart_id CHAR(32) NOT NULL, 
	product_id CHAR(32) NOT NULL, 
	quantity INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_cart_items_qty_pos CHECK (quantity > 0), 
	CONSTRAINT uq_cart_items_cart_product UNIQUE (cart_id, product_id), 
	FOREIGN KEY(cart_id) REFERENCES carts (id) ON DELETE CASCADE, 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `coupon_redemptions`
CREATE TABLE IF NOT EXISTS coupon_redemptions (
	id CHAR(32) NOT NULL, 
	coupon_id CHAR(32) NOT NULL, 
	user_id CHAR(32) NOT NULL, 
	order_id CHAR(32), 
	applied_percent NUMERIC(5, 2) NOT NULL, 
	discount_inr NUMERIC(10, 2) NOT NULL, 
	redeemed_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(coupon_id) REFERENCES coupons (id) ON DELETE CASCADE, 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_coupon_redemptions_coupon_user ON coupon_redemptions (coupon_id, user_id);

-- Table: `crm_followups`
CREATE TABLE IF NOT EXISTS crm_followups (
	id CHAR(32) NOT NULL, 
	order_id CHAR(32) NOT NULL, 
	user_id CHAR(32) NOT NULL, 
	customer_name TEXT NOT NULL, 
	customer_mobile TEXT NOT NULL, 
	soaps_summary VARCHAR(500) NOT NULL, 
	total_soaps INTEGER NOT NULL, 
	reminder_1_due_at DATETIME NOT NULL, 
	reminder_2_due_at DATETIME NOT NULL, 
	reminder_1_notified_at DATETIME, 
	reminder_2_notified_at DATETIME, 
	status VARCHAR(20) NOT NULL, 
	admin_notes VARCHAR(500), 
	last_contacted_at DATETIME, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_crm_followups_status CHECK (status IN ('pending', 'contacted', 'completed', 'dismissed')), 
	UNIQUE (order_id), 
	FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE, 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_crm_followups_due_1 ON crm_followups (reminder_1_due_at);
CREATE INDEX ix_crm_followups_due_2 ON crm_followups (reminder_2_due_at);

-- Table: `customer_notifications`
CREATE TABLE IF NOT EXISTS customer_notifications (
	id CHAR(32) NOT NULL, 
	user_id CHAR(32) NOT NULL, 
	order_id CHAR(32), 
	title VARCHAR(180) NOT NULL, 
	message TEXT NOT NULL, 
	is_read BOOL NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_customer_notifications_user_id ON customer_notifications (user_id);

-- Table: `home_videos`
CREATE TABLE IF NOT EXISTS home_videos (
	id CHAR(32) NOT NULL, 
	title VARCHAR(160) NOT NULL, 
	product_id CHAR(32), 
	source_path VARCHAR(500), 
	webm_path VARCHAR(500), 
	mp4_path VARCHAR(500), 
	poster_path VARCHAR(500), 
	custom_poster BOOL NOT NULL, 
	duration_seconds FLOAT, 
	processing_status VARCHAR(20) NOT NULL, 
	processing_error VARCHAR(500), 
	display_order INTEGER NOT NULL, 
	is_active BOOL NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_home_videos_status CHECK (processing_status IN ('uploading', 'converting', 'ready', 'failed')), 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_home_videos_active_status_order ON home_videos (is_active, processing_status, display_order);

-- Table: `ingredient_entries`
CREATE TABLE IF NOT EXISTS ingredient_entries (
	id CHAR(32) NOT NULL, 
	title VARCHAR(160) NOT NULL, 
	subtitle VARCHAR(160), 
	description TEXT NOT NULL, 
	benefits TEXT, 
	product_id CHAR(32), 
	display_order INTEGER NOT NULL, 
	is_active BOOL NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_ingredient_entries_order_active ON ingredient_entries (is_active, display_order);

-- Table: `inventory`
CREATE TABLE IF NOT EXISTS inventory (
	id CHAR(32) NOT NULL, 
	product_id CHAR(32) NOT NULL, 
	available_quantity INTEGER NOT NULL, 
	low_stock_threshold INTEGER NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_inventory_qty_nonneg CHECK (available_quantity >= 0), 
	CONSTRAINT ck_inventory_threshold_nonneg CHECK (low_stock_threshold >= 0), 
	UNIQUE (product_id), 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `inventory_reservations`
CREATE TABLE IF NOT EXISTS inventory_reservations (
	id CHAR(32) NOT NULL, 
	user_id CHAR(32) NOT NULL, 
	product_id CHAR(32) NOT NULL, 
	quantity INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	expires_at DATETIME NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_inv_res_qty_pos CHECK (quantity > 0), 
	CONSTRAINT ck_inv_res_status_valid CHECK (status IN ('active', 'converted', 'released', 'expired')), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_inv_res_product_status_exp ON inventory_reservations (product_id, status, expires_at);
CREATE INDEX ix_inv_res_user_id ON inventory_reservations (user_id);

-- Table: `inventory_transactions`
CREATE TABLE IF NOT EXISTS inventory_transactions (
	id CHAR(32) NOT NULL, 
	product_id CHAR(32) NOT NULL, 
	quantity_delta INTEGER NOT NULL, 
	quantity_after INTEGER NOT NULL, 
	reason VARCHAR(50) NOT NULL, 
	reference_order_id CHAR(32), 
	performed_by_user_id CHAR(32), 
	note VARCHAR(255), 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_inv_tx_after_nonneg CHECK (quantity_after >= 0), 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE, 
	FOREIGN KEY(reference_order_id) REFERENCES orders (id) ON DELETE SET NULL, 
	FOREIGN KEY(performed_by_user_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_inventory_transactions_product_id ON inventory_transactions (product_id);

-- Table: `order_items`
CREATE TABLE IF NOT EXISTS order_items (
	id CHAR(32) NOT NULL, 
	order_id CHAR(32) NOT NULL, 
	product_id CHAR(32) NOT NULL, 
	product_name_snapshot VARCHAR(150) NOT NULL, 
	weight_grams_snapshot INTEGER NOT NULL, 
	original_unit_price_inr NUMERIC(10, 2), 
	unit_price_inr NUMERIC(10, 2) NOT NULL, 
	unit_cost_inr NUMERIC(10, 2) NOT NULL, 
	quantity INTEGER NOT NULL, 
	line_total_inr NUMERIC(10, 2) NOT NULL, 
	hsn_code_snapshot VARCHAR(20), 
	gst_percent_snapshot NUMERIC(5, 2) NOT NULL, 
	taxable_value_inr NUMERIC(10, 2) NOT NULL, 
	gst_amount_inr NUMERIC(10, 2) NOT NULL, 
	cgst_inr NUMERIC(10, 2) NOT NULL, 
	sgst_inr NUMERIC(10, 2) NOT NULL, 
	igst_inr NUMERIC(10, 2) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_order_items_price_nonneg CHECK (unit_price_inr >= 0), 
	CONSTRAINT ck_order_items_qty_pos CHECK (quantity > 0), 
	CONSTRAINT ck_order_items_total_nonneg CHECK (line_total_inr >= 0), 
	FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE, 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_order_items_order_id ON order_items (order_id);

-- Table: `order_status_history`
CREATE TABLE IF NOT EXISTS order_status_history (
	id CHAR(32) NOT NULL, 
	order_id CHAR(32) NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	note VARCHAR(300), 
	location VARCHAR(200), 
	changed_by_user_id CHAR(32), 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE, 
	FOREIGN KEY(changed_by_user_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_order_status_history_order_id ON order_status_history (order_id);

-- Table: `payments`
CREATE TABLE IF NOT EXISTS payments (
	id CHAR(32) NOT NULL, 
	order_id CHAR(32) NOT NULL, 
	method VARCHAR(30) NOT NULL, 
	amount_inr NUMERIC(10, 2) NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	reference_id VARCHAR(120), 
	verified_by_admin_id CHAR(32), 
	verified_at DATETIME, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_payments_amount_nonneg CHECK (amount_inr >= 0), 
	FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE, 
	FOREIGN KEY(verified_by_admin_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_payments_order_id ON payments (order_id);

-- Table: `product_images`
CREATE TABLE IF NOT EXISTS product_images (
	id CHAR(32) NOT NULL, 
	product_id CHAR(32) NOT NULL, 
	file_path VARCHAR(255) NOT NULL, 
	alt_text VARCHAR(255) NOT NULL, 
	display_order INTEGER NOT NULL, 
	is_primary BOOL NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_product_images_product_id ON product_images (product_id);

-- Table: `product_videos`
CREATE TABLE IF NOT EXISTS product_videos (
	id CHAR(32) NOT NULL, 
	product_id CHAR(32) NOT NULL, 
	title VARCHAR(160) NOT NULL, 
	label VARCHAR(30) NOT NULL, 
	source_path VARCHAR(500), 
	webm_path VARCHAR(500), 
	mp4_path VARCHAR(500), 
	poster_path VARCHAR(500), 
	custom_poster BOOL NOT NULL, 
	duration_seconds FLOAT, 
	processing_status VARCHAR(20) NOT NULL, 
	processing_error VARCHAR(500), 
	display_order INTEGER NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_product_videos_label CHECK (label IN ('features', 'packaging', 'how_its_made')), 
	CONSTRAINT ck_product_videos_status CHECK (processing_status IN ('uploading', 'converting', 'ready', 'failed')), 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_product_videos_prod_status_order ON product_videos (product_id, processing_status, display_order);

-- Table: `reviews`
CREATE TABLE IF NOT EXISTS reviews (
	id CHAR(32) NOT NULL, 
	product_id CHAR(32) NOT NULL, 
	user_id CHAR(32) NOT NULL, 
	rating SMALLINT NOT NULL, 
	title VARCHAR(120), 
	comment TEXT NOT NULL, 
	is_approved BOOL NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_reviews_rating_range CHECK (rating BETWEEN 1 AND 5), 
	CONSTRAINT uq_reviews_product_user UNIQUE (product_id, user_id), 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE, 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_reviews_product_id ON reviews (product_id);

-- Table: `ticker_items`
CREATE TABLE IF NOT EXISTS ticker_items (
	id CHAR(32) NOT NULL, 
	item_type VARCHAR(20) NOT NULL, 
	label VARCHAR(200) NOT NULL, 
	link_url VARCHAR(500), 
	product_id CHAR(32), 
	coupon_id CHAR(32), 
	display_order INTEGER NOT NULL, 
	is_active BOOL NOT NULL, 
	starts_at DATETIME, 
	ends_at DATETIME, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_ticker_items_type CHECK (item_type IN ('text', 'product', 'offer', 'coupon')), 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE SET NULL, 
	FOREIGN KEY(coupon_id) REFERENCES coupons (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_ticker_items_active_order ON ticker_items (is_active, display_order);

-- Table: `wishlist_items`
CREATE TABLE IF NOT EXISTS wishlist_items (
	id CHAR(32) NOT NULL, 
	user_id CHAR(32) NOT NULL, 
	product_id CHAR(32) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_wishlist_user_product UNIQUE (user_id, product_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_wishlist_user_id ON wishlist_items (user_id);

-- Alembic schema version tracker
CREATE TABLE IF NOT EXISTS `alembic_version` (
  `version_num` VARCHAR(32) NOT NULL,
  PRIMARY KEY (`version_num`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
DELETE FROM `alembic_version`;
INSERT INTO `alembic_version` (`version_num`) VALUES ('0007_product_videos');

SET FOREIGN_KEY_CHECKS = 1;

-- After importing schema via phpMyAdmin, run from backend\ to seed RBAC, products & super_admin:
--   .\.venv\Scripts\python.exe -m app.seed
