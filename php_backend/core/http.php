<?php
declare(strict_types=1);

/**
 * HTTP helpers: security headers (CSP for Google Maps & Razorpay), CORS/Origin, CSRF, cookies,
 * file-backed sliding-window rate limiter, and FastAPI-compatible JSON response envelopes.
 */

function ko_send_security_headers(): void
{
    header('X-Content-Type-Options: nosniff');
    header('X-Frame-Options: DENY');
    header('Referrer-Policy: strict-origin-when-cross-origin');
    header('Permissions-Policy: geolocation=(self), microphone=(), camera=()');
    $csp = "default-src 'self'; "
        . "script-src 'self' https://checkout.razorpay.com; "
        . "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        . "font-src 'self' data: https://fonts.gstatic.com; "
        . "img-src 'self' data: blob: https://*.razorpay.com https://*.googleusercontent.com; "
        . "media-src 'self' blob:; "
        . "connect-src 'self' https://api.razorpay.com https://lumberjack.razorpay.com https://nominatim.openstreetmap.org; "
        . "frame-src 'self' https://api.razorpay.com https://checkout.razorpay.com https://www.google.com https://maps.google.com; "
        . "frame-ancestors 'none'; base-uri 'self'; form-action 'self' https://api.razorpay.com;";
    header('Content-Security-Policy: ' . $csp);
    if (ko_config()['is_production']) {
        header('Strict-Transport-Security: max-age=63072000; includeSubDomains; preload');
    }
}

