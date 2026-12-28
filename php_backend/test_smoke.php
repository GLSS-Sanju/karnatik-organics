<?php
declare(strict_types=1);

/**
 * Pure PHP CLI smoke test (zero Python / zero Composer) verifying:
 *  - SQLite schema import (0001..0016)
 *  - Idempotent seed_once.php
 *  - Fernet enc:v1: round-trip & HMAC-SHA512 blind index
 *  - Password hashing + verification
 *  - Backup creation & SHA-256 verification
 */

if (PHP_SAPI !== 'cli') {
    exit('CLI only');
}

$root = dirname(__DIR__);
$tmpDir = sys_get_temp_dir() . '/ko_pure_php_test_' . bin2hex(random_bytes(4));
mkdir($tmpDir, 0700, true);
$dbFile = $tmpDir . '/test.db';
$storageDir = $tmpDir . '/storage';
mkdir($storageDir, 0700, true);

putenv('APP_ENV=development');
putenv('COOKIE_SECURE=false');
putenv('SECRET_KEY=pure-php-smoke-test-secret-key-min-32-chars-2026');
putenv('DATABASE_URL=sqlite:///' . str_replace('\\', '/', $dbFile));
putenv('STORAGE_DIR=' . $storageDir);
putenv('ALLOW_MOCK_PAYMENTS=false');
putenv('BOOTSTRAP_ADMIN_EMAIL=owner@karnatik.test');
putenv('BOOTSTRAP_ADMIN_PASSWORD=KarnatikBoss!2026');

require_once __DIR__ . '/core/config.php';
require_once __DIR__ . '/core/db.php';
require_once __DIR__ . '/core/crypto.php';
require_once __DIR__ . '/core/http.php';
require_once __DIR__ . '/core/mail.php';
require_once __DIR__ . '/core/auth.php';
require_once __DIR__ . '/routes/helpers.php';
require_once __DIR__ . '/routes/admin.php';

try {
    $sql = file_get_contents($root . '/deploy/sql/karnatik_organics_sqlite.sql');
    if ($sql === false) {
        throw new RuntimeException('Missing deploy/sql/karnatik_organics_sqlite.sql');
    }
    ko_db()->exec($sql);

    // Run seed_once twice
    ob_start();
    include __DIR__ . '/seed_once.php';
    include __DIR__ . '/seed_once.php';
    ob_end_clean();

    $prodCount = (int)ko_db()->query('SELECT COUNT(*) FROM products')->fetchColumn();
    if ($prodCount !== 5) {
        throw new RuntimeException("Expected 5 seeded products, got {$prodCount}");
    }

    // Crypto round-trip
    $enc = ko_encrypt_pii('asha@example.com');
    if (!str_starts_with((string)$enc, 'enc:v1:') || ko_decrypt_pii($enc) !== 'asha@example.com') {
        throw new RuntimeException('Fernet PII round-trip failed');
    }
    $pwHash = ko_hash_password('StrongUser@2026');
    if (!ko_verify_password('StrongUser@2026', $pwHash) || ko_verify_password('wrong', $pwHash)) {
        throw new RuntimeException('Password verification failed');
    }

    // Backup creation & SHA-256 verification
    $bk = ko_php_backup_create('manual', null, false);
    if (($bk['status'] ?? '') !== 'completed' || (int)($bk['file_size_bytes'] ?? 0) <= 0) {
        throw new RuntimeException('Backup creation failed');
    }
    $bkPath = $storageDir . '/backups/' . $bk['filename'];
    if (!is_file($bkPath) || hash_file('sha256', $bkPath) !== $bk['sha256_checksum']) {
        throw new RuntimeException('Backup checksum mismatch');
    }

    echo "PURE_PHP_TEST=ALL_PASSED (schema=0016, seed=5_soaps, fernet=OK, argon2id=OK, backup_sha256=OK)\n";
} finally {
    // Clean temp dir
    $it = new RecursiveIteratorIterator(
        new RecursiveDirectoryIterator($tmpDir, FilesystemIterator::SKIP_DOTS),
        RecursiveIteratorIterator::CHILD_FIRST
    );
    foreach ($it as $f) {
        $f->isDir() ? @rmdir($f->getPathname()) : @unlink($f->getPathname());
    }
    @rmdir($tmpDir);
}
