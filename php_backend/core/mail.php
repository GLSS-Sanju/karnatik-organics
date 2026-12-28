<?php
declare(strict_types=1);

/**
 * Pure PHP STARTTLS SMTP client (zero Composer) supporting Hosty Care mailboxes and Gmail App Passwords.
 * Supports optional binary attachments (e.g., compressed monthly DB backups).
 */

function ko_smtp_read_line($socket): string
{
    $data = '';
    while (!feof($socket)) {
        $line = fgets($socket, 515);
        if ($line === false) {
            break;
        }
        $data .= $line;
        if (isset($line[3]) && $line[3] === ' ') {
            break;
        }
    }
    return $data;
}

function ko_smtp_cmd($socket, string $cmd, array $expectedCodes): bool
{
    fwrite($socket, $cmd . "\r\n");
    $resp = ko_smtp_read_line($socket);
    $code = (int)substr($resp, 0, 3);
    return in_array($code, $expectedCodes, true);
}

/**
 * @param array<int, array{filename: string, content: string, mime?: string}> $attachments
 * @return array{delivered: bool, reason: string}
 */
function ko_send_email_if_configured(
    string $toEmail,
    string $subject,
    string $bodyText,
    array $attachments = [],
    int $timeout = 20
): array {
    $cfg = ko_config();
    if (!ko_smtp_configured()) {
        return ['delivered' => false, 'reason' => 'smtp_not_configured'];
    }

    $host = $cfg['smtp_host'];
    $port = (int)$cfg['smtp_port'];
    $from = $cfg['smtp_from_email'];
    $useTls = (bool)$cfg['smtp_use_tls'];

    $scheme = ($port === 465) ? 'ssl://' : '';
    $socket = @fsockopen($scheme . $host, $port, $errno, $errstr, $timeout);
    if (!$socket) {
        return ['delivered' => false, 'reason' => 'smtp_connect_failed'];
    }
    stream_set_timeout($socket, $timeout);

    try {
        $greeting = ko_smtp_read_line($socket);
        if ((int)substr($greeting, 0, 3) !== 220) {
            return ['delivered' => false, 'reason' => 'smtp_bad_greeting'];
        }
        $ehloHost = preg_replace('/[^A-Za-z0-9.\-]/', '', (string)($_SERVER['HTTP_HOST'] ?? 'localhost')) ?: 'localhost';
        if (!ko_smtp_cmd($socket, 'EHLO ' . $ehloHost, [250])) {
            return ['delivered' => false, 'reason' => 'smtp_ehlo_failed'];
        }
        if ($useTls && $port !== 465) {
            if (!ko_smtp_cmd($socket, 'STARTTLS', [220])) {
                return ['delivered' => false, 'reason' => 'smtp_starttls_failed'];
            }
            if (!@stream_socket_enable_crypto($socket, true, STREAM_CRYPTO_METHOD_TLS_CLIENT)) {
                return ['delivered' => false, 'reason' => 'smtp_tls_handshake_failed'];
            }
            if (!ko_smtp_cmd($socket, 'EHLO ' . $ehloHost, [250])) {
                return ['delivered' => false, 'reason' => 'smtp_ehlo_tls_failed'];
            }
        }
        if ($cfg['smtp_user'] !== '' && $cfg['smtp_password'] !== '') {
            if (!ko_smtp_cmd($socket, 'AUTH LOGIN', [334])) {
                return ['delivered' => false, 'reason' => 'smtp_auth_init_failed'];
            }
            if (!ko_smtp_cmd($socket, base64_encode($cfg['smtp_user']), [334])) {
                return ['delivered' => false, 'reason' => 'smtp_auth_user_failed'];
            }
            if (!ko_smtp_cmd($socket, base64_encode($cfg['smtp_password']), [235])) {
                return ['delivered' => false, 'reason' => 'smtp_auth_pass_failed'];
            }
        }
        if (!ko_smtp_cmd($socket, 'MAIL FROM:<' . $from . '>', [250])) {
            return ['delivered' => false, 'reason' => 'smtp_mail_from_failed'];
        }
        if (!ko_smtp_cmd($socket, 'RCPT TO:<' . $toEmail . '>', [250, 251])) {
            return ['delivered' => false, 'reason' => 'smtp_rcpt_failed'];
        }
        if (!ko_smtp_cmd($socket, 'DATA', [354])) {
            return ['delivered' => false, 'reason' => 'smtp_data_init_failed'];
        }

        $safeSubject = str_replace(["\r", "\n"], '', $subject);
        $headers = [
            'From: Karnatik Organics <' . $from . '>',
            'To: <' . $toEmail . '>',
            'Subject: =?UTF-8?B?' . base64_encode($safeSubject) . '?=',
            'MIME-Version: 1.0',
            'Date: ' . date('r'),
        ];

        if (empty($attachments)) {
            $headers[] = 'Content-Type: text/plain; charset=UTF-8';
            $headers[] = 'Content-Transfer-Encoding: base64';
            $payload = implode("\r\n", $headers) . "\r\n\r\n" . chunk_split(base64_encode($bodyText));
        } else {
            $boundary = 'ko_' . bin2hex(random_bytes(12));
            $headers[] = 'Content-Type: multipart/mixed; boundary="' . $boundary . '"';
            $parts = [];
            $parts[] = "--{$boundary}\r\n"
                . "Content-Type: text/plain; charset=UTF-8\r\n"
                . "Content-Transfer-Encoding: base64\r\n\r\n"
                . chunk_split(base64_encode($bodyText));
            foreach ($attachments as $att) {
                $fname = preg_replace('/[^A-Za-z0-9._-]/', '_', $att['filename']) ?: 'backup.gz';
                $mime = $att['mime'] ?? 'application/gzip';
                $parts[] = "--{$boundary}\r\n"
                    . "Content-Type: {$mime}; name=\"{$fname}\"\r\n"
                    . "Content-Disposition: attachment; filename=\"{$fname}\"\r\n"
                    . "Content-Transfer-Encoding: base64\r\n\r\n"
                    . chunk_split(base64_encode($att['content']));
            }
            $parts[] = "--{$boundary}--";
            $payload = implode("\r\n", $headers) . "\r\n\r\n" . implode("\r\n", $parts);
        }

        // Dot-stuff lines beginning with '.'
        $payload = preg_replace('/^\./m', '..', $payload) ?? $payload;
        fwrite($socket, $payload . "\r\n.\r\n");
        $resp = ko_smtp_read_line($socket);
        @ko_smtp_cmd($socket, 'QUIT', [221]);
        if ((int)substr($resp, 0, 3) === 250) {
            return ['delivered' => true, 'reason' => 'sent'];
        }
        return ['delivered' => false, 'reason' => 'smtp_send_rejected'];
    } catch (Throwable) {
        return ['delivered' => false, 'reason' => 'smtp_error'];
    } finally {
        fclose($socket);
    }
}
