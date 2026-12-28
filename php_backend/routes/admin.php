<?php 

       declare(strict_types=1);

/**
 * Isolated Administrator Console API routes (/api/v1/admin/*) with dynamic RBAC,
 * super_admin locks (theme colours, branding, DB backups), content CRUD & CSV reports.
 */

function ko_php_backup_create(string $triggerType = 'manual', ?string $actorUid = null, bool $sendEmail = true, ?string $recipientOverride = null): array
{
    $db = ko_db();
    $cfg = ko_config();
    $s = ko_store_settings();
    $engine = ko_db_is_sqlite() ? 'sqlite' : 'mysql';
    $stamp = gmdate('Ymd_His');
    $short = bin2hex(random_bytes(4));
    $filename = "karnatik_backup_{$stamp}_{$short}.sql.gz";
    $dir = rtrim($cfg['backup_dir'], '/\\');
    if (!is_dir($dir)) {
        @mkdir($dir, 0700, true);
    }
    $dest = $dir . '/' . $filename;

    $gz = @gzopen($dest, 'wb6');
    if ($gz === false) {
        return ['status' => 'failed', 'error_message' => 'Cannot open backup archive for writing.'];
    }
    try {
        gzwrite($gz, "-- Karnatik Organics PHP SQL Backup ({$stamp} UTC, engine={$engine})\n");
        if ($engine === 'sqlite') {
            $tables = $db->query("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")->fetchAll(PDO::FETCH_COLUMN);
        } else {
            gzwrite($gz, "SET FOREIGN_KEY_CHECKS=0;\n");
            $tables = $db->query('SHOW TABLES')->fetchAll(PDO::FETCH_COLUMN);
        }
        foreach ($tables as $tbl) {
            $tblSafe = str_replace('`', '', (string)$tbl);
            $q = $engine === 'sqlite' ? '"' . str_replace('"', '""', $tblSafe) . '"' : '`' . $tblSafe . '`';
            $rows = $db->query("SELECT * FROM {$q}")->fetchAll(PDO::FETCH_ASSOC);
            foreach ($rows as $row) {
                $cols = [];
                $vals = [];
                foreach ($row as $col => $val) {
                    $cSafe = $engine === 'sqlite' ? '"' . str_replace('"', '""', (string)$col) . '"' : '`' . str_replace('`', '', (string)$col) . '`';
                    $cols[] = $cSafe;
                    $vals[] = $val === null ? 'NULL' : $db->quote((string)$val);
                }
                gzwrite($gz, "INSERT INTO {$q} (" . implode(', ', $cols) . ") VALUES (" . implode(', ', $vals) . ");\n");
            }
        }
        if ($engine !== 'sqlite') {
            gzwrite($gz, "SET FOREIGN_KEY_CHECKS=1;\n");
        }
        gzclose($gz);
        @chmod($dest, 0600);
        $size = (int)filesize($dest);
        $sha = (string)hash_file('sha256', $dest);
        $status = 'completed';
        $errMsg = null;
    } catch (Throwable $e) {
        @gzclose($gz);
        @unlink($dest);
        $size = 0;
        $sha = '';
        $status = 'failed';
        $errMsg = substr($e->getMessage(), 0, 400);
    }

    $targetEmail = trim((string)($recipientOverride ?: ($s['backup_recipient_email'] ?? '')));
    $emailSent = false;
    $emailNote = null;
    if ($status === 'completed' && $sendEmail && $targetEmail !== '') {
        $maxAttach = 18 * 1024 * 1024;
        $atts = [];
        $body = "Backup trigger: {$triggerType}\nEngine: {$engine}\nFile: {$filename}\nSize: {$size} bytes\nSHA-256: {$sha}\n\nSecurity note: Restoring encrypted data requires your matching SECRET_KEY.";
        if ($size <= $maxAttach && is_file($dest)) {
            $atts[] = ['filename' => $filename, 'content' => (string)file_get_contents($dest), 'mime' => 'application/gzip'];
        } else {
            $body .= "\n\nArchive exceeds 18 MB Gmail limit. Download from Admin Console -> Settings -> Database Backups.";
        }
        $res = ko_send_email_if_configured($targetEmail, "Karnatik Organics — {$triggerType} DB Backup ({$stamp})", $body, $atts, 30);
        $emailSent = (bool)($res['delivered'] ?? false);
        $emailNote = $emailSent ? (empty($atts) ? 'summary_only_large_file' : 'attached') : (string)($res['reason'] ?? 'not_sent');
    }

    $id = ko_uuid4();
    $now = ko_utcnow();
    $db->prepare(
        'INSERT INTO backup_runs (id, trigger_type, engine, filename, file_size_bytes, sha256_checksum, status, email_sent, email_recipient, email_note, error_message, created_by_user_id, created_at)
         VALUES (:id, :tr, :eng, :fn, :sz, :sha, :st, :es, :er, :en, :em, :uid, :now)'
    )->execute([
        ':id' => ko_uuid_db($id),
        ':tr' => $triggerType === 'scheduled' ? 'scheduled' : 'manual',
        ':eng' => $engine,
        ':fn' => $filename,
        ':sz' => $size,
        ':sha' => $sha,
        ':st' => $status,
        ':es' => $emailSent ? 1 : 0,
        ':er' => $targetEmail !== '' ? ko_encrypt_pii($targetEmail) : null,
        ':en' => $emailNote,
        ':em' => $errMsg,
        ':uid' => $actorUid ? ko_uuid_db($actorUid) : null,
        ':now' => $now,
    ]);
    if ($status === 'completed') {
        $db->prepare('UPDATE store_settings SET backup_last_run_at = :now WHERE id = 1')->execute([':now' => $now]);
        $keep = max(1, (int)($s['backup_retention_count'] ?? 6));
        $all = $db->query('SELECT id, filename FROM backup_runs ORDER BY created_at DESC')->fetchAll();
        foreach (array_slice($all, $keep) as $old) {
            @unlink($dir . '/' . basename((string)$old['filename']));
            $db->prepare('DELETE FROM backup_runs WHERE id = :id')->execute([':id' => $old['id']]);
        }
    }
    return [
        'id' => $id,
        'trigger_type' => $triggerType === 'scheduled' ? 'scheduled' : 'manual',
        'engine' => $engine,
        'filename' => $filename,
        'file_size_bytes' => $size,
        'sha256_checksum' => $sha,
        'status' => $status,
        'email_sent' => $emailSent,
        'email_recipient' => $targetEmail !== '' ? $targetEmail : null,
        'email_note' => $emailNote,
        'error_message' => $errMsg,
        'created_at' => ko_iso_utc($now),
    ];
}

