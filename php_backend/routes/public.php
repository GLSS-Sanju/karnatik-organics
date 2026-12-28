<?php
declare(strict_types=1);

/**
 * Public store info, homepage sections, festivals, custom pages, content, contact, newsletter, SEO & media.
 */

function ko_handle_public_routes(string $method, string $path): bool
{
    if ($path === '/api/v1/health' && $method === 'GET') {
        try {
            ko_db()->query('SELECT 1');
            ko_json(['status' => 'ok', 'database' => 'connected']);
        } catch (Throwable) {
            ko_json(['status' => 'degraded', 'database' => 'unreachable'], 503);
        }
    }
    if ($path === '/api/v1/health/live' && $method === 'GET') {
        ko_json(['status' => 'ok']);
    }
    if ($path === '/api/v1/health/ready' && $method === 'GET') {
        $dbOk = true;
        try {
            ko_db()->query('SELECT 1');
        } catch (Throwable) {
            $dbOk = false;
        }
        $storageOk = is_dir(ko_config()['storage_dir']) && is_writable(ko_config()['storage_dir']);
        ko_json(
            ['status' => ($dbOk && $storageOk) ? 'ready' : 'degraded', 'checks' => ['database' => $dbOk ? 'ok' : 'unavailable', 'storage' => $storageOk ? 'ok' : 'unavailable']],
            ($dbOk && $storageOk) ? 200 : 503
        );
    }

    if ($path === '/api/v1/public/store-info' && $method === 'GET') {
        ko_json(ko_serialize_store_info(ko_store_settings()), 200, ['Cache-Control' => 'public, max-age=60']);
    }

    if ($path === '/api/v1/public/home-banners' && $method === 'GET') {
        $s = ko_store_settings();
        $enabled = (int)($s['home_banners_enabled'] ?? 1) === 1;
        $rows = [];
        if ($enabled) {
            $stmt = ko_db()->query('SELECT * FROM home_banners WHERE is_active = 1 ORDER BY display_order ASC, created_at ASC');
            $now = time();
            foreach ($stmt->fetchAll() as $b) {
                if (!empty($b['starts_at']) && strtotime($b['starts_at'] . ' UTC') > $now) {
                    continue;
                }
                if (!empty($b['ends_at']) && strtotime($b['ends_at'] . ' UTC') < $now) {
                    continue;
                }
                $rows[] = [
                    'id' => ko_uuid_fmt($b['id']),
                    'title' => (string)($b['title'] ?? ''),
                    'subtitle' => (string)($b['subtitle'] ?? ''),
                    'cta_label' => (string)($b['cta_label'] ?? ''),
                    'cta_link' => (string)($b['cta_link'] ?? ''),
                    'desktop_image_url' => !empty($b['desktop_image_path']) ? '/media/' . ltrim((string)$b['desktop_image_path'], '/') : null,
                    'mobile_image_url' => !empty($b['mobile_image_path']) ? '/media/' . ltrim((string)$b['mobile_image_path'], '/') : null,
                    'display_order' => (int)($b['display_order'] ?? 0),
                ];
            }
        }
        ko_json([
            'enabled' => $enabled,
            'autoplay_seconds' => (int)($s['home_banner_autoplay_seconds'] ?? 5),
            'show_arrows' => (int)($s['home_banner_show_arrows'] ?? 1) === 1,
            'show_dots' => (int)($s['home_banner_show_dots'] ?? 1) === 1,
            'items' => $rows,
        ]);
    }

    if ($path === '/api/v1/public/ticker' && $method === 'GET') {
        $s = ko_store_settings();
        $enabled = (int)($s['home_ticker_enabled'] ?? 1) === 1;
        $items = [];
        if ($enabled) {
            $stmt = ko_db()->query('SELECT * FROM ticker_items WHERE is_active = 1 ORDER BY display_order ASC');
            foreach ($stmt->fetchAll() as $t) {
                $items[] = [
                    'id' => ko_uuid_fmt($t['id']),
                    'item_type' => $t['item_type'],
                    'text' => (string)($t['text'] ?? ''),
                    'link_url' => (string)($t['link_url'] ?? ''),
                    'coupon_code' => (string)($t['coupon_code'] ?? ''),
                    'display_order' => (int)($t['display_order'] ?? 0),
                ];
            }
        }
        ko_json([
            'enabled' => $enabled,
            'direction' => (string)($s['home_ticker_direction'] ?? 'rtl'),
            'speed_seconds' => (int)($s['home_ticker_speed_seconds'] ?? 28),
            'separator' => (string)($s['home_ticker_separator'] ?? '•'),
            'items' => $items,
        ]);
    }

    if ($path === '/api/v1/public/home-videos' && $method === 'GET') {
        $s = ko_store_settings();
        $enabled = (int)($s['home_videos_enabled'] ?? 1) === 1;
        $items = [];
        if ($enabled) {
            $stmt = ko_db()->query("SELECT * FROM home_videos WHERE is_active = 1 AND status = 'ready' ORDER BY display_order ASC");
            foreach ($stmt->fetchAll() as $v) {
                $items[] = [
                    'id' => ko_uuid_fmt($v['id']),
                    'title' => (string)($v['title'] ?? ''),
                    'caption' => (string)($v['caption'] ?? ''),
                    'mp4_url' => !empty($v['mp4_path']) ? '/media/' . ltrim((string)$v['mp4_path'], '/') : null,
                    'webm_url' => !empty($v['webm_path']) ? '/media/' . ltrim((string)$v['webm_path'], '/') : null,
                    'poster_url' => !empty($v['poster_path']) ? '/media/' . ltrim((string)$v['poster_path'], '/') : null,
                    'product_id' => ko_uuid_fmt($v['product_id'] ?? null),
                    'display_order' => (int)($v['display_order'] ?? 0),
                ];
            }
        }
        ko_json([
            'enabled' => $enabled,
            'visible_count' => (int)($s['home_video_visible_count'] ?? 5),
            'autoplay_seconds' => (int)($s['home_video_autoplay_seconds'] ?? 6),
            'items' => $items,
        ]);
    }

    if ($path === '/api/v1/public/offers' && $method === 'GET') {
        $stmt = ko_db()->query("SELECT code, description, discount_percent, min_order_inr, expires_at FROM coupons WHERE is_active = 1 AND is_promoted = 1 ORDER BY created_at DESC LIMIT 10");
        $out = [];
        $now = time();
        foreach ($stmt->fetchAll() as $c) {
            if (!empty($c['expires_at']) && strtotime($c['expires_at'] . ' UTC') < $now) {
                continue;
            }
            $out[] = [
                'code' => $c['code'],
                'description' => (string)($c['description'] ?? ''),
                'discount_percent' => (float)($c['discount_percent'] ?? 0),
                'min_order_inr' => (float)($c['min_order_inr'] ?? 0),
                'ends_at' => ko_iso_utc($c['expires_at'] ?? null),
            ];
        }
        ko_json($out);
    }

    if ($path === '/api/v1/public/active-festival' && $method === 'GET') {
        $stmt = ko_db()->query('SELECT * FROM festival_themes WHERE is_active = 1 ORDER BY priority DESC, updated_at DESC');
        $now = time();
        foreach ($stmt->fetchAll() as $f) {
            if (!empty($f['starts_at']) && strtotime($f['starts_at'] . ' UTC') > $now) {
                continue;
            }
            if (!empty($f['ends_at']) && strtotime($f['ends_at'] . ' UTC') < $now) {
                continue;
            }
            ko_json([
                'id' => ko_uuid_fmt($f['id']),
                'slug' => $f['slug'],
                'name' => $f['name'],
                'greeting_text' => (string)($f['greeting_text'] ?? ''),
                'primary_color' => (string)$f['primary_color'],
                'accent_color' => (string)$f['accent_color'],
                'surface_tint' => (string)($f['surface_tint'] ?? ''),
                'banner_bg_color' => (string)($f['banner_bg_color'] ?? ''),
                'banner_text_color' => (string)($f['banner_text_color'] ?? ''),
                'effect_type' => (string)$f['effect_type'],
                'effect_intensity' => (string)($f['effect_intensity'] ?? 'medium'),
                'snow_pile_enabled' => (int)($f['snow_pile_enabled'] ?? 0) === 1,
                'corner_art' => (string)($f['corner_art'] ?? 'none'),
                'banner_image_url' => !empty($f['banner_image_path']) ? '/media/' . ltrim((string)$f['banner_image_path'], '/') : null,
                'offer_label' => (string)($f['offer_label'] ?? ''),
                'offer_link' => (string)($f['offer_link'] ?? ''),
            ]);
        }
        ko_json(null);
    }

    if ($path === '/api/v1/public/pages/menu' && $method === 'GET') {
        $stmt = ko_db()->query("SELECT slug, title, menu_label, menu_order FROM custom_pages WHERE status = 'published' AND show_in_menu = 1 ORDER BY menu_order ASC, title ASC");
        ko_json($stmt->fetchAll());
    }

    if (preg_match('#^/api/v1/public/pages/([a-z0-9\-]+)$#', $path, $m) && $method === 'GET') {
        $stmt = ko_db()->prepare("SELECT * FROM custom_pages WHERE slug = :slug AND status = 'published' LIMIT 1");
        $stmt->execute([':slug' => $m[1]]);
        $page = $stmt->fetch();
        if (!$page) {
            ko_error(404, 'Page not found.', 'not_found');
        }
        ko_json([
            'id' => ko_uuid_fmt($page['id']),
            'title' => $page['title'],
            'slug' => $page['slug'],
            'seo_title' => $page['seo_title'],
            'seo_description' => $page['seo_description'],
            'blocks' => ko_json_decode_safe($page['published_blocks_json'] ?? '[]', []),
            'published_at' => ko_iso_utc($page['published_at'] ?? null),
        ]);
    }

    if ($path === '/api/v1/public/ingredients' && $method === 'GET') {
        $stmt = ko_db()->query('SELECT * FROM ingredient_entries WHERE is_active = 1 ORDER BY display_order ASC, created_at ASC');
        $out = array_map(static fn(array $r): array => [
            'id' => ko_uuid_fmt($r['id']),
            'title' => $r['title'],
            'subtitle' => $r['subtitle'],
            'description' => $r['description'],
            'benefits' => $r['benefits'],
            'product_id' => ko_uuid_fmt($r['product_id'] ?? null),
            'display_order' => (int)$r['display_order'],
            'is_active' => true,
        ], $stmt->fetchAll());
        ko_json($out);
    }

    if ($path === '/api/v1/public/story-sections' && $method === 'GET') {
        $stmt = ko_db()->query('SELECT * FROM story_sections WHERE is_active = 1 ORDER BY display_order ASC, created_at ASC');
        $out = array_map(static fn(array $r): array => [
            'id' => ko_uuid_fmt($r['id']),
            'title' => $r['title'],
            'tag' => $r['tag'],
            'body' => $r['body'],
            'display_order' => (int)$r['display_order'],
            'is_active' => true,
        ], $stmt->fetchAll());
        ko_json($out);
    }

    if ($path === '/api/v1/public/spin-wheel' && $method === 'GET') {
        $cfg = ko_db()->query('SELECT * FROM spin_wheel_config LIMIT 1')->fetch();
        if (!$cfg || (int)$cfg['is_enabled'] !== 1) {
            ko_json(['enabled' => false, 'slices' => []]);
        }
        $slices = ko_db()->query('SELECT id, label, prize_type, color_hex, display_order FROM spin_wheel_slices WHERE is_active = 1 ORDER BY display_order ASC')->fetchAll();
        if (count($slices) < 4) {
            ko_json(['enabled' => false, 'slices' => []]);
        }
        ko_json([
            'enabled' => true,
            'title' => $cfg['title'] ?? 'Spin & Win',
            'subtitle' => $cfg['subtitle'] ?? '',
            'max_spins_per_customer' => (int)($cfg['max_spins_per_customer'] ?? 1),
            'slices' => array_map(static fn(array $s): array => [
                'id' => ko_uuid_fmt($s['id']),
                'label' => $s['label'],
                'prize_type' => $s['prize_type'],
                'color_hex' => $s['color_hex'],
                'display_order' => (int)$s['display_order'],
            ], $slices),
        ]);
    }

    if ($path === '/api/v1/public/contact' && $method === 'POST') {
        ko_require_csrf();
        ko_rate_limit('contact_submit', ko_client_ip(), 5, 600);
        $b = ko_json_body();
        $name = ko_sanitize_text($b['name'] ?? '');
        $email = strtolower(trim((string)($b['email'] ?? '')));
        $phone = ko_sanitize_text($b['phone'] ?? '');
        $subject = ko_sanitize_text($b['subject'] ?? 'Customer Inquiry');
        $message = ko_sanitize_text($b['message'] ?? '');
        if (strlen($name) < 2 || !filter_var($email, FILTER_VALIDATE_EMAIL) || strlen($message) < 5) {
            ko_error(422, 'Provide valid name, email, and message.', 'validation_error');
        }
        $stmt = ko_db()->prepare(
            'INSERT INTO contact_messages (id, name, email, phone, subject, message, status, created_at)
             VALUES (:id, :name, :email, :phone, :subject, :msg, :status, :now)'
        );
        $stmt->execute([
            ':id' => ko_uuid_db(ko_uuid4()),
            ':name' => ko_encrypt_pii($name),
            ':email' => ko_encrypt_pii($email),
            ':phone' => $phone !== '' ? ko_encrypt_pii($phone) : null,
            ':subject' => substr($subject, 0, 160),
            ':msg' => substr($message, 0, 4000),
            ':status' => 'new',
            ':now' => ko_utcnow(),
        ]);
        $storeEmail = (string)(ko_store_settings()['business_email'] ?? '');
        if ($storeEmail !== '') {
            ko_send_email_if_configured($storeEmail, 'Contact Inquiry: ' . $subject, "From: {$name} <{$email}>\nPhone: {$phone}\n\n{$message}");
        }
        ko_json(['received' => true, 'message' => 'Thank you. Your message has been sent.'], 201);
    }

    if ($path === '/api/v1/public/newsletter' && $method === 'POST') {
        ko_require_csrf();
        ko_rate_limit('newsletter', ko_client_ip(), 5, 600);
        $b = ko_json_body();
        $email = strtolower(trim((string)($b['email'] ?? '')));
        if (!filter_var($email, FILTER_VALIDATE_EMAIL)) {
            ko_error(422, 'Enter a valid email address.', 'validation_error');
        }
        $hash = ko_hash_lookup_key($email, 'newsletter');
        $exists = ko_db()->prepare('SELECT id FROM newsletter_subscribers WHERE email_hash = :h LIMIT 1');
        $exists->execute([':h' => $hash]);
        if (!$exists->fetch()) {
            $ins = ko_db()->prepare('INSERT INTO newsletter_subscribers (id, email, email_hash, created_at) VALUES (:id, :e, :h, :now)');
            $ins->execute([':id' => ko_uuid_db(ko_uuid4()), ':e' => ko_encrypt_pii($email), ':h' => $hash, ':now' => ko_utcnow()]);
        }
        ko_json(['subscribed' => true], 201);
    }

    if ($path === '/robots.txt' && $method === 'GET') {
        $base = ko_config()['public_base_url'];
        header('Content-Type: text/plain; charset=utf-8');
        echo "User-agent: *\nAllow: /\nDisallow: /admin/\nDisallow: /api/\nSitemap: {$base}/sitemap.xml\n";
        exit;
    }

    if ($path === '/sitemap.xml' && $method === 'GET') {
        $base = rtrim(ko_config()['public_base_url'], '/');
        header('Content-Type: application/xml; charset=utf-8');
        $urls = ['/', '/shop', '/about', '/ingredients', '/contact', '/terms', '/privacy', '/refund-policy'];
        echo '<?xml version="1.0" encoding="UTF-8"?>' . "\n";
        echo '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' . "\n";
        foreach ($urls as $u) {
            echo "  <url><loc>" . htmlspecialchars($base . $u, ENT_XML1) . "</loc></url>\n";
        }
        try {
            $prods = ko_db()->query('SELECT slug FROM products WHERE is_active = 1')->fetchAll(PDO::FETCH_COLUMN);
            foreach ($prods as $slug) {
                echo "  <url><loc>" . htmlspecialchars($base . '/products/' . $slug, ENT_XML1) . "</loc></url>\n";
            }
        } catch (Throwable) {
        }
        echo '</urlset>';
        exit;
    }

    if (str_starts_with($path, '/media/') && $method === 'GET') {
        $rel = ltrim(substr($path, 7), '/');
        if ($rel === '' || str_contains($rel, '..') || str_contains($rel, '\\')) {
            ko_error(400, 'Invalid media path.', 'bad_path');
        }
        $baseUploads = realpath(ko_config()['storage_dir'] . '/uploads');
        if ($baseUploads === false) {
            ko_error(404, 'Media not found.', 'not_found');
        }
        $candidate = realpath($baseUploads . '/' . $rel);
        if ($candidate === false || !str_starts_with($candidate, $baseUploads) || !is_file($candidate)) {
            ko_error(404, 'Media not found.', 'not_found');
        }
        $finfo = new finfo(FILEINFO_MIME_TYPE);
        $mime = (string)$finfo->file($candidate) ?: 'application/octet-stream';
        header('Content-Type: ' . $mime);
        header('X-Content-Type-Options: nosniff');
        header('Cache-Control: public, max-age=86400');
        header('Content-Length: ' . (string)filesize($candidate));
        readfile($candidate);
        exit;
    }

    return false;
}
