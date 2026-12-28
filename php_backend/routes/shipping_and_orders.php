<?php
declare(strict_types=1);

/**
 * Customer order cancel/detail, wishlist mutations, reviews, and Shiprocket shipping routes.
 */

function ko_handle_shipping_and_orders_routes(string $method, string $path): bool
{
    // Customer Wishlist add/remove
    if (preg_match('#^/api/v1/account/wishlist/([a-f0-9\-]+)$#i', $path, $m)) {
        $cust = ko_current_customer(true);
        $pid = ko_uuid_db($m[1]);
        if ($method === 'POST') {
            ko_require_csrf();
            $ex = ko_db()->prepare('SELECT id FROM wishlist_items WHERE user_id = :u AND product_id = :p LIMIT 1');
            $ex->execute([':u' => $cust['uid'], ':p' => $pid]);
            if (!$ex->fetchColumn()) {
                ko_db()->prepare('INSERT INTO wishlist_items (id, user_id, product_id, created_at) VALUES (:id, :u, :p, :now)')
                    ->execute([':id' => ko_uuid_db(ko_uuid4()), ':u' => $cust['uid'], ':p' => $pid, ':now' => ko_utcnow()]);
            }
            ko_json(['saved' => true], 201);
        }
        if ($method === 'DELETE') {
            ko_require_csrf();
            ko_db()->prepare('DELETE FROM wishlist_items WHERE user_id = :u AND product_id = :p')->execute([':u' => $cust['uid'], ':p' => $pid]);
            ko_json(['removed' => true]);
        }
    }

    // Order Cancel (strict 24-hour window)
    if (preg_match('#^/api/v1/orders/([A-Za-z0-9\-]+)/cancel$#', $path, $m) && $method === 'POST') {
        ko_require_csrf();
        $cust = ko_current_customer(true);
        $st = ko_db()->prepare('SELECT * FROM orders WHERE order_number = :onum AND user_id = :uid LIMIT 1');
        $st->execute([':onum' => $m[1], ':uid' => $cust['uid']]);
        $order = $st->fetch();
        if (!$order) {
            ko_error(404, 'Order not found.', 'not_found');
        }
        if (!in_array($order['status'], ['order_placed', 'order_confirmed'], true)) {
            ko_error(409, 'Order can no longer be cancelled at this stage.', 'cancel_locked');
        }
        if ((time() - strtotime((string)$order['created_at'] . ' UTC')) > 86400) {
            ko_error(409, 'Cancellation window (24 hours) has expired.', 'cancel_locked');
        }
        $db = ko_db();
        $db->beginTransaction();
        $items = $db->prepare('SELECT product_id, quantity FROM order_items WHERE order_id = :oid');
        $items->execute([':oid' => $order['id']]);
        foreach ($items->fetchAll() as $it) {
            $db->prepare('UPDATE inventory SET available_quantity = available_quantity + :q, updated_at = :now WHERE product_id = :pid')
                ->execute([':q' => (int)$it['quantity'], ':now' => ko_utcnow(), ':pid' => $it['product_id']]);
        }
        $db->prepare("UPDATE orders SET status = 'cancelled', updated_at = :now WHERE id = :id")
            ->execute([':now' => ko_utcnow(), ':id' => $order['id']]);
        $db->commit();
        ko_json(['cancelled' => true, 'order_number' => $order['order_number']]);
    }

    // Shiprocket Tracking (Owner or Admin)
    if (preg_match('#^/api/v1/orders/([A-Za-z0-9\-]+)/shiprocket/track$#', $path, $m) && $method === 'GET') {
        $cust = ko_current_customer(false);
        $adm = ko_current_admin(false);
        if (!$cust && !$adm) {
            ko_error(401, 'Authentication required.', 'unauthorized');
        }
        $st = ko_db()->prepare('SELECT * FROM orders WHERE order_number = :onum LIMIT 1');
        $st->execute([':onum' => $m[1]]);
        $order = $st->fetch();
        if (!$order) {
            ko_error(404, 'Order not found.', 'not_found');
        }
        if (!$adm && $order['user_id'] !== $cust['uid']) {
            ko_error(403, 'Access denied.', 'forbidden');
        }
        ko_json([
            'order_number' => $order['order_number'],
            'awb_code' => $order['shiprocket_awb_code'] ?? null,
            'courier_name' => $order['shiprocket_courier_name'] ?? null,
            'tracking_status' => $order['shiprocket_tracking_status'] ?? 'pending',
            'tracking_url' => $order['shiprocket_tracking_url'] ?? null,
        ]);
    }

    // Shiprocket Webhook (constant-time token check)
    if ($path === '/api/v1/shipping/shiprocket/webhook' && $method === 'POST') {
        $expected = ko_config()['shiprocket_webhook_token'];
        if ($expected === '') {
            ko_error(503, 'Shiprocket webhook token not configured.', 'webhook_unavailable');
        }
        $provided = (string)($_SERVER['HTTP_X_API_KEY'] ?? '');
        if ($provided === '' || !hash_equals($expected, $provided)) {
            ko_error(403, 'Invalid webhook token.', 'invalid_token');
        }
        $b = ko_json_body();
        $awb = trim((string)($b['awb'] ?? $b['awb_code'] ?? ''));
        $status = ko_sanitize_text($b['current_status'] ?? $b['status'] ?? '');
        if ($awb !== '' && $status !== '') {
            ko_db()->prepare('UPDATE orders SET shiprocket_tracking_status = :st, updated_at = :now WHERE shiprocket_awb_code = :awb')
                ->execute([':st' => $status, ':now' => ko_utcnow(), ':awb' => $awb]);
        }
        ko_json(['received' => true]);
    }

    return false;
}
