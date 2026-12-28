<?php
declare(strict_types=1);

/**
 * Dual-scope session authentication, dynamic per-admin RBAC, and audit logging.
 */

function ko_create_session(string $userId, string $scope, int $ttlSeconds): string
{
    $rawToken = ko_opaque_token(32);
    $tokenHash = ko_hash_token($rawToken);
    $now = ko_utcnow();
    $expires = gmdate('Y-m-d H:i:s', time() + $ttlSeconds);
    $stmt = ko_db()->prepare(
        'INSERT INTO user_sessions (id, user_id, token_hash, session_scope, remember_me, ip_address, user_agent, expires_at, created_at)
         VALUES (:id, :uid, :th, :scope, 0, :ip, :ua, :exp, :now)'
    );
    $stmt->execute([
        ':id' => ko_uuid_db(ko_uuid4()),
        ':uid' => ko_uuid_db($userId),
        ':th' => $tokenHash,
        ':scope' => $scope,
        ':ip' => ko_client_ip(),
        ':ua' => substr((string)($_SERVER['HTTP_USER_AGENT'] ?? ''), 0, 500),
        ':exp' => $expires,
        ':now' => $now,
    ]);
    return $rawToken;
}

function ko_resolve_session(string $cookieName, string $scope): ?array
{
    $raw = (string)($_COOKIE[$cookieName] ?? '');
    if ($raw === '') {
        return null;
    }
    $hash = ko_hash_token($raw);
    $stmt = ko_db()->prepare(
        'SELECT s.*, u.id AS uid, u.email, u.email_hash, u.user_type, u.is_active, u.password_hash
         FROM user_sessions s
         INNER JOIN users u ON u.id = s.user_id
         WHERE s.token_hash = :th AND s.session_scope = :scope AND s.revoked_at IS NULL
         LIMIT 1'
    );
    $stmt->execute([':th' => $hash, ':scope' => $scope]);
    $row = $stmt->fetch();
    if (!$row) {
        return null;
    }
    if ((int)$row['is_active'] !== 1 || $row['user_type'] !== $scope) {
        return null;
    }
    if (strtotime((string)$row['expires_at'] . ' UTC') <= time()) {
        return null;
    }
    return $row;
}

function ko_current_customer(bool $required = true): ?array
{
    $session = ko_resolve_session(KO_CUSTOMER_COOKIE, 'customer');
    if (!$session) {
        if ($required) {
            ko_error(401, 'Customer authentication required.', 'unauthorized');
        }
        return null;
    }
    $session['email_plain'] = ko_decrypt_pii($session['email']);
    $pStmt = ko_db()->prepare('SELECT full_name FROM customer_profiles WHERE user_id = :uid LIMIT 1');
    $pStmt->execute([':uid' => $session['uid']]);
    $session['full_name_plain'] = ko_decrypt_pii((string)($pStmt->fetchColumn() ?: ''));
    return $session;
}

function ko_resolve_admin_permissions(array $adminRow): array
{
    $roleName = (string)($adminRow['role_name'] ?? '');
    if ($roleName === 'super_admin') {
        $stmt = ko_db()->query('SELECT code FROM permissions');
        $all = $stmt ? $stmt->fetchAll(PDO::FETCH_COLUMN) : [];
        return array_values(array_unique(array_map('strval', $all)));
    }
    $customRaw = $adminRow['custom_permissions'] ?? null;
    if ($customRaw !== null && $customRaw !== '') {
        $parsed = json_decode((string)$customRaw, true);
        if (is_array($parsed)) {
            return array_values(array_unique(array_map('strval', $parsed)));
        }
    }
    $stmt = ko_db()->prepare(
        'SELECT p.code FROM role_permissions rp
         INNER JOIN permissions p ON p.id = rp.permission_id
         WHERE rp.role_id = :rid'
    );
    $stmt->execute([':rid' => $adminRow['role_id']]);
    return array_values(array_unique(array_map('strval', $stmt->fetchAll(PDO::FETCH_COLUMN))));
}

function ko_current_admin(bool $required = true): ?array
{
    $session = ko_resolve_session(KO_ADMIN_COOKIE, 'admin');
    if (!$session) {
        if ($required) {
            ko_error(401, 'Administrator authentication required.', 'unauthorized');
        }
        return null;
    }
    $stmt = ko_db()->prepare(
        'SELECT a.*, r.name AS role_name
         FROM admin_users a
         INNER JOIN roles r ON r.id = a.role_id
         WHERE a.user_id = :uid
         LIMIT 1'
    );
    $stmt->execute([':uid' => $session['uid']]);
    $admin = $stmt->fetch();
    if (!$admin) {
        if ($required) {
            ko_error(403, 'Administrator profile is missing or disabled.', 'forbidden');
        }
        return null;
    }
    $admin['email_plain'] = ko_decrypt_pii($session['email']);
    $admin['full_name_plain'] = (string)($admin['display_name'] ?? '');
    $admin['username_plain'] = ko_decrypt_pii($admin['username'] ?? null);
    $admin['session_id'] = $session['id'];
    $admin['permissions'] = ko_resolve_admin_permissions($admin);
    return $admin;
}

function ko_require_permission(string $perm): array
{
    $admin = ko_current_admin(true);
    if (ko_config()['require_admin_2fa'] && (int)$admin['totp_enabled'] !== 1) {
        ko_error(403, 'TOTP 2FA enrollment is required before accessing admin operations.', 'mfa_required');
    }
    if (!in_array($perm, $admin['permissions'], true)) {
        ko_error(403, 'You do not have permission to perform this action.', 'forbidden');
    }
    return $admin;
}

function ko_require_super_admin(): array
{
    $admin = ko_current_admin(true);
    if (($admin['role_name'] ?? '') !== 'super_admin') {
        ko_error(403, 'Only Super Administrators can perform this action.', 'forbidden');
    }
    return $admin;
}

function ko_write_audit_log(
    string $action,
    string $resourceType,
    ?string $resourceId = null,
    ?string $actorUserId = null,
    ?string $actorRole = null,
    ?array $details = null
): void {
    try {
        $stmt = ko_db()->prepare(
            'INSERT INTO audit_logs (id, actor_user_id, actor_role, action, resource_type, resource_id, details, ip_address, created_at)
             VALUES (:id, :uid, :role, :action, :rtype, :rid, :details, :ip, :now)'
        );
        $stmt->execute([
            ':id' => ko_uuid_db(ko_uuid4()),
            ':uid' => $actorUserId ? ko_uuid_db($actorUserId) : null,
            ':role' => $actorRole,
            ':action' => $action,
            ':rtype' => $resourceType,
            ':rid' => $resourceId,
            ':details' => $details !== null ? json_encode($details, JSON_UNESCAPED_UNICODE) : null,
            ':ip' => ko_client_ip(),
            ':now' => ko_utcnow(),
        ]);
    } catch (Throwable) {
        // Never break user flow on audit write issue
    }
}
