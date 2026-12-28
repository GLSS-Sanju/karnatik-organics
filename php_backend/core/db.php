<?php
declare(strict_types=1);

/**
 * PDO database wrapper supporting MySQL / MariaDB (Hosty Care) and SQLite (local tests).
 */

function ko_db(): PDO
{
    static $pdo = null;
    if ($pdo instanceof PDO) {
        return $pdo;
    }

    $cfg = ko_config();
    $dbUrl = trim((string)$cfg['database_url']);

    if ($dbUrl !== '' && str_starts_with(strtolower($dbUrl), 'sqlite:')) {
        $path = preg_replace('/^sqlite:\/\/\/?/i', '', $dbUrl) ?? '';
        $pdo = new PDO('sqlite:' . $path, null, null, [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            PDO::ATTR_EMULATE_PREPARES => false,
        ]);
        $pdo->exec('PRAGMA foreign_keys = ON;');
        $pdo->exec('PRAGMA busy_timeout = 10000;');
        return $pdo;
    }

    if ($cfg['db_driver'] === 'sqlite') {
        $path = $cfg['db_name'] !== '' ? $cfg['db_name'] : ($cfg['storage_dir'] . '/karnatik.db');
        $pdo = new PDO('sqlite:' . $path, null, null, [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            PDO::ATTR_EMULATE_PREPARES => false,
        ]);
        $pdo->exec('PRAGMA foreign_keys = ON;');
        $pdo->exec('PRAGMA busy_timeout = 10000;');
        return $pdo;
    }

    $host = $cfg['db_host'];
    $port = $cfg['db_port'];
    $dbName = $cfg['db_name'];
    $user = $cfg['db_user'];
    $pass = $cfg['db_password'];

    if ($dbUrl !== '' && str_starts_with(strtolower($dbUrl), 'mysql')) {
        $parsed = parse_url(str_replace('mysql+pymysql://', 'mysql://', $dbUrl));
        if (is_array($parsed)) {
            $host = $parsed['host'] ?? $host;
            $port = (int)($parsed['port'] ?? $port);
            $dbName = ltrim((string)($parsed['path'] ?? $dbName), '/');
            $user = isset($parsed['user']) ? urldecode($parsed['user']) : $user;
            $pass = isset($parsed['pass']) ? urldecode($parsed['pass']) : $pass;
        }
    }

    $dsn = sprintf('mysql:host=%s;port=%d;dbname=%s;charset=utf8mb4', $host, $port, $dbName);
    $pdo = new PDO($dsn, $user, $pass, [
        PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
        PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        PDO::ATTR_EMULATE_PREPARES => false,
    ]);
    $pdo->exec("SET time_zone = '+00:00'");
    return $pdo;
}

function ko_db_is_sqlite(): bool
{
    return ko_db()->getAttribute(PDO::ATTR_DRIVER_NAME) === 'sqlite';
}

function ko_uuid4(): string
{
    $bytes = random_bytes(16);
    $bytes[6] = chr((ord($bytes[6]) & 0x0f) | 0x40);
    $bytes[8] = chr((ord($bytes[8]) & 0x3f) | 0x80);
    return vsprintf('%s%s-%s-%s-%s-%s%s%s', str_split(bin2hex($bytes), 4));
}

function ko_uuid_db(string $uuid): string
{
    // SQLAlchemy stores UUIDs as 32-char lowercase hex in MySQL/SQLite CHAR(32) columns.
    return strtolower(str_replace('-', '', trim($uuid)));
}

function ko_uuid_fmt(?string $raw): ?string
{
    if ($raw === null || $raw === '') {
        return null;
    }
    $clean = strtolower(str_replace('-', '', trim($raw)));
    if (strlen($clean) !== 32) {
        return $raw;
    }
    return substr($clean, 0, 8) . '-' . substr($clean, 8, 4) . '-' . substr($clean, 12, 4)
        . '-' . substr($clean, 16, 4) . '-' . substr($clean, 20, 12);
}

function ko_utcnow(): string
{
    return gmdate('Y-m-d H:i:s');
}

function ko_iso_utc(?string $ts): ?string
{
    if ($ts === null || $ts === '') {
        return null;
    }
    try {
        $dt = new DateTimeImmutable($ts, new DateTimeZone('UTC'));
        return $dt->setTimezone(new DateTimeZone('UTC'))->format('Y-m-d\TH:i:s\Z');
    } catch (Throwable) {
        return $ts;
    }
}

function ko_store_settings(): array
{
    $stmt = ko_db()->query('SELECT * FROM store_settings WHERE id = 1 LIMIT 1');
    $row = $stmt ? $stmt->fetch() : false;
    if ($row) {
        return $row;
    }
    $now = ko_utcnow();
    $insert = ko_db()->prepare(
        'INSERT INTO store_settings (
            id, business_name, tagline, brand_primary_hex, brand_hover_hex, branding_version,
            gst_enabled, gstin, business_state, default_gst_percent, gst_price_mode, invoice_prefix,
            business_email, business_phone, whatsapp_number, business_address,
            shipping_fee_inr, free_shipping_threshold_inr, cod_enabled, upi_manual_enabled,
            upi_vpa, upi_payee_name, newsletter_enabled, google_maps_embed_url,
            reservation_hold_minutes, crm_reminder_min_days, crm_reminder_max_days, ntfy_topic_url,
            promo_banner_enabled, promo_banner_text, promo_offer_percent, promo_offer_code,
            support_hours, support_notes,
            home_banners_enabled, home_banner_autoplay_seconds, home_banner_show_arrows, home_banner_show_dots,
            home_ticker_enabled, home_ticker_direction, home_ticker_speed_seconds, home_ticker_separator,
            home_videos_enabled, home_video_visible_count, home_video_autoplay_seconds,
            backup_enabled, backup_day_of_month, backup_recipient_email, backup_retention_count,
            updated_at
        ) VALUES (
            1, :name, :tagline, :primary, :hover, 2,
            0, \'\', \'Karnataka\', 18.00, \'inclusive\', \'KO-INV\',
            \'Karnatikorganics@gmail.com\', \'+91-7899898719\', \'+91-7899898719\',
            \'118/119, Manohar Layout, Abbalagere 1st Hobli, Basavana Ganguru, Shivamogga, Karnataka 577204, India\',
            60.00, 799.00, 1, 0,
            \'\', \'Karnatik Organics\', 0, \'\',
            15, 10, 25, \'\',
            0, \'\', 0.00, \'\',
            \'Mon-Sat, 9:30 AM - 6:30 PM IST\', \'\',
            1, 5, 1, 1,
            1, \'rtl\', 28, \'•\',
            1, 5, 6,
            0, 1, \'\', 6,
            :now
        )'
    );
    $insert->execute([
        ':name' => 'Karnatik Organics',
        ':tagline' => 'Feel the real. Be the real.',
        ':primary' => '#9C2220',
        ':hover' => '#7E1B19',
        ':now' => $now,
    ]);
    $stmt = ko_db()->query('SELECT * FROM store_settings WHERE id = 1 LIMIT 1');
    return $stmt->fetch() ?: [];
}

function ko_json_decode_safe(?string $raw, mixed $default = []): mixed
{
    if ($raw === null || $raw === '') {
        return $default;
    }
    $decoded = json_decode($raw, true);
    return (json_last_error() === JSON_ERROR_NONE) ? $decoded : $default;
}

function ko_for_update_clause(): string
{
    return ko_db_is_sqlite() ? '' : ' FOR UPDATE';
}
