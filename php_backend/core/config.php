<?php
declare(strict_types=1);

/**
 * Pure PHP 8.1+ configuration loader for Karnatik Organics (zero Composer / zero Python / zero Node).
 * Reads environment variables and optional .env file outside public_html (or php_backend/.env).
 */

function ko_load_dotenv(string $path): void
{
    if (!is_file($path) || !is_readable($path)) {
        return;
    }
    $lines = file($path, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES);
    if ($lines === false) {
        return;
    }
    foreach ($lines as $rawLine) {
        $line = trim($rawLine);
        if ($line === '' || str_starts_with($line, '#')) {
            continue;
        }
        $eqPos = strpos($line, '=');
        if ($eqPos === false) {
            continue;
        }
        $key = trim(substr($line, 0, $eqPos));
        $val = trim(substr($line, $eqPos + 1));
        if ($key === '') {
            continue;
        }
        if ((str_starts_with($val, '"') && str_ends_with($val, '"')) ||
            (str_starts_with($val, "'") && str_ends_with($val, "'"))) {
            $val = substr($val, 1, -1);
        }
        if (getenv($key) === false && !isset($_ENV[$key])) {
            putenv($key . '=' . $val);
            $_ENV[$key] = $val;
        }
    }
}

function ko_env(string $key, string $default = ''): string
{
    if (isset($_ENV[$key]) && $_ENV[$key] !== '') {
        return (string)$_ENV[$key];
    }
    $val = getenv($key);
    return ($val !== false && $val !== '') ? (string)$val : $default;
}

function ko_env_bool(string $key, bool $default = false): bool
{
    $raw = getenv($key);
    if ($raw === false || $raw === '') {
        $raw = $_ENV[$key] ?? null;
    }
    if ($raw === null || $raw === '') {
        return $default;
    }
    $norm = strtolower(trim((string)$raw));
    if (in_array($norm, ['1', 'true', 'yes', 'on'], true)) {
        return true;
    }
    if (in_array($norm, ['0', 'false', 'no', 'off'], true)) {
        return false;
    }
    return $default;
}

