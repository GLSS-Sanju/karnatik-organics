<?php
declare(strict_types=1);

/**
 * Extended Admin CRUD, Uploads, TOTP 2FA, Multi-Admin RBAC, Coupons, Spin Wheel & Content routes.
 */

function ko_handle_admin_extra_routes(string $method, string $path): bool
{
    if (!str_starts_with($path, '/api/v1/admin/')) {
        return false;
    }

    // --- TOTP 2FA ---
    if ($path === '/api/v1/admin/auth/totp/setup' && $method === 'POST') {
        ko_require_csrf();
        $a = ko_current_admin(true);
        $secret = ko_generate_totp_secret(32);
        ko_db()->prepare('UPDATE admin_users SET totp_secret_encrypted = :sec, totp_enabled = 0, updated_at = :now WHERE id = :id')
            ->execute([':sec' => ko_encrypt_pii($secret), ':now' => ko_utcnow(), ':id' => $a['id']]);
        $issuer = rawurlencode('Karnatik Organics');
        $label = rawurlencode((string)$a['email_plain']);
        ko_json([
            'secret' => $secret,
            'otpauth_uri' => "otpauth://totp/{$issuer}:{$label}?secret={$secret}&issuer={$issuer}",
        ]);
    }

    if ($path === '/api/v1/admin/auth/totp/verify' && $method === 'POST') {
        ko_require_csrf();
        $a = ko_current_admin(true);
        $code = trim((string)(ko_json_body()['code'] ?? ''));
        $secret = ko_decrypt_pii($a['totp_secret_encrypted'] ?? '');
        if (!$secret || !ko_verify_totp($secret, $code)) {
            ko_error(400, 'Invalid 6-digit authenticator code.', 'invalid_totp');
        }
        ko_db()->prepare('UPDATE admin_users SET totp_enabled = 1, updated_at = :now WHERE id = :id')
            ->execute([':now' => ko_utcnow(), ':id' => $a['id']]);
        ko_write_audit_log('admin.totp_enabled', 'admin_user', ko_uuid_fmt($a['id']), $a['user_id'], $a['role_name']);
        ko_json(['totp_enabled' => true]);
    }

    if ($path === '/api/v1/admin/auth/totp/disable' && $method === 'POST') {
        ko_require_csrf();
        $a = ko_current_admin(true);
        $code = trim((string)(ko_json_body()['code'] ?? ''));
        $secret = ko_decrypt_pii($a['totp_secret_encrypted'] ?? '');
        if (!$secret || !ko_verify_totp($secret, $code)) {
            ko_error(400, 'Invalid 6-digit authenticator code.', 'invalid_totp');
        }
        ko_db()->prepare('UPDATE admin_users SET totp_enabled = 0, totp_secret_encrypted = NULL, updated_at = :now WHERE id = :id')
            ->execute([':now' => ko_utcnow(), ':id' => $a['id']]);
        ko_write_audit_log('admin.totp_disabled', 'admin_user', ko_uuid_fmt($a['id']), $a['user_id'], $a['role_name']);
        ko_json(['totp_enabled' => false]);
    }

    // --- Admin Users & Dynamic Per-Admin RBAC (super_admin only) ---
    if ($path === '/api/v1/admin/users' && $method === 'GET') {
        ko_require_super_admin();
        $rows = ko_db()->query(
            'SELECT a.*, u.email, u.is_active, r.name AS role_name
             FROM admin_users a
             INNER JOIN users u ON u.id = a.user_id
             INNER JOIN roles r ON r.id = a.role_id
             ORDER BY a.created_at ASC'
        )->fetchAll();
        ko_json(array_map(static fn($r) => [
            'id' => ko_uuid_fmt($r['id']),
            'user_id' => ko_uuid_fmt($r['user_id']),
            'display_name' => $r['display_name'],
            'username' => ko_decrypt_pii($r['username'] ?? null),
            'email' => ko_decrypt_pii($r['email']),
            'role_name' => $r['role_name'],
            'is_active' => (int)$r['is_active'] === 1,
            'totp_enabled' => (int)$r['totp_enabled'] === 1,
            'custom_permissions' => ko_json_decode_safe($r['custom_permissions'] ?? null, null),
        ], $rows));
    }

    if ($path === '/api/v1/admin/users' && $method === 'POST') {
        ko_require_csrf();
        $actor = ko_require_super_admin();
        $b = ko_json_body();
        $email = strtolower(trim((string)($b['email'] ?? '')));
        $pw = (string)($b['password'] ?? '');
        $name = ko_sanitize_text($b['display_name'] ?? '');
        $username = strtolower(trim((string)($b['username'] ?? '')));
        $roleName = (string)($b['role_name'] ?? 'store_manager');
        if (!filter_var($email, FILTER_VALIDATE_EMAIL) || $name === '' || !in_array($roleName, ['super_admin', 'store_manager', 'order_staff'], true)) {
            ko_error(422, 'Provide valid display_name, email, and role_name.', 'validation_error');
        }
        $pwErr = ko_validate_password_strength($pw, $email);
        if ($pwErr !== null) {
            ko_error(422, $pwErr, 'weak_password');
        }
        $rSt = ko_db()->prepare('SELECT id FROM roles WHERE name = :n LIMIT 1');
        $rSt->execute([':n' => $roleName]);
        $roleId = $rSt->fetchColumn();
        if (!$roleId) {
            ko_error(400, 'Role not found. Run seed_once.php first.', 'missing_role');
        }
        $eh = ko_hash_lookup_key($email, 'email');
        $dup = ko_db()->prepare('SELECT id FROM users WHERE email_hash = :h LIMIT 1');
        $dup->execute([':h' => $eh]);
        if ($dup->fetchColumn()) {
            ko_error(409, 'Email already exists.', 'duplicate_email');
        }
        $uid = ko_uuid4();
        $aid = ko_uuid4();
        $now = ko_utcnow();
        $customPerms = (isset($b['custom_permissions']) && is_array($b['custom_permissions']))
            ? json_encode(array_values(array_unique(array_map('strval', $b['custom_permissions']))))
            : null;
        ko_db()->prepare('INSERT INTO users (id, email, email_hash, password_hash, user_type, is_active, created_at, updated_at) VALUES (:id, :e, :eh, :pw, \'admin\', 1, :now, :now2)')
            ->execute([':id' => ko_uuid_db($uid), ':e' => ko_encrypt_pii($email), ':eh' => $eh, ':pw' => ko_hash_password($pw), ':now' => $now, ':now2' => $now]);
        ko_db()->prepare('INSERT INTO admin_users (id, user_id, role_id, display_name, username, username_hash, totp_enabled, custom_permissions, created_at, updated_at) VALUES (:aid, :uid, :rid, :dn, :un, :uh, 0, :cp, :now, :now2)')
            ->execute([
                ':aid' => ko_uuid_db($aid),
                ':uid' => ko_uuid_db($uid),
                ':rid' => $roleId,
                ':dn' => $name,
                ':un' => $username !== '' ? ko_encrypt_pii($username) : null,
                ':uh' => $username !== '' ? ko_hash_lookup_key($username, 'admin_username') : null,
                ':cp' => $customPerms,
                ':now' => $now,
                ':now2' => $now,
            ]);
        ko_write_audit_log('admin.user_create', 'admin_user', $aid, $actor['user_id'], $actor['role_name'], ['role' => $roleName]);
        ko_json(['id' => $aid, 'user_id' => $uid, 'email' => $email, 'role_name' => $roleName], 201);
    }

    if (preg_match('#^/api/v1/admin/users/([a-f0-9\-]+)$#i', $path, $m) && $method === 'PATCH') {
        ko_require_csrf();
        $actor = ko_require_super_admin();
        $aid = ko_uuid_db($m[1]);
        $b = ko_json_body();
        $sets = ['updated_at = :now'];
        $params = [':now' => ko_utcnow(), ':id' => $aid];
        if (array_key_exists('custom_permissions', $b)) {
            $sets[] = 'custom_permissions = :cp';
            $params[':cp'] = is_array($b['custom_permissions'])
                ? json_encode(array_values(array_unique(array_map('strval', $b['custom_permissions']))))
                : null;
        }
        if (isset($b['display_name'])) {
            $sets[] = 'display_name = :dn';
            $params[':dn'] = ko_sanitize_text((string)$b['display_name']);
        }
        ko_db()->prepare('UPDATE admin_users SET ' . implode(', ', $sets) . ' WHERE id = :id')->execute($params);
        ko_write_audit_log('admin.user_update', 'admin_user', $m[1], $actor['user_id'], $actor['role_name']);
        ko_json(['updated' => true, 'id' => $m[1]]);
    }

    // --- Categories, Products, Media Uploads & Inventory ---
    if ($path === '/api/v1/admin/categories' && $method === 'POST') {
        ko_require_csrf();
        ko_require_permission('products.write');
        $b = ko_json_body();
        $name = ko_sanitize_text($b['name'] ?? '');
        $slug = strtolower(trim((string)($b['slug'] ?? preg_replace('/[^a-z0-9]+/i', '-', $name) ?? ''), '-'));
        $id = ko_uuid4();
        $now = ko_utcnow();
        ko_db()->prepare('INSERT INTO categories (id, name, slug, description, is_active, created_at, updated_at) VALUES (:id, :n, :s, :d, 1, :now, :now2)')
            ->execute([':id' => ko_uuid_db($id), ':n' => $name, ':s' => $slug, ':d' => ko_sanitize_text($b['description'] ?? ''), ':now' => $now, ':now2' => $now]);
        ko_json(['id' => $id, 'name' => $name, 'slug' => $slug], 201);
    }

    if ($path === '/api/v1/admin/products' && $method === 'POST') {
        ko_require_csrf();
        $a = ko_require_permission('products.write');
        $b = ko_json_body();
        $name = ko_sanitize_text($b['name'] ?? '');
        $slug = strtolower(trim((string)($b['slug'] ?? preg_replace('/[^a-z0-9]+/i', '-', $name) ?? ''), '-'));
        $sku = strtoupper(trim((string)($b['sku'] ?? 'KO-' . bin2hex(random_bytes(3)))));
        $catId = !empty($b['category_id']) ? ko_uuid_db((string)$b['category_id']) : (string)ko_db()->query('SELECT id FROM categories LIMIT 1')->fetchColumn();
        if ($name === '' || $catId === '') {
            ko_error(422, 'Product name and category are required.', 'validation_error');
        }
        $pid = ko_uuid4();
        $now = ko_utcnow();
        ko_db()->prepare(
            'INSERT INTO products (id, category_id, sku, name, slug, short_description, description, price_inr, discount_percent, cost_price_inr, gst_percent, hsn_code, weight_grams, ingredients, benefits, usage_instructions, storage_instructions, is_featured, is_bestseller, is_active, is_placeholder_data, created_at, updated_at)
             VALUES (:id, :cid, :sku, :name, :slug, :sd, :d, :pr, :dp, :cp, :gp, :hsn, :wg, :ing, :ben, :use, :st, :feat, :best, :act, 0, :now, :now2)'
        )->execute([
            ':id' => ko_uuid_db($pid),
            ':cid' => $catId,
            ':sku' => $sku,
            ':name' => $name,
            ':slug' => $slug,
            ':sd' => ko_sanitize_text($b['short_description'] ?? ''),
            ':d' => ko_sanitize_text($b['description'] ?? ''),
            ':pr' => max(0.0, (float)($b['price_inr'] ?? 0)),
            ':dp' => max(0.0, min(95.0, (float)($b['discount_percent'] ?? 0))),
            ':cp' => $a['role_name'] === 'super_admin' ? max(0.0, (float)($b['cost_price_inr'] ?? 0)) : 0.0,
            ':gp' => isset($b['gst_percent']) && $b['gst_percent'] !== '' ? (float)$b['gst_percent'] : null,
            ':hsn' => ko_sanitize_text($b['hsn_code'] ?? ''),
            ':wg' => max(10, (int)($b['weight_grams'] ?? 100)),
            ':ing' => ko_sanitize_text($b['ingredients'] ?? ''),
            ':ben' => ko_sanitize_text($b['benefits'] ?? ''),
            ':use' => ko_sanitize_text($b['usage_instructions'] ?? $b['how_to_use'] ?? ''),
            ':st' => ko_sanitize_text($b['storage_instructions'] ?? ''),
            ':feat' => !empty($b['is_featured']) ? 1 : 0,
            ':best' => !empty($b['is_bestseller']) ? 1 : 0,
            ':act' => isset($b['is_active']) ? (!empty($b['is_active']) ? 1 : 0) : 1,
            ':now' => $now,
            ':now2' => $now,
        ]);
        ko_db()->prepare('INSERT INTO inventory (id, product_id, available_quantity, low_stock_threshold, updated_at) VALUES (:id, :pid, :q, :t, :now)')
            ->execute([':id' => ko_uuid_db(ko_uuid4()), ':pid' => ko_uuid_db($pid), ':q' => max(0, (int)($b['stock_quantity'] ?? 0)), ':t' => max(0, (int)($b['low_stock_threshold'] ?? 5)), ':now' => $now]);
        ko_write_audit_log('product.create', 'product', $pid, $a['user_id'], $a['role_name'], ['name' => $name]);
        ko_json(['id' => $pid, 'slug' => $slug, 'sku' => $sku], 201);
    }

    if (preg_match('#^/api/v1/admin/products/([a-f0-9\-]+)$#i', $path, $m) && $method === 'DELETE') {
        ko_require_csrf();
        $a = ko_require_permission('products.write');
        ko_db()->prepare('UPDATE products SET is_active = 0, updated_at = :now WHERE id = :id')
            ->execute([':now' => ko_utcnow(), ':id' => ko_uuid_db($m[1])]);
        ko_write_audit_log('product.archive', 'product', $m[1], $a['user_id'], $a['role_name']);
        ko_json(['deleted' => true, 'id' => $m[1]]);
    }

    if (preg_match('#^/api/v1/admin/products/([a-f0-9\-]+)/images$#i', $path, $m) && $method === 'POST') {
        ko_require_csrf();
        ko_require_permission('products.write');
        if (empty($_FILES['file'])) {
            ko_error(400, 'Upload file is required.', 'missing_file');
        }
        $fname = ko_save_uploaded_image($_FILES['file'], ko_config()['upload_dir']);
        $relPath = 'products/' . $fname;
        $imgId = ko_uuid4();
        ko_db()->prepare('INSERT INTO product_images (id, product_id, file_path, alt_text, display_order, is_primary, created_at) VALUES (:id, :pid, :fp, :alt, 0, 0, :now)')
            ->execute([':id' => ko_uuid_db($imgId), ':pid' => ko_uuid_db($m[1]), ':fp' => $relPath, ':alt' => ko_sanitize_text($_POST['alt_text'] ?? 'Product photo'), ':now' => ko_utcnow()]);
        ko_json(['id' => $imgId, 'file_path' => $relPath, 'url' => '/media/' . $relPath], 201);
    }

    if (preg_match('#^/api/v1/admin/inventory/([a-f0-9\-]+)$#i', $path, $m) && $method === 'PATCH') {
        ko_require_csrf();
        $a = ko_require_permission('inventory.adjust');
        $b = ko_json_body();
        $pid = ko_uuid_db($m[1]);
        $qty = max(0, (int)($b['available_quantity'] ?? $b['stock_quantity'] ?? 0));
        ko_db()->prepare('UPDATE inventory SET available_quantity = :q, updated_at = :now WHERE product_id = :pid')
            ->execute([':q' => $qty, ':now' => ko_utcnow(), ':pid' => $pid]);
        ko_write_audit_log('inventory.adjust', 'inventory', $m[1], $a['user_id'], $a['role_name'], ['qty' => $qty]);
        ko_json(['updated' => true, 'available_quantity' => $qty]);
    }

    // --- Branding Asset Uploads (super_admin only) ---
    if (preg_match('#^/api/v1/admin/settings/branding/(logo|favicon|og-image)$#', $path, $m)) {
        $kind = $m[1];
        $col = ['logo' => 'logo_url', 'favicon' => 'favicon_url', 'og-image' => 'og_image_url'][$kind];
        if ($method === 'POST') {
            ko_require_csrf();
            $a = ko_require_super_admin();
            if (empty($_FILES['file'])) {
                ko_error(400, 'Upload file is required.', 'missing_file');
            }
            $fname = ko_save_uploaded_image($_FILES['file'], ko_config()['home_upload_dir']);
            $url = '/media/home/' . $fname;
            if ($kind === 'logo') {
                $prev = ko_store_settings()['logo_url'] ?? null;
                ko_db()->prepare('UPDATE store_settings SET previous_logo_url = :prev, logo_url = :u, branding_version = branding_version + 1, updated_at = :now WHERE id = 1')
                    ->execute([':prev' => $prev, ':u' => $url, ':now' => ko_utcnow()]);
            } else {
                ko_db()->prepare("UPDATE store_settings SET {$col} = :u, branding_version = branding_version + 1, updated_at = :now WHERE id = 1")
                    ->execute([':u' => $url, ':now' => ko_utcnow()]);
            }
            ko_write_audit_log("branding.{$kind}_upload", 'store_settings', '1', $a['user_id'], $a['role_name']);
            ko_json(ko_serialize_store_info(ko_store_settings()));
        }
        if ($method === 'DELETE') {
            ko_require_csrf();
            $a = ko_require_super_admin();
            ko_db()->prepare("UPDATE store_settings SET {$col} = NULL, branding_version = branding_version + 1, updated_at = :now WHERE id = 1")
                ->execute([':now' => ko_utcnow()]);
            ko_write_audit_log("branding.{$kind}_delete", 'store_settings', '1', $a['user_id'], $a['role_name']);
            ko_json(ko_serialize_store_info(ko_store_settings()));
        }
    }

    // --- Coupons, Ingredients, Story Sections, Festivals & Spin Wheel ---
    if ($path === '/api/v1/admin/coupons' && $method === 'POST') {
        ko_require_csrf();
        $a = ko_require_permission('coupons.manage');
        $b = ko_json_body();
        $code = strtoupper(trim((string)($b['code'] ?? '')));
        if ($code === '') {
            ko_error(422, 'Coupon code is required.', 'validation_error');
        }
        $id = ko_uuid4();
        $now = ko_utcnow();
        $exp = !empty($b['expires_at']) ? gmdate('Y-m-d H:i:s', (int)strtotime((string)$b['expires_at'])) : gmdate('Y-m-d H:i:s', time() + 30 * 86400);
        ko_db()->prepare(
            'INSERT INTO coupons (id, code, description, discount_mode, discount_percent, lucky_min_percent, lucky_max_percent, min_order_inr, redemptions_count, single_use_per_user, is_promoted, is_active, valid_from, expires_at, created_at, updated_at)
             VALUES (:id, :c, :d, :m, :dp, :lmin, :lmax, :mo, 0, :su, :ip, :ia, :vf, :ex, :now, :now2)'
        )->execute([
            ':id' => ko_uuid_db($id),
            ':c' => $code,
            ':d' => ko_sanitize_text($b['description'] ?? ''),
            ':m' => in_array(($b['discount_mode'] ?? 'fixed'), ['fixed', 'lucky_range'], true) ? $b['discount_mode'] : 'fixed',
            ':dp' => max(0.0, min(90.0, (float)($b['discount_percent'] ?? 10))),
            ':lmin' => max(0.0, (float)($b['lucky_min_percent'] ?? 10)),
            ':lmax' => max(0.0, (float)($b['lucky_max_percent'] ?? 15)),
            ':mo' => max(0.0, (float)($b['min_order_inr'] ?? 0)),
            ':su' => !empty($b['single_use_per_user']) ? 1 : 0,
            ':ip' => !empty($b['is_promoted']) ? 1 : 0,
            ':ia' => isset($b['is_active']) ? (!empty($b['is_active']) ? 1 : 0) : 1,
            ':vf' => $now,
            ':ex' => $exp,
            ':now' => $now,
            ':now2' => $now,
        ]);
        ko_write_audit_log('coupon.create', 'coupon', $id, $a['user_id'], $a['role_name'], ['code' => $code]);
        ko_json(['id' => $id, 'code' => $code], 201);
    }

    if (preg_match('#^/api/v1/admin/coupons/([a-f0-9\-]+)$#i', $path, $m) && $method === 'DELETE') {
        ko_require_csrf();
        ko_require_permission('coupons.manage');
        ko_db()->prepare('DELETE FROM coupons WHERE id = :id')->execute([':id' => ko_uuid_db($m[1])]);
        ko_json(['deleted' => true]);
    }

    if (preg_match('#^/api/v1/admin/ingredients/([a-f0-9\-]+)$#i', $path, $m) && $method === 'PATCH') {
        ko_require_csrf();
        ko_require_permission('content.manage');
        $b = ko_json_body();
        ko_db()->prepare('UPDATE ingredient_entries SET title = :t, subtitle = :st, description = :d, benefits = :ben, display_order = :ord, is_active = :act, updated_at = :now WHERE id = :id')
            ->execute([
                ':t' => ko_sanitize_text($b['title'] ?? ''),
                ':st' => !empty($b['subtitle']) ? ko_sanitize_text($b['subtitle']) : null,
                ':d' => ko_sanitize_text($b['description'] ?? ''),
                ':ben' => !empty($b['benefits']) ? ko_sanitize_text($b['benefits']) : null,
                ':ord' => (int)($b['display_order'] ?? 0),
                ':act' => isset($b['is_active']) ? (!empty($b['is_active']) ? 1 : 0) : 1,
                ':now' => ko_utcnow(),
                ':id' => ko_uuid_db($m[1]),
            ]);
        ko_json(['updated' => true, 'id' => $m[1]]);
    }

    if (preg_match('#^/api/v1/admin/ingredients/([a-f0-9\-]+)$#i', $path, $m) && $method === 'DELETE') {
        ko_require_csrf();
        ko_require_permission('content.manage');
        ko_db()->prepare('DELETE FROM ingredient_entries WHERE id = :id')->execute([':id' => ko_uuid_db($m[1])]);
        ko_json(['deleted' => true]);
    }

    if ($path === '/api/v1/admin/story-sections' && $method === 'POST') {
        ko_require_csrf();
        ko_require_permission('content.manage');
        $b = ko_json_body();
        $id = ko_uuid4();
        $now = ko_utcnow();
        ko_db()->prepare('INSERT INTO story_sections (id, title, tag, body, display_order, is_active, created_at, updated_at) VALUES (:id, :t, :tag, :b, :ord, :act, :now, :now2)')
            ->execute([
                ':id' => ko_uuid_db($id),
                ':t' => ko_sanitize_text($b['title'] ?? ''),
                ':tag' => !empty($b['tag']) ? ko_sanitize_text($b['tag']) : null,
                ':b' => ko_sanitize_text($b['body'] ?? ''),
                ':ord' => (int)($b['display_order'] ?? 0),
                ':act' => isset($b['is_active']) ? (!empty($b['is_active']) ? 1 : 0) : 1,
                ':now' => $now,
                ':now2' => $now,
            ]);
        ko_json(['id' => $id], 201);
    }

    if (preg_match('#^/api/v1/admin/story-sections/([a-f0-9\-]+)$#i', $path, $m) && $method === 'DELETE') {
        ko_require_csrf();
        ko_require_permission('content.manage');
        ko_db()->prepare('DELETE FROM story_sections WHERE id = :id')->execute([':id' => ko_uuid_db($m[1])]);
        ko_json(['deleted' => true]);
    }

    if (preg_match('#^/api/v1/admin/festivals/([a-f0-9\-]+)/toggle$#i', $path, $m) && $method === 'POST') {
        ko_require_csrf();
        ko_require_permission('homepage.manage');
        $st = ko_db()->prepare('SELECT is_active FROM festival_themes WHERE id = :id LIMIT 1');
        $st->execute([':id' => ko_uuid_db($m[1])]);
        $cur = $st->fetchColumn();
        if ($cur === false) {
            ko_error(404, 'Festival theme not found.', 'not_found');
        }
        $next = ((int)$cur === 1) ? 0 : 1;
        ko_db()->prepare('UPDATE festival_themes SET is_active = :n, updated_at = :now WHERE id = :id')
            ->execute([':n' => $next, ':now' => ko_utcnow(), ':id' => ko_uuid_db($m[1])]);
        ko_json(['id' => $m[1], 'is_active' => $next === 1]);
    }

    if ($path === '/api/v1/admin/spin-wheel' && $method === 'GET') {
        ko_require_permission('coupons.manage');
        $cfg = ko_db()->query('SELECT * FROM spin_wheel_config LIMIT 1')->fetch() ?: ['is_enabled' => 0, 'title' => 'Spin & Win', 'subtitle' => '', 'max_spins_per_customer' => 1];
        $slices = ko_db()->query('SELECT * FROM spin_wheel_slices ORDER BY display_order ASC')->fetchAll();
        ko_json([
            'is_enabled' => (int)($cfg['is_enabled'] ?? 0) === 1,
            'title' => $cfg['title'] ?? 'Spin & Win',
            'subtitle' => $cfg['subtitle'] ?? '',
            'max_spins_per_customer' => (int)($cfg['max_spins_per_customer'] ?? 1),
            'slices' => array_map(static fn($s) => [
                'id' => ko_uuid_fmt($s['id']),
                'label' => $s['label'],
                'prize_type' => $s['prize_type'],
                'discount_percent' => (float)$s['discount_percent'],
                'reward_note' => $s['reward_note'],
                'color_hex' => $s['color_hex'],
                'weight' => (int)$s['weight'],
                'display_order' => (int)$s['display_order'],
            ], $slices),
        ]);
    }

    return false;
}