function ko_handle_admin_routes(string $method, string $path): bool
{
    if (!str_starts_with($path, '/api/v1/admin/')) {
        return false;
    }

    if ($path === '/api/v1/admin/auth/me' && $method === 'GET') {
        $a = ko_current_admin(true);
        ko_json([
            'id' => ko_uuid_fmt($a['user_id']),
            'email' => $a['email_plain'],
            'full_name' => $a['full_name_plain'],
            'username' => $a['username_plain'],
            'role' => $a['role_name'],
            'permissions' => $a['permissions'],
            'totp_enabled' => (int)$a['totp_enabled'] === 1,
        ]);
    }

    if ($path === '/api/v1/admin/auth/logout' && $method === 'POST') {
        ko_require_csrf();
        if (!empty($_COOKIE[KO_ADMIN_COOKIE])) {
            $th = ko_hash_token((string)$_COOKIE[KO_ADMIN_COOKIE]);
            ko_db()->prepare('UPDATE user_sessions SET revoked_at = :now WHERE token_hash = :th')->execute([':now' => ko_utcnow(), ':th' => $th]);
            ko_clear_cookie(KO_ADMIN_COOKIE, true);
        }
        ko_json(['logged_out' => true]);
    }

    if ($path === '/api/v1/admin/dashboard' && $method === 'GET') {
        ko_current_admin(true);
        $db = ko_db();
        $totalOrders = (int)$db->query('SELECT COUNT(*) FROM orders')->fetchColumn();
        $totalRevenue = (float)$db->query("SELECT COALESCE(SUM(total_inr), 0) FROM orders WHERE status != 'cancelled'")->fetchColumn();
        $totalCustomers = (int)$db->query("SELECT COUNT(*) FROM users WHERE user_type = 'customer'")->fetchColumn();
        $lowStock = (int)$db->query('SELECT COUNT(*) FROM products p LEFT JOIN inventory i ON i.product_id = p.id WHERE p.is_active = 1 AND COALESCE(i.available_quantity, 0) <= COALESCE(i.low_stock_threshold, 5)')->fetchColumn();
        $recent = $db->query('SELECT id, order_number, status, payment_status, total_inr, created_at FROM orders ORDER BY created_at DESC LIMIT 10')->fetchAll();
        ko_json([
            'total_orders' => $totalOrders,
            'total_revenue_inr' => round($totalRevenue, 2),
            'total_customers' => $totalCustomers,
            'low_stock_count' => $lowStock,
            'recent_orders' => array_map(static fn($o) => [
                'id' => ko_uuid_fmt($o['id']),
                'order_number' => $o['order_number'],
                'order_status' => $o['status'],
                'status' => $o['status'],
                'payment_status' => $o['payment_status'],
                'total_inr' => (float)$o['total_inr'],
                'created_at' => ko_iso_utc($o['created_at']),
            ], $recent),
        ]);
    }

    // Settings, Branding (super_admin only), & GST
    if ($path === '/api/v1/admin/settings' && $method === 'GET') {
        ko_require_permission('settings.manage');
        ko_json(ko_serialize_store_info(ko_store_settings()));
    }

    if ($path === '/api/v1/admin/settings' && $method === 'PATCH') {
        ko_require_csrf();
        $a = ko_require_permission('settings.manage');
        $b = ko_json_body();
        $allowedFields = [
            'business_name', 'business_email', 'business_phone', 'whatsapp_number', 'business_address',
            'shipping_fee_inr', 'free_shipping_threshold_inr', 'cod_enabled', 'upi_manual_enabled', 'upi_vpa',
            'upi_payee_name', 'newsletter_enabled', 'google_maps_embed_url', 'reservation_hold_minutes',
            'crm_reminder_min_days', 'crm_reminder_max_days', 'ntfy_topic_url', 'promo_banner_enabled',
            'promo_banner_text', 'support_hours', 'support_notes', 'tagline',
        ];
        $sets = ['updated_at = :now'];
        $params = [':now' => ko_utcnow()];
        foreach ($allowedFields as $f) {
            if (array_key_exists($f, $b)) {
                $val = $b[$f];
                if (is_bool($val)) {
                    $val = $val ? 1 : 0;
                } elseif (is_string($val)) {
                    $val = ko_sanitize_text($val);
                }
                $sets[] = "$f = :$f";
                $params[":$f"] = $val;
            }
        }
        ko_db()->prepare('UPDATE store_settings SET ' . implode(', ', $sets) . ' WHERE id = 1')->execute($params);
        ko_write_audit_log('settings.update', 'store_settings', '1', $a['user_id'], $a['role_name']);
        ko_json(ko_serialize_store_info(ko_store_settings()));
    }

    if ($path === '/api/v1/admin/settings/branding' && $method === 'PATCH') {
        ko_require_csrf();
        $a = ko_require_super_admin();
        $b = ko_json_body();
        $sets = ['branding_version = branding_version + 1', 'updated_at = :now'];
        $params = [':now' => ko_utcnow()];
        foreach (['brand_primary_hex', 'brand_hover_hex'] as $k) {
            if (isset($b[$k]) && preg_match('/^#[0-9a-fA-F]{6}$/', (string)$b[$k])) {
                $sets[] = "$k = :$k";
                $params[":$k"] = strtoupper((string)$b[$k]);
            }
        }
        if (isset($b['tagline'])) {
            $sets[] = 'tagline = :tagline';
            $params[':tagline'] = ko_sanitize_text((string)$b['tagline']);
        }
        ko_db()->prepare('UPDATE store_settings SET ' . implode(', ', $sets) . ' WHERE id = 1')->execute($params);
        ko_write_audit_log('branding.update', 'store_settings', '1', $a['user_id'], $a['role_name']);
        ko_json(ko_serialize_store_info(ko_store_settings()));
    }

    if ($path === '/api/v1/admin/settings/gst' && $method === 'PATCH') {
        ko_require_csrf();
        $a = ko_require_permission('settings.manage');
        $b = ko_json_body();
        ko_db()->prepare(
            'UPDATE store_settings SET gst_enabled = :ge, gstin = :gstin, business_state = :bs, default_gst_percent = :dg, gst_price_mode = :gm, invoice_prefix = :ip, updated_at = :now WHERE id = 1'
        )->execute([
            ':ge' => !empty($b['gst_enabled']) ? 1 : 0,
            ':gstin' => strtoupper(trim((string)($b['gstin'] ?? ''))),
            ':bs' => ko_sanitize_text($b['business_state'] ?? 'Karnataka'),
            ':dg' => max(0.0, min(100.0, (float)($b['default_gst_percent'] ?? 18.0))),
            ':gm' => in_array(($b['gst_price_mode'] ?? 'inclusive'), ['inclusive', 'exclusive'], true) ? $b['gst_price_mode'] : 'inclusive',
            ':ip' => substr(preg_replace('/[^A-Za-z0-9\-]/', '', (string)($b['invoice_prefix'] ?? 'KO-INV')) ?: 'KO-INV', 0, 16),
            ':now' => ko_utcnow(),
        ]);
        ko_write_audit_log('gst.update', 'store_settings', '1', $a['user_id'], $a['role_name']);
        ko_json(ko_serialize_store_info(ko_store_settings()));
    }

    // Products & Categories
    if ($path === '/api/v1/admin/products' && $method === 'GET') {
        $a = ko_require_permission('products.read');
        $includeCost = ($a['role_name'] === 'super_admin');
        $rows = ko_db()->query('SELECT p.*, c.name AS category_name, c.slug AS category_slug, COALESCE(i.available_quantity, 0) AS available_quantity, COALESCE(i.low_stock_threshold, 5) AS low_stock_threshold FROM products p INNER JOIN categories c ON c.id = p.category_id LEFT JOIN inventory i ON i.product_id = p.id ORDER BY p.created_at DESC')->fetchAll();
        $ids = array_column($rows, 'id');
        $imgMap = ko_load_product_images_map($ids);
        $vidMap = ko_load_product_videos_map($ids);
        ko_json(array_map(static fn($r) => ko_serialize_product($r, $imgMap[$r['id']] ?? [], $vidMap[$r['id']] ?? [], $includeCost), $rows));
    }

    if ($path === '/api/v1/admin/orders' && $method === 'GET') {
        ko_require_permission('orders.read');
        $rows = ko_db()->query('SELECT * FROM orders ORDER BY created_at DESC LIMIT 100')->fetchAll();
        ko_json(array_map(static fn($o) => [
            'id' => ko_uuid_fmt($o['id']),
            'order_number' => $o['order_number'],
            'order_status' => $o['status'],
            'status' => $o['status'],
            'payment_status' => $o['payment_status'],
            'payment_method' => $o['payment_method'],
            'subtotal_inr' => (float)$o['subtotal_inr'],
            'gst_total_inr' => (float)($o['total_gst_inr'] ?? 0),
            'total_inr' => (float)$o['total_inr'],
            'customer_email' => ko_decrypt_pii($o['customer_email_snapshot'] ?? null),
            'customer_phone' => ko_decrypt_pii($o['customer_mobile_snapshot'] ?? null),
            'created_at' => ko_iso_utc($o['created_at']),
        ], $rows));
    }

    if (preg_match('#^/api/v1/admin/orders/([a-f0-9\-]+)/status$#i', $path, $m) && $method === 'PATCH') {
        ko_require_csrf();
        $a = ko_require_permission('orders.update');
        $b = ko_json_body();
        $newStatus = strtolower(trim((string)($b['order_status'] ?? $b['status'] ?? '')));
        if (!in_array($newStatus, ['order_placed', 'order_confirmed', 'processing', 'shipped', 'out_for_delivery', 'delivered', 'cancelled'], true)) {
            ko_error(422, 'Invalid order status.', 'validation_error');
        }
        ko_db()->prepare('UPDATE orders SET status = :st, updated_at = :now WHERE id = :id')
            ->execute([':st' => $newStatus, ':now' => ko_utcnow(), ':id' => ko_uuid_db($m[1])]);
        ko_write_audit_log('order.status_update', 'order', $m[1], $a['user_id'], $a['role_name'], ['status' => $newStatus]);
        ko_json(['updated' => true, 'order_status' => $newStatus]);
    }

    if ($path === '/api/v1/admin/customers' && $method === 'GET') {
        ko_require_permission('customers.read');
        $rows = ko_db()->query("SELECT u.id, u.email, u.is_active, u.created_at, cp.full_name, cp.mobile_number, cp.username FROM users u LEFT JOIN customer_profiles cp ON cp.user_id = u.id WHERE u.user_type = 'customer' ORDER BY u.created_at DESC LIMIT 200")->fetchAll();
        ko_json(array_map(static fn($c) => [
            'id' => ko_uuid_fmt($c['id']),
            'email' => ko_decrypt_pii($c['email']),
            'full_name' => ko_decrypt_pii($c['full_name'] ?? ''),
            'mobile_number' => ko_decrypt_pii($c['mobile_number'] ?? null),
            'username' => ko_decrypt_pii($c['username'] ?? null),
            'is_active' => (int)$c['is_active'] === 1,
            'created_at' => ko_iso_utc($c['created_at']),
        ], $rows));
    }

    if ($path === '/api/v1/admin/coupons' && $method === 'GET') {
        ko_require_permission('coupons.manage');
        ko_json(ko_db()->query('SELECT * FROM coupons ORDER BY created_at DESC')->fetchAll());
    }

    // Ingredients & Our Story CRUD
    if ($path === '/api/v1/admin/ingredients' && $method === 'GET') {
        ko_require_permission('content.manage');
        $rows = ko_db()->query('SELECT * FROM ingredient_entries ORDER BY display_order ASC, created_at ASC')->fetchAll();
        ko_json(array_map(static fn($r) => [
            'id' => ko_uuid_fmt($r['id']),
            'title' => $r['title'],
            'subtitle' => $r['subtitle'],
            'description' => $r['description'],
            'benefits' => $r['benefits'],
            'product_id' => ko_uuid_fmt($r['product_id'] ?? null),
            'display_order' => (int)$r['display_order'],
            'is_active' => (int)$r['is_active'] === 1,
        ], $rows));
    }

    if ($path === '/api/v1/admin/ingredients' && $method === 'POST') {
        ko_require_csrf();
        $a = ko_require_permission('content.manage');
        $b = ko_json_body();
        $id = ko_uuid4();
        $now = ko_utcnow();
        ko_db()->prepare(
            'INSERT INTO ingredient_entries (id, title, subtitle, description, benefits, product_id, display_order, is_active, created_at, updated_at)
             VALUES (:id, :t, :st, :d, :ben, :pid, :ord, :act, :now, :now2)'
        )->execute([
            ':id' => ko_uuid_db($id),
            ':t' => ko_sanitize_text($b['title'] ?? ''),
            ':st' => !empty($b['subtitle']) ? ko_sanitize_text($b['subtitle']) : null,
            ':d' => ko_sanitize_text($b['description'] ?? ''),
            ':ben' => !empty($b['benefits']) ? ko_sanitize_text($b['benefits']) : null,
            ':pid' => !empty($b['product_id']) ? ko_uuid_db((string)$b['product_id']) : null,
            ':ord' => (int)($b['display_order'] ?? 0),
            ':act' => isset($b['is_active']) ? (!empty($b['is_active']) ? 1 : 0) : 1,
            ':now' => $now,
            ':now2' => $now,
        ]);
        ko_write_audit_log('ingredient.create', 'ingredient_entry', $id, $a['user_id'], $a['role_name']);
        ko_json(['id' => $id], 201);
    }

    if ($path === '/api/v1/admin/our-story' && $method === 'GET') {
        ko_require_permission('content.manage');
        $s = ko_store_settings();
        ko_json([
            'our_story_heading' => $s['our_story_heading'] ?: 'Made slowly. Chosen thoughtfully.',
            'our_story_body' => $s['our_story_body'] ?: '',
            'our_story_mission' => $s['our_story_mission'] ?: '',
            'our_story_vision' => $s['our_story_vision'] ?: '',
        ]);
    }

    if ($path === '/api/v1/admin/our-story' && $method === 'PATCH') {
        ko_require_csrf();
        $a = ko_require_permission('content.manage');
        $b = ko_json_body();
        ko_db()->prepare(
            'UPDATE store_settings SET our_story_heading = :h, our_story_body = :b, our_story_mission = :m, our_story_vision = :v, updated_at = :now WHERE id = 1'
        )->execute([
            ':h' => ko_sanitize_text($b['our_story_heading'] ?? ''),
            ':b' => ko_sanitize_text($b['our_story_body'] ?? ''),
            ':m' => ko_sanitize_text($b['our_story_mission'] ?? ''),
            ':v' => ko_sanitize_text($b['our_story_vision'] ?? ''),
            ':now' => ko_utcnow(),
        ]);
        ko_write_audit_log('our_story.update', 'store_settings', '1', $a['user_id'], $a['role_name']);
        ko_json(['updated' => true]);
    }

    if ($path === '/api/v1/admin/story-sections' && $method === 'GET') {
        ko_require_permission('content.manage');
        $rows = ko_db()->query('SELECT * FROM story_sections ORDER BY display_order ASC, created_at ASC')->fetchAll();
        ko_json(array_map(static fn($r) => [
            'id' => ko_uuid_fmt($r['id']),
            'title' => $r['title'],
            'tag' => $r['tag'],
            'body' => $r['body'],
            'display_order' => (int)$r['display_order'],
            'is_active' => (int)$r['is_active'] === 1,
        ], $rows));
    }

    if ($path === '/api/v1/admin/festivals' && $method === 'GET') {
        ko_require_permission('homepage.manage');
        ko_json(ko_db()->query('SELECT * FROM festival_themes ORDER BY priority DESC, name ASC')->fetchAll());
    }

    if ($path === '/api/v1/admin/audit-logs' && $method === 'GET') {
        ko_require_permission('audit.read');
        $rows = ko_db()->query('SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT 100')->fetchAll();
        ko_json(array_map(static fn($l) => [
            'id' => ko_uuid_fmt($l['id']),
            'action' => $l['action'],
            'actor_role' => $l['actor_role'],
            'resource_type' => $l['resource_type'],
            'resource_id' => $l['resource_id'],
            'ip_address' => $l['ip_address'],
            'created_at' => ko_iso_utc($l['created_at']),
        ], $rows));
    }

    if ($path === '/api/v1/admin/contact-messages' && $method === 'GET') {
        ko_require_permission('settings.manage');
        $rows = ko_db()->query('SELECT * FROM contact_messages ORDER BY created_at DESC LIMIT 50')->fetchAll();
        ko_json(array_map(static fn($m) => [
            'id' => ko_uuid_fmt($m['id']),
            'name' => ko_decrypt_pii($m['name']),
            'email' => ko_decrypt_pii($m['email']),
            'phone' => ko_decrypt_pii($m['phone'] ?? null),
            'subject' => $m['subject'],
            'message' => $m['message'],
            'status' => $m['status'],
            'created_at' => ko_iso_utc($m['created_at']),
        ], $rows));
    }

    // CSV Report Export (formula-safe, zero Composer needed)
    if ($path === '/api/v1/admin/reports/export' && $method === 'GET') {
        ko_require_permission('reports.read');
        header('Content-Type: text/csv; charset=utf-8');
        header('Content-Disposition: attachment; filename="karnatik-orders-report.csv"');
        header('X-Content-Type-Options: nosniff');
        $out = fopen('php://output', 'w');
        fputcsv($out, ['Order Number', 'Status', 'Payment', 'Subtotal INR', 'GST INR', 'Total INR', 'Created UTC']);
        $rows = ko_db()->query('SELECT order_number, status, payment_status, subtotal_inr, total_gst_inr, total_inr, created_at FROM orders ORDER BY created_at DESC')->fetchAll();
        foreach ($rows as $r) {
            fputcsv($out, array_map('ko_csv_safe', array_values($r)));
        }
        fclose($out);
        exit;
    }

    // Super-Admin Monthly Database Backups (0016_db_backups)
    if ($path === '/api/v1/admin/backups/settings' && $method === 'GET') {
        ko_require_super_admin();
        $s = ko_store_settings();
        ko_json([
            'backup_enabled' => (int)($s['backup_enabled'] ?? 0) === 1,
            'backup_day_of_month' => (int)($s['backup_day_of_month'] ?? 1),
            'backup_recipient_email' => (string)($s['backup_recipient_email'] ?? ''),
            'backup_retention_count' => (int)($s['backup_retention_count'] ?? 6),
            'backup_last_run_at' => ko_iso_utc($s['backup_last_run_at'] ?? null),
            'smtp_configured' => ko_smtp_configured(),
        ]);
    }

    if ($path === '/api/v1/admin/backups/settings' && $method === 'PATCH') {
        ko_require_csrf();
        $a = ko_require_super_admin();
        $b = ko_json_body();
        $day = max(1, min(28, (int)($b['backup_day_of_month'] ?? 1)));
        $keep = max(1, min(36, (int)($b['backup_retention_count'] ?? 6)));
        $email = trim((string)($b['backup_recipient_email'] ?? ''));
        if ($email !== '' && !filter_var($email, FILTER_VALIDATE_EMAIL)) {
            ko_error(422, 'Enter a valid backup recipient email.', 'validation_error');
        }
        ko_db()->prepare(
            'UPDATE store_settings SET backup_enabled = :en, backup_day_of_month = :day, backup_recipient_email = :em, backup_retention_count = :kp, updated_at = :now WHERE id = 1'
        )->execute([
            ':en' => !empty($b['backup_enabled']) ? 1 : 0,
            ':day' => $day,
            ':em' => $email,
            ':kp' => $keep,
            ':now' => ko_utcnow(),
        ]);
        ko_write_audit_log('backup.settings_update', 'store_settings', '1', $a['user_id'], $a['role_name']);
        ko_json([
            'backup_enabled' => !empty($b['backup_enabled']),
            'backup_day_of_month' => $day,
            'backup_recipient_email' => $email,
            'backup_retention_count' => $keep,
            'backup_last_run_at' => ko_iso_utc(ko_store_settings()['backup_last_run_at'] ?? null),
            'smtp_configured' => ko_smtp_configured(),
        ]);
    }

    if ($path === '/api/v1/admin/backups' && $method === 'GET') {
        ko_require_super_admin();
        $rows = ko_db()->query('SELECT * FROM backup_runs ORDER BY created_at DESC LIMIT 30')->fetchAll();
        ko_json(array_map(static fn($r) => [
            'id' => ko_uuid_fmt($r['id']),
            'trigger_type' => $r['trigger_type'],
            'engine' => $r['engine'],
            'filename' => $r['filename'],
            'file_size_bytes' => (int)$r['file_size_bytes'],
            'sha256_checksum' => (string)$r['sha256_checksum'],
            'status' => $r['status'],
            'email_sent' => (int)$r['email_sent'] === 1,
            'email_recipient' => ko_decrypt_pii($r['email_recipient'] ?? null),
            'email_note' => $r['email_note'],
            'error_message' => $r['error_message'],
            'created_at' => ko_iso_utc($r['created_at']),
        ], $rows));
    }

    if ($path === '/api/v1/admin/backups/run' && $method === 'POST') {
        ko_require_csrf();
        $a = ko_require_super_admin();
        ko_rate_limit('admin_backup_run', $a['user_id'], 5, 900);
        $b = ko_json_body();
        $run = ko_php_backup_create('manual', ko_uuid_fmt($a['user_id']), (bool)($b['send_email'] ?? true), $b['recipient_email'] ?? null);
        ko_write_audit_log('backup.manual_run', 'backup_run', $run['id'], $a['user_id'], $a['role_name']);
        ko_json($run, 201);
    }

    if (preg_match('#^/api/v1/admin/backups/([a-f0-9\-]+)/download$#i', $path, $m) && $method === 'GET') {
        $a = ko_require_super_admin();
        $stmt = ko_db()->prepare('SELECT * FROM backup_runs WHERE id = :id LIMIT 1');
        $stmt->execute([':id' => ko_uuid_db($m[1])]);
        $run = $stmt->fetch();
        if (!$run || $run['status'] !== 'completed') {
            ko_error(404, 'Backup archive not found.', 'not_found');
        }
        $fname = basename((string)$run['filename']);
        $baseDir = realpath(ko_config()['backup_dir']);
        $filePath = ($baseDir !== false) ? realpath($baseDir . '/' . $fname) : false;
        if ($filePath === false || !str_starts_with($filePath, $baseDir) || !is_file($filePath)) {
            ko_error(404, 'Backup file missing.', 'not_found');
        }
        ko_write_audit_log('backup.download', 'backup_run', $m[1], $a['user_id'], $a['role_name']);
        header('Content-Type: application/gzip');
        header('Content-Disposition: attachment; filename="' . $fname . '"');
        header('Cache-Control: no-store, no-cache, must-revalidate');
        header('X-Content-Type-Options: nosniff');
        header('Content-Length: ' . (string)filesize($filePath));
        readfile($filePath);
        exit;
    }

    if (preg_match('#^/api/v1/admin/backups/([a-f0-9\-]+)$#i', $path, $m) && $method === 'DELETE') {
        ko_require_csrf();
        $a = ko_require_super_admin();
        $stmt = ko_db()->prepare('SELECT filename FROM backup_runs WHERE id = :id LIMIT 1');
        $stmt->execute([':id' => ko_uuid_db($m[1])]);
        $run = $stmt->fetch();
        if (!$run) {
            ko_error(404, 'Backup archive not found.', 'not_found');
        }
        @unlink(rtrim(ko_config()['backup_dir'], '/\\') . '/' . basename((string)$run['filename']));
        ko_db()->prepare('DELETE FROM backup_runs WHERE id = :id')->execute([':id' => ko_uuid_db($m[1])]);
        ko_write_audit_log('backup.delete', 'backup_run', $m[1], $a['user_id'], $a['role_name']);
        ko_json(['deleted' => true, 'id' => $m[1]]);
    }

    ko_error(404, 'Admin API route not found.', 'not_found');
}
