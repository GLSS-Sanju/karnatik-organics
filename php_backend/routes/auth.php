<?php
declare(strict_types=1);

/**
 * Unified Auth (/login for customers + admins), Registration, Password Reset & Customer Account routes.
 */

function ko_handle_auth_routes(string $method, string $path): bool
{
    if ($path === '/api/v1/auth/csrf' && $method === 'GET') {
        $existing = (string)($_COOKIE[KO_CSRF_COOKIE] ?? '');
        $tok = ko_issue_csrf_cookie($existing !== '' ? $existing : null);
        ko_json(['csrf_token' => $tok]);
    }

    if ($path === '/api/v1/auth/register' && $method === 'POST') {
        ko_require_csrf();
        ko_rate_limit('register', ko_client_ip(), 10, 600);
        $b = ko_json_body();
        $fullName = ko_sanitize_text($b['full_name'] ?? '');
        $email = strtolower(trim((string)($b['email'] ?? '')));
        $mobile = preg_replace('/\s+/', '', (string)($b['mobile_number'] ?? '')) ?? '';
        $password = (string)($b['password'] ?? '');
        $confirm = (string)($b['confirm_password'] ?? '');
        $terms = (bool)($b['terms_accepted'] ?? false);

        if (strlen($fullName) < 2) {
            ko_error(422, 'Full name is required.', 'validation_error');
        }
        if (!filter_var($email, FILTER_VALIDATE_EMAIL)) {
            ko_error(422, 'Enter a valid email address.', 'validation_error');
        }
        if (strlen($mobile) < 10) {
            ko_error(422, 'Enter a valid mobile number.', 'validation_error');
        }
        if (!$terms) {
            ko_error(422, 'Please accept the terms and conditions.', 'validation_error');
        }
        if ($password !== $confirm) {
            ko_error(422, 'Passwords do not match.', 'validation_error');
        }
        $pwErr = ko_validate_password_strength($password, $email);
        if ($pwErr !== null) {
            ko_error(422, $pwErr, 'weak_password');
        }

        $emailHash = ko_hash_lookup_key($email, 'email');
        $exists = ko_db()->prepare('SELECT id FROM users WHERE email_hash = :h LIMIT 1');
        $exists->execute([':h' => $emailHash]);
        if ($exists->fetch()) {
            ko_error(409, 'An account with this email already exists.', 'duplicate_email');
        }

        $userId = ko_uuid4();
        $now = ko_utcnow();
        ko_db()->beginTransaction();
        try {
            ko_db()->prepare(
                'INSERT INTO users (id, email, email_hash, password_hash, user_type, is_active, created_at, updated_at)
                 VALUES (:id, :e, :eh, :pw, :ut, 1, :now, :now2)'
            )->execute([
                ':id' => ko_uuid_db($userId),
                ':e' => ko_encrypt_pii($email),
                ':eh' => $emailHash,
                ':pw' => ko_hash_password($password),
                ':ut' => 'customer',
                ':now' => $now,
                ':now2' => $now,
            ]);
            ko_db()->prepare(
                'INSERT INTO customer_profiles (id, user_id, full_name, mobile_number, mobile_hash, terms_accepted_at, created_at, updated_at)
                 VALUES (:pid, :uid, :name, :mob, :mh, :now, :now2, :now3)'
            )->execute([
                ':pid' => ko_uuid_db(ko_uuid4()),
                ':uid' => ko_uuid_db($userId),
                ':name' => ko_encrypt_pii($fullName),
                ':mob' => ko_encrypt_pii($mobile),
                ':mh' => ko_hash_lookup_key($mobile, 'mobile'),
                ':now' => $now,
                ':now2' => $now,
                ':now3' => $now,
            ]);
            ko_db()->commit();
        } catch (Throwable $e) {
            ko_db()->rollBack();
            ko_error(500, 'Unable to create account.', 'db_error');
        }

        $token = ko_create_session($userId, 'customer', ko_config()['session_customer_days'] * 86400);
        ko_set_cookie(KO_CUSTOMER_COOKIE, $token, ko_config()['session_customer_days'] * 86400, true, 'Lax');
        ko_issue_csrf_cookie();
        ko_write_audit_log('customer.register', 'user', $userId, $userId, 'customer');

        ko_json([
            'id' => $userId,
            'email' => $email,
            'full_name' => $fullName,
            'user_type' => 'customer',
            'redirect_to' => '/account',
        ], 201);
    }

    if ($path === '/api/v1/auth/login' && $method === 'POST') {
        ko_require_csrf();
        $ip = ko_client_ip();
        $b = ko_json_body();
        $identifier = strtolower(trim((string)($b['email'] ?? $b['identifier'] ?? '')));
        $password = (string)($b['password'] ?? '');
        $totpCode = trim((string)($b['totp_code'] ?? ''));

        if ($identifier === '' || $password === '') {
            ko_error(422, 'Email/username and password are required.', 'validation_error');
        }

        $isEmail = str_contains($identifier, '@');
        $identHash = ko_hash_lookup_key($identifier, $isEmail ? 'email' : 'admin_username');
        ko_rate_limit('login_ip', $ip, 20, 300);
        ko_rate_limit('login_acct', $ip . ':' . substr($identHash, 0, 16), 5, 300);

        $user = null;
        if ($isEmail) {
            $stmt = ko_db()->prepare('SELECT * FROM users WHERE email_hash = :h LIMIT 1');
            $stmt->execute([':h' => $identHash]);
            $user = $stmt->fetch() ?: null;
        } else {
            // Check admin username blind index first, then customer username
            $aStmt = ko_db()->prepare('SELECT user_id FROM admin_users WHERE username_hash = :h LIMIT 1');
            $aStmt->execute([':h' => $identHash]);
            $aRow = $aStmt->fetch();
            if ($aRow) {
                $uStmt = ko_db()->prepare("SELECT * FROM users WHERE id = :id AND user_type = 'admin' LIMIT 1");
                $uStmt->execute([':id' => $aRow['user_id']]);
                $user = $uStmt->fetch() ?: null;
            } else {
                $cHash = ko_hash_lookup_key($identifier, 'customer_username');
                $cStmt = ko_db()->prepare('SELECT user_id FROM customer_profiles WHERE username_hash = :h LIMIT 1');
                $cStmt->execute([':h' => $cHash]);
                $cRow = $cStmt->fetch();
                if ($cRow) {
                    $uStmt = ko_db()->prepare("SELECT * FROM users WHERE id = :id AND user_type = 'customer' LIMIT 1");
                    $uStmt->execute([':id' => $cRow['user_id']]);
                    $user = $uStmt->fetch() ?: null;
                }
            }
        }

        if (!$user || (int)$user['is_active'] !== 1 || !ko_verify_password($password, $user['password_hash'])) {
            ko_write_audit_log('auth.login_failed', 'user', null, null, null, ['is_email' => $isEmail]);
            ko_error(401, 'Invalid email/username or password.', 'invalid_credentials');
        }

        $userId = ko_uuid_fmt($user['id']) ?? $user['id'];
        $emailPlain = ko_decrypt_pii($user['email']);

        if ($user['user_type'] === 'admin') {
            $aStmt = ko_db()->prepare(
                'SELECT a.*, r.name AS role_name FROM admin_users a INNER JOIN roles r ON r.id = a.role_id WHERE a.user_id = :uid LIMIT 1'
            );
            $aStmt->execute([':uid' => $user['id']]);
            $adminRow = $aStmt->fetch();
            if (!$adminRow) {
                ko_error(403, 'Administrator profile is disabled.', 'forbidden');
            }
            if ((int)$adminRow['totp_enabled'] === 1) {
                $secret = ko_decrypt_pii($adminRow['totp_secret_encrypted'] ?? '');
                if ($totpCode === '') {
                    ko_error(401, 'Enter your 6-digit authenticator code.', 'totp_required');
                }
                if (!$secret || !ko_verify_totp($secret, $totpCode)) {
                    ko_error(401, 'Invalid authenticator code.', 'invalid_totp');
                }
            }
            $ttl = ko_config()['session_admin_hours'] * 3600;
            $raw = ko_create_session($userId, 'admin', $ttl);
            ko_set_cookie(KO_ADMIN_COOKIE, $raw, $ttl, true, 'Strict');
            ko_issue_csrf_cookie();
            $perms = ko_resolve_admin_permissions($adminRow);
            ko_write_audit_log('admin.login', 'user', $userId, $userId, $adminRow['role_name']);
            ko_json([
                'id' => $userId,
                'email' => $emailPlain,
                'full_name' => (string)($adminRow['display_name'] ?? ''),
                'username' => ko_decrypt_pii($adminRow['username'] ?? null),
                'user_type' => 'admin',
                'role' => $adminRow['role_name'],
                'permissions' => $perms,
                'totp_enabled' => (int)$adminRow['totp_enabled'] === 1,
                'redirect_to' => '/admin/dashboard',
            ]);
        }

        $pStmt = ko_db()->prepare('SELECT full_name FROM customer_profiles WHERE user_id = :uid LIMIT 1');
        $pStmt->execute([':uid' => $user['id']]);
        $namePlain = ko_decrypt_pii((string)($pStmt->fetchColumn() ?: ''));

        $ttl = ko_config()['session_customer_days'] * 86400;
        $raw = ko_create_session($userId, 'customer', $ttl);
        ko_set_cookie(KO_CUSTOMER_COOKIE, $raw, $ttl, true, 'Lax');
        ko_issue_csrf_cookie();
        ko_write_audit_log('customer.login', 'user', $userId, $userId, 'customer');
        ko_json([
            'id' => $userId,
            'email' => $emailPlain,
            'full_name' => $namePlain,
            'user_type' => 'customer',
            'redirect_to' => '/account',
        ]);
    }

    if ($path === '/api/v1/auth/logout' && $method === 'POST') {
        ko_require_csrf();
        foreach ([KO_CUSTOMER_COOKIE, KO_ADMIN_COOKIE] as $cookieName) {
            if (!empty($_COOKIE[$cookieName])) {
                $th = ko_hash_token((string)$_COOKIE[$cookieName]);
                ko_db()->prepare('UPDATE user_sessions SET revoked_at = :now WHERE token_hash = :th')->execute([':now' => ko_utcnow(), ':th' => $th]);
                ko_clear_cookie($cookieName, true);
            }
        }
        ko_json(['logged_out' => true]);
    }

    if ($path === '/api/v1/auth/me' && $method === 'GET') {
        $cust = ko_current_customer(false);
        if (!$cust) {
            ko_error(401, 'Not authenticated.', 'unauthorized');
        }
        $prof = ko_db()->prepare('SELECT * FROM customer_profiles WHERE user_id = :uid LIMIT 1');
        $prof->execute([':uid' => $cust['uid']]);
        $pr = $prof->fetch() ?: [];
        ko_json([
            'id' => ko_uuid_fmt($cust['uid']),
            'email' => $cust['email_plain'],
            'full_name' => $cust['full_name_plain'],
            'mobile_number' => ko_decrypt_pii($pr['mobile_number'] ?? null),
            'username' => ko_decrypt_pii($pr['username'] ?? null),
            'user_type' => 'customer',
        ]);
    }

    if ($path === '/api/v1/auth/forgot-password' && $method === 'POST') {
        ko_require_csrf();
        ko_rate_limit('forgot_pw', ko_client_ip(), 5, 600);
        $b = ko_json_body();
        $email = strtolower(trim((string)($b['email'] ?? '')));
        if ($email !== '' && filter_var($email, FILTER_VALIDATE_EMAIL)) {
            $stmt = ko_db()->prepare("SELECT id, email FROM users WHERE email_hash = :h AND user_type = 'customer' AND is_active = 1 LIMIT 1");
            $stmt->execute([':h' => ko_hash_lookup_key($email, 'email')]);
            $u = $stmt->fetch();
            if ($u) {
                $rawTok = ko_opaque_token(32);
                $tokHash = ko_hash_token($rawTok);
                $exp = gmdate('Y-m-d H:i:s', time() + 3600);
                ko_db()->prepare(
                    'INSERT INTO password_reset_tokens (id, user_id, token_hash, expires_at, created_at) VALUES (:id, :uid, :th, :exp, :now)'
                )->execute([':id' => ko_uuid_db(ko_uuid4()), ':uid' => $u['id'], ':th' => $tokHash, ':exp' => $exp, ':now' => ko_utcnow()]);
                $resetLink = ko_config()['public_base_url'] . '/reset-password?token=' . urlencode($rawTok);
                ko_send_email_if_configured(
                    $email,
                    'Reset your Karnatik Organics password',
                    "Click the link below to reset your password (expires in 1 hour):\n\n{$resetLink}\n\nIf you did not request this, ignore this email."
                );
            }
        }
        // Always non-enumerating
        ko_json(['message' => 'If an account matches that email, a password reset link has been sent.']);
    }

    if ($path === '/api/v1/auth/reset-password' && $method === 'POST') {
        ko_require_csrf();
        ko_rate_limit('reset_pw', ko_client_ip(), 10, 600);
        $b = ko_json_body();
        $tok = trim((string)($b['token'] ?? ''));
        $pw = (string)($b['new_password'] ?? $b['password'] ?? '');
        $pwErr = ko_validate_password_strength($pw);
        if ($tok === '' || $pwErr !== null) {
            ko_error(422, $pwErr ?? 'Invalid reset request.', 'validation_error');
        }
        $th = ko_hash_token($tok);
        $stmt = ko_db()->prepare('SELECT * FROM password_reset_tokens WHERE token_hash = :th AND used_at IS NULL LIMIT 1');
        $stmt->execute([':th' => $th]);
        $row = $stmt->fetch();
        if (!$row || strtotime((string)$row['expires_at'] . ' UTC') <= time()) {
            ko_error(400, 'Reset link is invalid or expired.', 'invalid_token');
        }
        $now = ko_utcnow();
        ko_db()->beginTransaction();
        ko_db()->prepare('UPDATE users SET password_hash = :pw, updated_at = :now WHERE id = :uid')->execute([':pw' => ko_hash_password($pw), ':now' => $now, ':uid' => $row['user_id']]);
        ko_db()->prepare('UPDATE password_reset_tokens SET used_at = :now WHERE id = :id')->execute([':now' => $now, ':id' => $row['id']]);
        ko_db()->prepare('UPDATE user_sessions SET revoked_at = :now WHERE user_id = :uid')->execute([':now' => $now, ':uid' => $row['user_id']]);
        ko_db()->commit();
        ko_json(['reset' => true, 'message' => 'Password updated. Please sign in again.']);
    }

    if ($path === '/api/v1/auth/change-password' && $method === 'POST') {
        ko_require_csrf();
        $cust = ko_current_customer(true);
        $b = ko_json_body();
        $current = (string)($b['current_password'] ?? '');
        $newPw = (string)($b['new_password'] ?? '');
        if (!ko_verify_password($current, $cust['password_hash'])) {
            ko_error(400, 'Current password is incorrect.', 'wrong_password');
        }
        $pwErr = ko_validate_password_strength($newPw, $cust['email_plain']);
        if ($pwErr !== null) {
            ko_error(422, $pwErr, 'weak_password');
        }
        ko_db()->prepare('UPDATE users SET password_hash = :pw, updated_at = :now WHERE id = :uid')->execute([
            ':pw' => ko_hash_password($newPw), ':now' => ko_utcnow(), ':uid' => $cust['uid'],
        ]);
        ko_json(['updated' => true]);
    }

    if ($path === '/api/v1/account/profile' && $method === 'PATCH') {
        ko_require_csrf();
        $cust = ko_current_customer(true);
        $b = ko_json_body();
        $name = isset($b['full_name']) ? ko_sanitize_text((string)$b['full_name']) : null;
        $mobile = isset($b['mobile_number']) ? trim((string)$b['mobile_number']) : null;
        $username = isset($b['username']) ? strtolower(trim((string)$b['username'])) : null;

        if ($username !== null && $username !== '') {
            if (!preg_match('/^[a-z0-9._-]{3,32}$/', $username)) {
                ko_error(422, 'Username must be 3–32 characters (letters, numbers, ., _, -).', 'invalid_username');
            }
            $uHash = ko_hash_lookup_key($username, 'customer_username');
            $dup = ko_db()->prepare('SELECT user_id FROM customer_profiles WHERE username_hash = :h AND user_id != :uid LIMIT 1');
            $dup->execute([':h' => $uHash, ':uid' => $cust['uid']]);
            if ($dup->fetch()) {
                ko_error(409, 'That username is already taken.', 'duplicate_username');
            }
            ko_db()->prepare('UPDATE customer_profiles SET username = :u, username_hash = :uh, updated_at = :now WHERE user_id = :uid')->execute([
                ':u' => ko_encrypt_pii($username), ':uh' => $uHash, ':now' => ko_utcnow(), ':uid' => $cust['uid'],
            ]);
        }
        if ($name !== null && strlen($name) >= 2) {
            ko_db()->prepare('UPDATE customer_profiles SET full_name = :n, updated_at = :now WHERE user_id = :uid')->execute([
                ':n' => ko_encrypt_pii($name), ':now' => ko_utcnow(), ':uid' => $cust['uid'],
            ]);
        }
        if ($mobile !== null && strlen($mobile) >= 10) {
            ko_db()->prepare('UPDATE customer_profiles SET mobile_number = :m, mobile_hash = :mh, updated_at = :now WHERE user_id = :uid')->execute([
                ':m' => ko_encrypt_pii($mobile), ':mh' => ko_hash_lookup_key($mobile, 'mobile'), ':now' => ko_utcnow(), ':uid' => $cust['uid'],
            ]);
        }
        ko_json(['updated' => true]);
    }

    if ($path === '/api/v1/account/wishlist' && $method === 'GET') {
        $cust = ko_current_customer(true);
        $stmt = ko_db()->prepare(
            'SELECT p.*, c.name AS category_name, c.slug AS category_slug FROM wishlist_items w
             INNER JOIN products p ON p.id = w.product_id
             INNER JOIN categories c ON c.id = p.category_id
             WHERE w.user_id = :uid ORDER BY w.created_at DESC'
        );
        $stmt->execute([':uid' => $cust['uid']]);
        $rows = $stmt->fetchAll();
        $imgMap = ko_load_product_images_map(array_column($rows, 'id'));
        ko_json(array_map(static fn($r) => ko_serialize_product($r, $imgMap[$r['id']] ?? []), $rows));
    }

    if ($path === '/api/v1/account/notifications' && $method === 'GET') {
        $cust = ko_current_customer(true);
        $stmt = ko_db()->prepare('SELECT * FROM customer_notifications WHERE user_id = :uid ORDER BY created_at DESC LIMIT 50');
        $stmt->execute([':uid' => $cust['uid']]);
        ko_json(array_map(static fn($n) => [
            'id' => ko_uuid_fmt($n['id']),
            'title' => $n['title'],
            'message' => $n['message'],
            'is_read' => (int)$n['is_read'] === 1,
            'created_at' => ko_iso_utc($n['created_at']),
        ], $stmt->fetchAll()));
    }

    if ($path === '/api/v1/account/addresses' && $method === 'GET') {
        $cust = ko_current_customer(true);
        $stmt = ko_db()->prepare('SELECT * FROM addresses WHERE user_id = :uid ORDER BY is_default DESC, created_at DESC');
        $stmt->execute([':uid' => $cust['uid']]);
        ko_json(array_map(static fn($a) => [
            'id' => ko_uuid_fmt($a['id']),
            'label' => $a['label'],
            'recipient_name' => ko_decrypt_pii($a['recipient_name']),
            'mobile_number' => ko_decrypt_pii($a['mobile_number']),
            'line1' => ko_decrypt_pii($a['line1']),
            'line2' => ko_decrypt_pii($a['line2']),
            'city' => $a['city'],
            'state' => $a['state'],
            'pincode' => $a['pincode'],
            'is_default' => (int)$a['is_default'] === 1,
        ], $stmt->fetchAll()));
    }

    if ($path === '/api/v1/account/addresses' && $method === 'POST') {
        ko_require_csrf();
        $cust = ko_current_customer(true);
        $b = ko_json_body();
        $id = ko_uuid4();
        $now = ko_utcnow();
        ko_db()->prepare(
            'INSERT INTO addresses (id, user_id, label, recipient_name, mobile_number, line1, line2, city, state, pincode, is_default, created_at, updated_at)
             VALUES (:id, :uid, :lbl, :rn, :mob, :l1, :l2, :city, :st, :pin, :def, :now, :now2)'
        )->execute([
            ':id' => ko_uuid_db($id),
            ':uid' => $cust['uid'],
            ':lbl' => ko_sanitize_text($b['label'] ?? 'Home'),
            ':rn' => ko_encrypt_pii(ko_sanitize_text($b['recipient_name'] ?? $cust['full_name_plain'])),
            ':mob' => ko_encrypt_pii(trim((string)($b['mobile_number'] ?? ''))),
            ':l1' => ko_encrypt_pii(ko_sanitize_text($b['line1'] ?? '')),
            ':l2' => !empty($b['line2']) ? ko_encrypt_pii(ko_sanitize_text($b['line2'])) : null,
            ':city' => ko_sanitize_text($b['city'] ?? ''),
            ':st' => ko_sanitize_text($b['state'] ?? 'Karnataka'),
            ':pin' => preg_replace('/\D/', '', (string)($b['pincode'] ?? '')) ?? '',
            ':def' => !empty($b['is_default']) ? 1 : 0,
            ':now' => $now,
            ':now2' => $now,
        ]);
        ko_json(['id' => $id], 201);
    }

    return false;
}
