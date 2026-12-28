<?php
declare(strict_types=1);

/**
 * Karnatik Organics — Pure PHP 8.1+ Front Controller (Zero Python / Zero Node.js / Zero Composer).
 * Compatible with Hosty Care LiteSpeed / cPanel PHP + MySQL/MariaDB.
 */

require_once __DIR__ . '/core/config.php';
require_once __DIR__ . '/core/db.php';
require_once __DIR__ . '/core/crypto.php';
require_once __DIR__ . '/core/http.php';
require_once __DIR__ . '/core/mail.php';
require_once __DIR__ . '/core/auth.php';
require_once __DIR__ . '/routes/helpers.php';
require_once __DIR__ . '/routes/public.php';
require_once __DIR__ . '/routes/auth.php';
require_once __DIR__ . '/routes/shop.php';
require_once __DIR__ . '/routes/shipping_and_orders.php';
require_once __DIR__ . '/routes/admin_extra.php';
require_once __DIR__ . '/routes/admin.php';

ko_config();
ko_send_security_headers();
ko_handle_cors();

$method = strtoupper((string)($_SERVER['REQUEST_METHOD'] ?? 'GET'));
if ($method === 'OPTIONS') {
    http_response_code(204);
    exit;
}

$rawUri = (string)($_SERVER['REQUEST_URI'] ?? '/');
$path = parse_url($rawUri, PHP_URL_PATH);
$path = is_string($path) ? $path : '/';
if ($path !== '/' && str_ends_with($path, '/')) {
    $path = rtrim($path, '/');
}

try {
    if (ko_handle_public_routes($method, $path)) {
        exit;
    }
    if (ko_handle_auth_routes($method, $path)) {
        exit;
    }
    if (ko_handle_shop_routes($method, $path)) {
        exit;
    }
    if (ko_handle_shipping_and_orders_routes($method, $path)) {
        exit;
    }
    if (ko_handle_admin_extra_routes($method, $path)) {
        exit;
    }
    if (ko_handle_admin_routes($method, $path)) {
        exit;
    }
    ko_error(404, 'API endpoint not found.', 'not_found');
} catch (Throwable $e) {
    $isProd = ko_config()['is_production'];
    ko_error(
        500,
        $isProd ? 'Internal server error.' : ('Server error: ' . $e->getMessage()),
        'internal_error'
    );
}