function ko_json(mixed $data, int $status = 200, array $extraHeaders = []): never
{
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    foreach ($extraHeaders as $k => $v) {
        header($k . ': ' . $v);
    }
    echo json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

function ko_error(int $status, string $message, string $code = 'request_error', ?array $details = null): never
{
    $payload = [
        'error' => [
            'code' => $code,
            'message' => $message,
        ],
    ];
    if ($details !== null) {
        $payload['error']['details'] = $details;
    }
    ko_json($payload, $status);
}

function ko_raw_body(): string
{
    static $body = null;
    if ($body === null) {
        $raw = file_get_contents('php://input');
        $body = $raw === false ? '' : $raw;
    }
    return $body;
}

function ko_json_body(): array
{
    $raw = ko_raw_body();
    if (trim($raw) === '') {
        return [];
    }
    $decoded = json_decode($raw, true);
    if (!is_array($decoded)) {
        ko_error(400, 'Invalid JSON request body.', 'invalid_json');
    }
    return $decoded;
}

function ko_client_ip(): string
{
    $remote = trim((string)($_SERVER['REMOTE_ADDR'] ?? '127.0.0.1'));
    if (in_array($remote, ['127.0.0.1', '::1'], true)) {
        $real = trim((string)($_SERVER['HTTP_X_REAL_IP'] ?? ''));
        if ($real !== '' && filter_var($real, FILTER_VALIDATE_IP)) {
            return $real;
        }
        $xff = (string)($_SERVER['HTTP_X_FORWARDED_FOR'] ?? '');
        if ($xff !== '') {
            $parts = array_reverse(array_map('trim', explode(',', $xff)));
            foreach ($parts as $p) {
                if (filter_var($p, FILTER_VALIDATE_IP)) {
                    return $p;
                }
            }
        }
    }
    return filter_var($remote, FILTER_VALIDATE_IP) ? $remote : '0.0.0.0';
}

function ko_rate_limit(string $bucket, string $key, int $maxRequests, int $windowSeconds): void
{
    $dir = ko_config()['ratelimit_dir'];
    $file = $dir . '/' . hash('sha256', $bucket . '|' . $key) . '.json';
    $now = time();
    $cutoff = $now - $windowSeconds;
    $fh = @fopen($file, 'c+');
    if ($fh === false) {
        return; // degrade safely if disk lock unavailable
    }
    try {
        if (flock($fh, LOCK_EX)) {
            $contents = stream_get_contents($fh);
            $events = [];
            if (is_string($contents) && $contents !== '') {
                $decoded = json_decode($contents, true);
                if (is_array($decoded)) {
                    $events = array_values(array_filter($decoded, static fn($ts): bool => is_int($ts) && $ts > $cutoff));
                }
            }
            if (count($events) >= $maxRequests) {
                $retry = max(1, $windowSeconds - ($now - (int)$events[0]));
                header('Retry-After: ' . $retry);
                ko_error(429, 'Too many requests. Please wait before trying again.', 'rate_limited');
            }
            $events[] = $now;
            ftruncate($fh, 0);
            rewind($fh);
            fwrite($fh, json_encode($events));
            flock($fh, LOCK_UN);
        }
    } finally {
        fclose($fh);
    }
}

function ko_set_cookie(string $name, string $value, int $maxAge, bool $httpOnly = true, string $sameSite = 'Lax'): void
{
    setcookie($name, $value, [
        'expires' => time() + $maxAge,
        'path' => '/',
        'secure' => ko_config()['cookie_secure'],
        'httponly' => $httpOnly,
        'samesite' => $sameSite,
    ]);
}

function ko_clear_cookie(string $name, bool $httpOnly = true): void
{
    setcookie($name, '', [
        'expires' => time() - 3600,
        'path' => '/',
        'secure' => ko_config()['cookie_secure'],
        'httponly' => $httpOnly,
        'samesite' => 'Lax',
    ]);
}

function ko_issue_csrf_cookie(?string $token = null): string
{
    $val = ($token && strlen($token) >= 16) ? $token : ko_opaque_token(24);
    ko_set_cookie(KO_CSRF_COOKIE, $val, 7 * 86400, false, 'Lax');
    return $val;
}

function ko_origin_trusted(?string $origin): bool
{
    if (!$origin) {
        return true;
    }
    $parsed = parse_url($origin);
    if (!is_array($parsed) || !isset($parsed['scheme'], $parsed['host'])) {
        return false;
    }
    $norm = strtolower($parsed['scheme'] . '://' . $parsed['host'] . (isset($parsed['port']) ? ':' . $parsed['port'] : ''));
    $allowed = ko_config()['cors_allowed_origins'];
    if (in_array($norm, $allowed, true)) {
        return true;
    }
    // Same-host request matching active Host header
    $hostHeader = strtolower(trim((string)($_SERVER['HTTP_HOST'] ?? '')));
    if ($hostHeader !== '') {
        $reqScheme = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off') ? 'https' : 'http';
        if ($norm === $reqScheme . '://' . $hostHeader) {
            return true;
        }
    }
    return false;
}

function ko_handle_cors(): void
{
    $origin = $_SERVER['HTTP_ORIGIN'] ?? null;
    if ($origin && ko_origin_trusted($origin)) {
        header('Access-Control-Allow-Origin: ' . $origin);
        header('Access-Control-Allow-Credentials: true');
        header('Access-Control-Allow-Headers: Content-Type, X-CSRF-Token, X-Idempotency-Key');
        header('Access-Control-Allow-Methods: GET, POST, PUT, PATCH, DELETE, OPTIONS');
        header('Vary: Origin');
    }
}

function ko_require_csrf(): void
{
    $origin = $_SERVER['HTTP_ORIGIN'] ?? null;
    if ($origin && !ko_origin_trusted($origin)) {
        ko_error(403, 'Untrusted request origin.', 'untrusted_origin');
    }
    $cookieTok = (string)($_COOKIE[KO_CSRF_COOKIE] ?? '');
    $headerTok = (string)($_SERVER['HTTP_X_CSRF_TOKEN'] ?? '');
    if ($cookieTok === '' || $headerTok === '' || !hash_equals($cookieTok, $headerTok)) {
        ko_error(403, 'Invalid or missing CSRF token.', 'csrf_invalid');
    }
}

function ko_csv_safe(mixed $value): string
{
    $str = (string)($value ?? '');
    if ($str !== '' && in_array($str[0], ['=', '+', '-', '@', "\t", "\r"], true)) {
        return "'" . $str;
    }
    return $str;
}
