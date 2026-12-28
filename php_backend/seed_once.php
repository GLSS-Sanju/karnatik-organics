<?php
declare(strict_types=1);

/**
 * Idempotent CLI-only seeder for Hosty Care PHP + MySQL/MariaDB deployment.
 * Run via cPanel Cron/SSH once after importing deploy/sql/karnatik_organics_mysql.sql:
 *   php /home/<cpanel-user>/php_backend/seed_once.php
 */

if (PHP_SAPI !== 'cli') {
    http_response_code(403);
    exit('CLI only');
}

require_once __DIR__ . '/core/config.php';
require_once __DIR__ . '/core/db.php';
require_once __DIR__ . '/core/crypto.php';

$db = ko_db();
$now = ko_utcnow();

// 1. Store settings singleton (#9C2220 default)
ko_store_settings();
echo "Store settings verified.\n";

// 2. Roles & Permissions
$roles = [
    'super_admin' => 'Owner / full platform access',
    'store_manager' => 'Store manager (configurable permissions)',
    'order_staff' => 'Order & delivery fulfillment desk',
];
$permissions = [
    'products.read' => 'View products',
    'products.write' => 'Create/edit/delete products',
    'inventory.read' => 'View inventory levels',
    'inventory.adjust' => 'Adjust stock quantities',
    'orders.read' => 'View orders',
    'orders.update' => 'Update order statuses & shipping',
    'customers.read' => 'View customer profiles',
    'coupons.manage' => 'Manage coupons & spin wheel',
    'homepage.manage' => 'Manage banners, ticker, videos, festivals & pages',
    'content.manage' => 'Manage Ingredients & Our Story content',
    'reports.read' => 'View reports & CSV exports',
    'investments.manage' => 'Manage investment vs sales ledger',
    'settings.manage' => 'Manage store settings',
    'audit.read' => 'View security audit logs',
    'data.reset' => 'Factory data reset',
    'delivery.otp_override' => 'Delivery OTP override',
];

$roleIds = [];
foreach ($roles as $name => $desc) {
    $st = $db->prepare('SELECT id FROM roles WHERE name = :n LIMIT 1');
    $st->execute([':n' => $name]);
    $id = $st->fetchColumn();
    if (!$id) {
        $id = ko_uuid_db(ko_uuid4());
        $db->prepare('INSERT INTO roles (id, name, description) VALUES (:id, :n, :d)')
            ->execute([':id' => $id, ':n' => $name, ':d' => $desc]);
    }
    $roleIds[$name] = (string)$id;
}

$permIds = [];
foreach ($permissions as $code => $desc) {
    $st = $db->prepare('SELECT id FROM permissions WHERE code = :c LIMIT 1');
    $st->execute([':c' => $code]);
    $id = $st->fetchColumn();
    if (!$id) {
        $id = ko_uuid_db(ko_uuid4());
        $db->prepare('INSERT INTO permissions (id, code, description) VALUES (:id, :c, :d)')
            ->execute([':id' => $id, ':c' => $code, ':d' => $desc]);
    }
    $permIds[$code] = (string)$id;
}

$rolePermMap = [
    'super_admin' => array_keys($permissions),
    'store_manager' => ['products.read', 'products.write', 'inventory.read', 'inventory.adjust', 'orders.read', 'orders.update', 'customers.read', 'coupons.manage', 'homepage.manage', 'content.manage', 'settings.manage'],
    'order_staff' => ['orders.read', 'orders.update', 'inventory.read'],
];
foreach ($rolePermMap as $rName => $codes) {
    foreach ($codes as $code) {
        $check = $db->prepare('SELECT 1 FROM role_permissions WHERE role_id = :r AND permission_id = :p LIMIT 1');
        $check->execute([':r' => $roleIds[$rName], ':p' => $permIds[$code]]);
        if (!$check->fetchColumn()) {
            $db->prepare('INSERT INTO role_permissions (role_id, permission_id) VALUES (:r, :p)')
                ->execute([':r' => $roleIds[$rName], ':p' => $permIds[$code]]);
        }
    }
}
echo "Roles & permissions verified.\n";

// 3. Spin wheel config singleton (off by default)
if (!$db->query('SELECT id FROM spin_wheel_config WHERE id = 1 LIMIT 1')->fetchColumn()) {
    $db->prepare(
        'INSERT INTO spin_wheel_config (id, is_enabled, title, subtitle, max_spins_per_customer, updated_at)
         VALUES (1, 0, :t, :s, 1, :now)'
    )->execute([':t' => 'Spin & Win', ':s' => 'Try your luck for a special offer!', ':now' => $now]);
}

// 4. Initial category & 5 soaps with inventory rows
$catSt = $db->prepare('SELECT id FROM categories WHERE slug = :s LIMIT 1');
$catSt->execute([':s' => 'handmade-soaps']);
$catId = $catSt->fetchColumn();
if (!$catId) {
    $catId = ko_uuid_db(ko_uuid4());
    $db->prepare('INSERT INTO categories (id, name, slug, description, is_active, created_at, updated_at) VALUES (:id, :n, :s, :d, 1, :now, :now2)')
        ->execute([':id' => $catId, ':n' => 'Handmade Soaps', ':s' => 'handmade-soaps', ':d' => 'Small-batch cold-process botanical soaps crafted in Shivamogga.', ':now' => $now, ':now2' => $now]);
}

