<?php
declare(strict_types=1);

/**
 * Python-compatible cryptographic primitives in pure PHP 8.1+ (no Composer):
 *  - HMAC-SHA512 + Argon2id passwords
 *  - HMAC-SHA512 128-char blind lookup indexes
 *  - Fernet (AES-128-CBC + HMAC-SHA256) enc:v1: at-rest PII encryption
 *  - SHA-512 session/reset token digests
 *  - Constant-time HMAC webhook signature checks
 *  - RFC 6238 TOTP 2FA verification
 */

const KO_CUSTOMER_COOKIE = 'ko_customer_session';
const KO_ADMIN_COOKIE = 'ko_admin_session';
const KO_CSRF_COOKIE = 'ko_csrf_token';
const KO_PII_PREFIX = 'enc:v1:';

function ko_b64url_encode(string $data): string
{
    return rtrim(strtr(base64_encode($data), '+/', '-_'), '=');
}

function ko_b64url_decode(string $data): string
{
    $pad = strlen($data) % 4;
    if ($pad > 0) {
        $data .= str_repeat('=', 4 - $pad);
    }
    $decoded = base64_decode(strtr($data, '-_', '+/'), true);
    return $decoded === false ? '' : $decoded;
}

function ko_b64url_encode_padded(string $data): string
{
    return strtr(base64_encode($data), '+/', '-_');
}

function ko_pepper_sha512(string $password): string
{
    return hash_hmac('sha512', $password, ko_config()['secret_key']);
}

function ko_hash_password(string $password): string
{
    $pepper = ko_pepper_sha512($password);
    if (defined('PASSWORD_ARGON2ID')) {
        return password_hash($pepper, PASSWORD_ARGON2ID, [
            'memory_cost' => 65536,
            'time_cost' => 3,
            'threads' => 2,
        ]);
    }
    return password_hash($pepper, PASSWORD_BCRYPT, ['cost' => 12]);
}

function ko_verify_password(string $password, ?string $hash): bool
{
    if ($password === '' || !$hash) {
        return false;
    }
    $pepper = ko_pepper_sha512($password);
    if (password_verify($pepper, $hash)) {
        return true;
    }
    // Legacy Argon2id fallback without HMAC-SHA512 pre-hash
    return password_verify($password, $hash);
}

function ko_validate_password_strength(string $password, ?string $email = null): ?string
{
    if (strlen($password) < 10) {
        return 'Password must be at least 10 characters long.';
    }
    if (strlen($password) > 128) {
        return 'Password must not exceed 128 characters.';
    }
    if (!preg_match('/[A-Z]/', $password)) {
        return 'Password must include at least one uppercase letter.';
    }
    if (!preg_match('/[a-z]/', $password)) {
        return 'Password must include at least one lowercase letter.';
    }
    if (!preg_match('/\d/', $password)) {
        return 'Password must include at least one digit.';
    }
    if (!preg_match('/[^A-Za-z0-9]/', $password)) {
        return 'Password must include at least one special character.';
    }
    $lower = strtolower($password);
    $common = ['password123', 'password@123', '1234567890', 'qwerty12345', 'admin12345', 'karnatik123', 'welcome@123'];
    if (in_array($lower, $common, true)) {
        return 'Choose a less predictable password.';
    }
    if ($email && str_contains($email, '@')) {
        $local = strtolower(trim(explode('@', $email, 2)[0]));
        if (strlen($local) >= 3 && str_contains($lower, $local)) {
            return 'Password must not contain your email username.';
        }
    }
    return null;
}

function ko_opaque_token(int $bytes = 32): string
{
    return ko_b64url_encode(random_bytes($bytes));
}

function ko_hash_token(string $token): string
{
    return hash('sha512', $token);
}

function ko_hash_lookup_key(string $value, string $purpose = 'lookup'): string
{
    $norm = $purpose . ':' . strtolower(trim($value));
    return hash_hmac('sha512', $norm, ko_config()['secret_key']);
}

function ko_fernet_keys(): array
{
    $key32 = hash('sha256', ko_config()['secret_key'], true);
    return [substr($key32, 0, 16), substr($key32, 16, 16)]; // [signing, encryption]
}

function ko_encrypt_pii(?string $plaintext): ?string
{
    if ($plaintext === null || $plaintext === '' || str_starts_with($plaintext, KO_PII_PREFIX)) {
        return $plaintext;
    }
    [$signKey, $encKey] = ko_fernet_keys();
    $iv = random_bytes(16);
    $ts = time();
    $tsBytes = pack('J', $ts); // uint64 big-endian
    $cipher = openssl_encrypt($plaintext, 'AES-128-CBC', $encKey, OPENSSL_RAW_DATA, $iv);
    if ($cipher === false) {
        throw new RuntimeException('Encryption failed.');
    }
    $body = "\x80" . $tsBytes . $iv . $cipher;
    $sig = hash_hmac('sha256', $body, $signKey, true);
    return KO_PII_PREFIX . ko_b64url_encode_padded($body . $sig);
}

