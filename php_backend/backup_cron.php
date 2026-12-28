<?php
declare(strict_types=1);

/**
 * cPanel Cron Job entrypoint for Automated Monthly Database Backup (zero Python / zero Node).
 * Recommended cPanel Cron schedule: Daily at 02:30 AM -> php /home/USER/php_backend/backup_cron.php
 * Internally guarantees at most ONE scheduled backup per calendar month on/after backup_day_of_month.
 */

if (PHP_SAPI !== 'cli') {
    http_response_code(403);
    exit('CLI only');
}

require_once __DIR__ . '/core/config.php';
require_once __DIR__ . '/core/db.php';
require_once __DIR__ . '/core/crypto.php';
require_once __DIR__ . '/core/http.php';
require_once __DIR__ . '/core/mail.php';
require_once __DIR__ . '/core/auth.php';
require_once __DIR__ . '/routes/helpers.php';
require_once __DIR__ . '/routes/admin.php';

$s = ko_store_settings();
if ((int)($s['backup_enabled'] ?? 0) !== 1) {
    echo "Monthly backup is disabled.\n";
    exit(0);
}
$day = (int)gmdate('j');
if ($day < max(1, (int)($s['backup_day_of_month'] ?? 1))) {
    echo "Not due yet (day {$day}).\n";
    exit(0);
}
$monthStart = gmdate('Y-m-01 00:00:00');
$stmt = ko_db()->prepare(
    "SELECT id FROM backup_runs WHERE trigger_type = 'scheduled' AND status = 'completed' AND created_at >= :ms LIMIT 1"
);
$stmt->execute([':ms' => $monthStart]);
if ($stmt->fetch()) {
    echo "Monthly backup already completed this month.\n";
    exit(0);
}
$res = ko_php_backup_create('scheduled', null, !empty($s['backup_recipient_email']));
echo 'Backup ' . ($res['status'] ?? 'unknown') . ': ' . ($res['filename'] ?? '') . "\n";
exit(($res['status'] ?? '') === 'completed' ? 0 : 1);