$soaps = [
    ['KO-CR-100', 'Coconut Radiance', 'coconut-radiance', 'Creamy coconut oil cleansing bar for soft everyday skin.', 149.00, 100],
    ['KO-LM-100', 'Lavender Meadow', 'lavender-meadow', 'Calming lavender botanical soap for gentle evening care.', 169.00, 100],
    ['KO-MG-100', 'Marine Green', 'marine-green', 'Fresh mineral-inspired green clay soap bar.', 159.00, 100],
    ['KO-FR-100', 'French Rose', 'french-rose', 'Mild rose clay handmade bar for balanced hydration.', 179.00, 100],
    ['KO-LF-100', 'Lemon Fresh', 'lemon-fresh', 'Bright citrus-fresh soap for crisp morning cleansing.', 149.00, 100],
];

foreach ($soaps as [$sku, $name, $slug, $short, $price, $grams]) {
    $pSt = $db->prepare('SELECT id FROM products WHERE slug = :s LIMIT 1');
    $pSt->execute([':s' => $slug]);
    if ($pSt->fetchColumn()) {
        continue;
    }
    $pid = ko_uuid_db(ko_uuid4());
    $db->prepare(
        'INSERT INTO products (
            id, category_id, sku, name, slug, short_description, description,
            price_inr, discount_percent, cost_price_inr, gst_percent, hsn_code,
            weight_grams, ingredients, benefits, usage_instructions, storage_instructions,
            is_featured, is_bestseller, is_active, is_placeholder_data, created_at, updated_at
        ) VALUES (
            :id, :cid, :sku, :name, :slug, :short, :desc,
            :price, 0, 70.00, 18.00, \'3401\',
            :grams, :ing, :ben, :use, :stor,
            1, 1, 1, 1, :now, :now2
        )'
    )->execute([
        ':id' => $pid,
        ':cid' => $catId,
        ':sku' => $sku,
        ':name' => $name,
        ':slug' => $slug,
        ':short' => $short,
        ':desc' => $short . ' Update full formulation and pricing from Admin Console -> Products.',
        ':price' => $price,
        ':grams' => $grams,
        ':ing' => 'Saponified botanical oils, purified water, natural extracts.',
        ':ben' => 'Gentle daily cleansing.',
        ':use' => 'Lather gently with water and rinse thoroughly.',
        ':stor' => 'Keep dry on a drained soap dish after each use.',
        ':now' => $now,
        ':now2' => $now,
    ]);
    $db->prepare(
        'INSERT INTO inventory (id, product_id, available_quantity, low_stock_threshold, updated_at)
         VALUES (:id, :pid, 50, 5, :now)'
    )->execute([':id' => ko_uuid_db(ko_uuid4()), ':pid' => $pid, ':now' => $now]);
}
echo "Catalogue & inventory verified.\n";

// 5. Optional bootstrap super_admin from .env (never hardcoded!)
$cfg = ko_config();
$adminEmail = strtolower(trim($cfg['bootstrap_admin_email']));
$adminPass = $cfg['bootstrap_admin_password'];
if ($adminEmail !== '' && $adminPass !== '') {
    $eh = ko_hash_lookup_key($adminEmail, 'email');
    $uSt = $db->prepare('SELECT id FROM users WHERE email_hash = :h LIMIT 1');
    $uSt->execute([':h' => $eh]);
    if (!$uSt->fetchColumn()) {
        $uid = ko_uuid_db(ko_uuid4());
        $uname = 'ko_owner';
        $db->prepare('INSERT INTO users (id, email, email_hash, password_hash, user_type, is_active, created_at, updated_at) VALUES (:id, :e, :eh, :pw, \'admin\', 1, :now, :now2)')
            ->execute([':id' => $uid, ':e' => ko_encrypt_pii($adminEmail), ':eh' => $eh, ':pw' => ko_hash_password($adminPass), ':now' => $now, ':now2' => $now]);
        $db->prepare('INSERT INTO admin_users (id, user_id, role_id, display_name, username, username_hash, totp_enabled, created_at, updated_at) VALUES (:id, :uid, :rid, :dn, :un, :uh, 0, :now, :now2)')
            ->execute([':id' => ko_uuid_db(ko_uuid4()), ':uid' => $uid, ':rid' => $roleIds['super_admin'], ':dn' => 'Karnatik Owner', ':un' => ko_encrypt_pii($uname), ':uh' => ko_hash_lookup_key($uname, 'admin_username'), ':now' => $now, ':now2' => $now]);
        echo "Created bootstrap super_admin ({$adminEmail}).\n";
    } else {
        echo "Bootstrap super_admin already exists.\n";
    }
} else {
    echo "Skipped super_admin creation (BOOTSTRAP_ADMIN_EMAIL / BOOTSTRAP_ADMIN_PASSWORD blank).\n";
}
echo "Seed completed successfully.\n";