function ko_decrypt_pii(?string $value): ?string
{
    if ($value === null || $value === '' || !str_starts_with($value, KO_PII_PREFIX)) {
        return $value;
    }
    $raw = ko_b64url_decode(substr($value, strlen(KO_PII_PREFIX)));
    if (strlen($raw) < 57 || $raw[0] !== "\x80") {
        return $value;
    }
    [$signKey, $encKey] = ko_fernet_keys();
    $body = substr($raw, 0, -32);
    $sig = substr($raw, -32);
    $expected = hash_hmac('sha256', $body, $signKey, true);
    if (!hash_equals($expected, $sig)) {
        return $value;
    }
    $iv = substr($body, 9, 16);
    $cipher = substr($body, 25);
    $plain = openssl_decrypt($cipher, 'AES-128-CBC', $encKey, OPENSSL_RAW_DATA, $iv);
    return $plain === false ? $value : $plain;
}

function ko_encrypt_json(mixed $value): ?string
{
    if ($value === null) {
        return null;
    }
    return ko_encrypt_pii(json_encode($value, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES));
}

function ko_decrypt_json(?string $raw, mixed $default = null): mixed
{
    if ($raw === null || $raw === '') {
        return $default;
    }
    $plain = ko_decrypt_pii($raw);
    if ($plain === null || $plain === '') {
        return $default;
    }
    $decoded = json_decode($plain, true);
    return json_last_error() === JSON_ERROR_NONE ? $decoded : $default;
}

function ko_verify_webhook_signature(string $payload, ?string $signature, string $secret): bool
{
    if ($payload === '' || !$signature || $secret === '') {
        return false;
    }
    $cleaned = trim($signature);
    $algo = 'sha512';
    if (str_starts_with(strtolower($cleaned), 'sha256=')) {
        $algo = 'sha256';
        $cleaned = substr($cleaned, 7);
    } elseif (str_starts_with(strtolower($cleaned), 'sha512=')) {
        $algo = 'sha512';
        $cleaned = substr($cleaned, 7);
    }
    $expected = hash_hmac($algo, $payload, $secret);
    return hash_equals(strtolower($expected), strtolower($cleaned));
}

function ko_sanitize_text(?string $value): string
{
    if ($value === null) {
        return '';
    }
    $clean = preg_replace('/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/', '', $value) ?? '';
    $clean = strip_tags($clean);
    return trim($clean);
}

function ko_base32_decode(string $b32): string
{
    $alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
    $clean = strtoupper(preg_replace('/[^A-Z2-7]/', '', $b32) ?? '');
    $bits = '';
    for ($i = 0, $len = strlen($clean); $i < $len; $i++) {
        $pos = strpos($alphabet, $clean[$i]);
        if ($pos === false) {
            continue;
        }
        $bits .= str_pad(decbin($pos), 5, '0', STR_PAD_LEFT);
    }
    $out = '';
    for ($i = 0, $len = strlen($bits); $i + 8 <= $len; $i += 8) {
        $out .= chr((int)bindec(substr($bits, $i, 8)));
    }
    return $out;
}

function ko_generate_totp_secret(int $length = 32): string
{
    $alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
    $out = '';
    for ($i = 0; $i < $length; $i++) {
        $out .= $alphabet[random_int(0, 31)];
    }
    return $out;
}

function ko_verify_totp(string $secret, string $code, int $window = 1): bool
{
    $digits = preg_replace('/\D/', '', $code) ?? '';
    if (strlen($digits) !== 6 || $secret === '') {
        return false;
    }
    $key = ko_base32_decode($secret);
    if ($key === '') {
        return false;
    }
    $step = (int)floor(time() / 30);
    for ($offset = -$window; $offset <= $window; $offset++) {
        $counter = pack('J', $step + $offset);
        $hmac = hash_hmac('sha1', $counter, $key, true);
        $pos = ord($hmac[19]) & 0x0f;
        $bin = ((ord($hmac[$pos]) & 0x7f) << 24)
            | ((ord($hmac[$pos + 1]) & 0xff) << 16)
            | ((ord($hmac[$pos + 2]) & 0xff) << 8)
            | (ord($hmac[$pos + 3]) & 0xff);
        $otp = str_pad((string)($bin % 1000000), 6, '0', STR_PAD_LEFT);
        if (hash_equals($otp, $digits)) {
            return true;
        }
    }
    return false;
}