function ko_config(): array
{
    static $cfg = null;
    if ($cfg !== null) {
        return $cfg;
    }

    $root = dirname(__DIR__);
    // Load .env from parent folder (recommended outside public_html) or php_backend/.env
    ko_load_dotenv(dirname($root) . '/.env');
    ko_load_dotenv($root . '/.env');

    $appEnv = strtolower(trim(ko_env('APP_ENV', 'production')));
    if (!in_array($appEnv, ['development', 'testing', 'production'], true)) {
        $appEnv = 'production';
    }
    $isProd = ($appEnv === 'production');

    $secretKey = ko_env('SECRET_KEY', '');
    if ($isProd && (strlen($secretKey) < 32 || str_starts_with($secretKey, 'dev-insecure-') || str_contains($secretKey, 'CHANGE_THIS'))) {
        http_response_code(500);
        header('Content-Type: application/json; charset=utf-8');
        echo json_encode([
            'error' => [
                'code' => 'misconfigured_server',
                'message' => 'Server configuration error: set a strong SECRET_KEY (min 32 chars) in .env.',
            ],
        ]);
        exit;
    }
    if ($secretKey === '') {
        $secretKey = 'dev-insecure-local-key-change-before-production';
    }

    $allowMock = !$isProd && ko_env_bool('ALLOW_MOCK_PAYMENTS', false);
    $storageBase = ko_env('STORAGE_DIR', $root . '/storage');
    $publicBase = rtrim(ko_env('PUBLIC_BASE_URL', ''), '/');
    if ($publicBase === '') {
        $scheme = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off') ? 'https' : 'http';
        $host = $_SERVER['HTTP_HOST'] ?? 'localhost';
        $publicBase = $scheme . '://' . $host;
    }

    $corsRaw = ko_env('CORS_ALLOWED_ORIGINS', $publicBase);
    $corsList = array_values(array_filter(array_map(
        static fn(string $o): string => strtolower(rtrim(trim($o), '/')),
        explode(',', $corsRaw)
    )));
    $corsList[] = strtolower($publicBase);
    $corsList = array_values(array_unique($corsList));

    $cfg = [
        'app_env' => $appEnv,
        'is_production' => $isProd,
        'secret_key' => $secretKey,
        'public_base_url' => $publicBase,
        'cors_allowed_origins' => $corsList,
        'cookie_secure' => ko_env_bool('COOKIE_SECURE', $isProd),
        'require_admin_2fa' => getenv('REQUIRE_ADMIN_2FA') !== false ? ko_env_bool('REQUIRE_ADMIN_2FA', false) : false,
        'session_customer_days' => max(1, (int)ko_env('CUSTOMER_SESSION_DAYS', '7')),
        'session_admin_hours' => max(1, (int)ko_env('ADMIN_SESSION_HOURS', '8')),
        'storage_dir' => $storageBase,
        'upload_dir' => ko_env('UPLOAD_DIR', $storageBase . '/uploads/products'),
        'home_upload_dir' => ko_env('HOME_UPLOAD_DIR', $storageBase . '/uploads/home'),
        'backup_dir' => ko_env('BACKUP_DIR', $storageBase . '/backups'),
        'ratelimit_dir' => $storageBase . '/ratelimit',
        // Database (MySQL/MariaDB on Hosty Care; SQLite supported for local tests)
        'database_url' => ko_env('DATABASE_URL', ''),
        'db_driver' => strtolower(ko_env('DB_DRIVER', 'mysql')),
        'db_host' => ko_env('DB_HOST', '127.0.0.1'),
        'db_port' => (int)ko_env('DB_PORT', '3306'),
        'db_name' => ko_env('DB_NAME', 'karnatik_organics'),
        'db_user' => ko_env('DB_USER', ''),
        'db_password' => ko_env('DB_PASSWORD', ''),
        // SMTP (Hosty Care Email or Gmail App Password)
        'smtp_host' => ko_env('SMTP_HOST', ''),
        'smtp_port' => (int)ko_env('SMTP_PORT', '587'),
        'smtp_use_tls' => ko_env_bool('SMTP_USE_TLS', true),
        'smtp_user' => ko_env('SMTP_USER', ''),
        'smtp_password' => ko_env('SMTP_PASSWORD', ''),
        'smtp_from_email' => ko_env('SMTP_FROM_EMAIL', ko_env('SMTP_USER', '')),
        // Razorpay
        'razorpay_key_id' => ko_env('RAZORPAY_KEY_ID', ''),
        'razorpay_key_secret' => ko_env('RAZORPAY_KEY_SECRET', ''),
        'razorpay_webhook_secret' => ko_env('RAZORPAY_WEBHOOK_SECRET', ''),
        'allow_mock_payments' => $allowMock,
        // Shiprocket
        'shiprocket_api_email' => ko_env('SHIPROCKET_API_EMAIL', ''),
        'shiprocket_api_password' => ko_env('SHIPROCKET_API_PASSWORD', ''),
        'shiprocket_webhook_token' => ko_env('SHIPROCKET_WEBHOOK_TOKEN', ''),
        // Bootstrap owner credentials (used only by setup/seed helper)
        'bootstrap_admin_email' => ko_env('BOOTSTRAP_ADMIN_EMAIL', ''),
        'bootstrap_admin_password' => ko_env('BOOTSTRAP_ADMIN_PASSWORD', ''),
    ];

    foreach ([$cfg['storage_dir'], $cfg['upload_dir'], $cfg['home_upload_dir'], $cfg['backup_dir'], $cfg['ratelimit_dir']] as $dir) {
        if (!is_dir($dir)) {
            @mkdir($dir, 0750, true);
        }
    }

    return $cfg;
}

function ko_smtp_configured(): bool
{
    $cfg = ko_config();
    return $cfg['smtp_host'] !== '' && $cfg['smtp_from_email'] !== '';
}

function ko_razorpay_live_configured(): bool
{
    $cfg = ko_config();
    return $cfg['razorpay_key_id'] !== '' && $cfg['razorpay_key_secret'] !== '';
}
