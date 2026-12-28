<?php
declare(strict_types=1);

/**
 * Catalogue, Cart, Checkout, Orders, Razorpay Payments (fail-closed), Shiprocket & Spin Wheel routes.
 */

function ko_get_or_create_cart_id(string $userUid): string
{
    $stmt = ko_db()->prepare('SELECT id FROM carts WHERE user_id = :uid LIMIT 1');
    $stmt->execute([':uid' => $userUid]);
    $row = $stmt->fetch();
    if ($row) {
        return $row['id'];
    }
    $cid = ko_uuid_db(ko_uuid4());
    $now = ko_utcnow();
    ko_db()->prepare('INSERT INTO carts (id, user_id, created_at, updated_at) VALUES (:id, :uid, :now, :now2)')
        ->execute([':id' => $cid, ':uid' => $userUid, ':now' => $now, ':now2' => $now]);
    return $cid;
}

function ko_build_cart_payload(string $userUid, ?string $buyerState = null): array
{
    $s = ko_store_settings();
    $cartId = ko_get_or_create_cart_id($userUid);
    $stmt = ko_db()->prepare(
        'SELECT ci.id AS item_id, ci.quantity, p.*, c.name AS category_name, c.slug AS category_slug,
                COALESCE(i.available_quantity, 0) AS available_quantity, COALESCE(i.low_stock_threshold, 5) AS low_stock_threshold
         FROM cart_items ci
         INNER JOIN products p ON p.id = ci.product_id
         INNER JOIN categories c ON c.id = p.category_id
         LEFT JOIN inventory i ON i.product_id = p.id
         WHERE ci.cart_id = :cid ORDER BY ci.id ASC'
    );
    $stmt->execute([':cid' => $cartId]);
    $rows = $stmt->fetchAll();
    $imgMap = ko_load_product_images_map(array_column($rows, 'id'));

    $items = [];
    $subtotal = 0.0;
    $taxableTotal = 0.0;
    $taxTotal = 0.0;
    $cgstTotal = 0.0;
    $sgstTotal = 0.0;
    $igstTotal = 0.0;
    $gstEnabled = (int)($s['gst_enabled'] ?? 0) === 1;
    $defaultGst = (float)($s['default_gst_percent'] ?? 18.0);
    $gstMode = (string)($s['gst_price_mode'] ?? 'inclusive');
    $sellerState = (string)($s['business_state'] ?? 'Karnataka');
    $stateToUse = $buyerState ?: $sellerState;

    foreach ($rows as $r) {
        $qty = max(1, (int)$r['quantity']);
        $lineTotal = round((float)$r['price_inr'] * $qty, 2);
        $subtotal += $lineTotal;
        $rate = $r['gst_percent'] !== null ? (float)$r['gst_percent'] : $defaultGst;
        $gst = $gstEnabled
            ? ko_gst_compute_line($lineTotal, $rate, $gstMode, $sellerState, $stateToUse)
            : ['taxable' => $lineTotal, 'tax' => 0.0, 'cgst' => 0.0, 'sgst' => 0.0, 'igst' => 0.0, 'gross' => $lineTotal];
        $taxableTotal += $gst['taxable'];
        $taxTotal += $gst['tax'];
        $cgstTotal += $gst['cgst'];
        $sgstTotal += $gst['sgst'];
        $igstTotal += $gst['igst'];
        $items[] = [
            'id' => ko_uuid_fmt($r['item_id']),
            'product_id' => ko_uuid_fmt($r['id']),
            'quantity' => $qty,
            'line_total_inr' => $lineTotal,
            'gst_percent' => $gstEnabled ? $rate : 0.0,
            'gst_amount_inr' => $gst['tax'],
            'product' => ko_serialize_product($r, $imgMap[$r['id']] ?? []),
        ];
    }

    $threshold = (float)($s['free_shipping_threshold_inr'] ?? 799.0);
    $shippingFee = ($subtotal > 0 && $subtotal < $threshold) ? (float)($s['shipping_fee_inr'] ?? 60.0) : 0.0;
    $exclusiveExtra = ($gstEnabled && $gstMode === 'exclusive') ? $taxTotal : 0.0;
    $grandTotal = round($subtotal + $exclusiveExtra + $shippingFee, 2);

    return [
        'items' => $items,
        'subtotal_inr' => round($subtotal, 2),
        'shipping_fee_inr' => round($shippingFee, 2),
        'gst_enabled' => $gstEnabled,
        'gst_price_mode' => $gstMode,
        'taxable_amount_inr' => round($taxableTotal, 2),
        'gst_total_inr' => round($taxTotal, 2),
        'cgst_inr' => round($cgstTotal, 2),
        'sgst_inr' => round($sgstTotal, 2),
        'igst_inr' => round($igstTotal, 2),
        'total_inr' => $grandTotal,
    ];
}

function ko_handle_shop_routes(string $method, string $path): bool
{
    if ($path === '/api/v1/categories' && $method === 'GET') {
        $rows = ko_db()->query('SELECT * FROM categories WHERE is_active = 1 ORDER BY name ASC')->fetchAll();
        ko_json(array_map(static fn($c) => [
            'id' => ko_uuid_fmt($c['id']),
            'name' => $c['name'],
            'slug' => $c['slug'],
            'description' => (string)($c['description'] ?? ''),
        ], $rows));
    }

    if ($path === '/api/v1/products' && $method === 'GET') {
        $where = ['p.is_active = 1'];
        $params = [];
        $q = trim((string)($_GET['q'] ?? $_GET['search'] ?? ''));
        if ($q !== '') {
            $where[] = '(p.name LIKE :q OR p.short_description LIKE :q2 OR p.ingredients LIKE :q3)';
            $like = '%' . $q . '%';
            $params[':q'] = $like;
            $params[':q2'] = $like;
            $params[':q3'] = $like;
        }
        if (!empty($_GET['category'])) {
            $where[] = 'c.slug = :cat';
            $params[':cat'] = trim((string)$_GET['category']);
        }
        if (isset($_GET['featured']) && in_array(strtolower((string)$_GET['featured']), ['true', '1'], true)) {
            $where[] = 'p.is_featured = 1';
        }
        if (isset($_GET['bestseller']) && in_array(strtolower((string)$_GET['bestseller']), ['true', '1'], true)) {
            $where[] = 'p.is_bestseller = 1';
        }
        if (isset($_GET['in_stock']) && in_array(strtolower((string)$_GET['in_stock']), ['true', '1'], true)) {
            $where[] = 'COALESCE(i.available_quantity, 0) > 0';
        }
        $whereSql = implode(' AND ', $where);
        $page = max(1, (int)($_GET['page'] ?? 1));
        $perPage = max(1, min(100, (int)($_GET['per_page'] ?? $_GET['limit'] ?? 24)));
        $offset = ($page - 1) * $perPage;

        $countStmt = ko_db()->prepare("SELECT COUNT(*) FROM products p INNER JOIN categories c ON c.id = p.category_id LEFT JOIN inventory i ON i.product_id = p.id WHERE $whereSql");
        $countStmt->execute($params);
        $total = (int)$countStmt->fetchColumn();

        $sql = "SELECT p.*, c.name AS category_name, c.slug AS category_slug,
                       COALESCE(i.available_quantity, 0) AS available_quantity, COALESCE(i.low_stock_threshold, 5) AS low_stock_threshold
                FROM products p
                INNER JOIN categories c ON c.id = p.category_id
                LEFT JOIN inventory i ON i.product_id = p.id
                WHERE $whereSql ORDER BY p.is_featured DESC, p.created_at DESC LIMIT $perPage OFFSET $offset";
        $stmt = ko_db()->prepare($sql);
        $stmt->execute($params);
        $rows = $stmt->fetchAll();
        $ids = array_column($rows, 'id');
        $imgMap = ko_load_product_images_map($ids);
        $vidMap = ko_load_product_videos_map($ids);
        $out = array_map(static fn($r) => ko_serialize_product($r, $imgMap[$r['id']] ?? [], $vidMap[$r['id']] ?? []), $rows);
        ko_json($out, 200, [
            'X-Total-Count' => (string)$total,
            'X-Total-Pages' => (string)max(1, (int)ceil($total / $perPage)),
            'Cache-Control' => $q === '' ? 'public, max-age=30' : 'no-store',
        ]);
    }

    if (preg_match('#^/api/v1/products/([a-zA-Z0-9\-_]+)$#', $path, $m) && $method === 'GET') {
        $stmt = ko_db()->prepare(
            'SELECT p.*, c.name AS category_name, c.slug AS category_slug,
                    COALESCE(i.available_quantity, 0) AS available_quantity, COALESCE(i.low_stock_threshold, 5) AS low_stock_threshold
             FROM products p
             INNER JOIN categories c ON c.id = p.category_id
             LEFT JOIN inventory i ON i.product_id = p.id
             WHERE p.slug = :slug AND p.is_active = 1 LIMIT 1'
        );
        $stmt->execute([':slug' => $m[1]]);
        $row = $stmt->fetch();
        if (!$row) {
            ko_error(404, 'Product not found.', 'not_found');
        }
        $imgMap = ko_load_product_images_map([$row['id']]);
        $vidMap = ko_load_product_videos_map([$row['id']]);
        $revStmt = ko_db()->prepare('SELECT * FROM reviews WHERE product_id = :pid AND is_approved = 1 ORDER BY created_at DESC LIMIT 50');
        $revStmt->execute([':pid' => $row['id']]);
        $reviews = array_map(static fn($rv) => [
            'id' => ko_uuid_fmt($rv['id']),
            'author_name' => ko_decrypt_pii($rv['author_name'] ?? 'Customer'),
            'rating' => (int)$rv['rating'],
            'comment' => (string)($rv['comment'] ?? ''),
            'verified_purchase' => (int)($rv['verified_purchase'] ?? 0) === 1,
            'created_at' => ko_iso_utc($rv['created_at']),
        ], $revStmt->fetchAll());
        $data = ko_serialize_product($row, $imgMap[$row['id']] ?? [], $vidMap[$row['id']] ?? []);
        $data['reviews'] = $reviews;
        ko_json($data);
    }

    if ($path === '/api/v1/cart' && $method === 'GET') {
        $cust = ko_current_customer(true);
        ko_json(ko_build_cart_payload($cust['uid'], $_GET['state'] ?? null));
    }

    if ($path === '/api/v1/cart/items' && $method === 'POST') {
        ko_require_csrf();
        $cust = ko_current_customer(true);
        $b = ko_json_body();
        $pidRaw = (string)($b['product_id'] ?? '');
        $qty = (int)($b['quantity'] ?? 1);
        if ($pidRaw === '' || $qty < 1 || $qty > 50) {
            ko_error(422, 'Valid product and positive quantity required.', 'validation_error');
        }
        $pid = ko_uuid_db($pidRaw);
        $pStmt = ko_db()->prepare('SELECT p.id, COALESCE(i.available_quantity, 0) AS available_quantity FROM products p LEFT JOIN inventory i ON i.product_id = p.id WHERE p.id = :id AND p.is_active = 1 LIMIT 1');
        $pStmt->execute([':id' => $pid]);
        $prod = $pStmt->fetch();
        if (!$prod) {
            ko_error(404, 'Product not found.', 'not_found');
        }
        $cartId = ko_get_or_create_cart_id($cust['uid']);
        $ex = ko_db()->prepare('SELECT id, quantity FROM cart_items WHERE cart_id = :cid AND product_id = :pid LIMIT 1');
        $ex->execute([':cid' => $cartId, ':pid' => $pid]);
        $item = $ex->fetch();
        $newQty = min((int)$prod['available_quantity'], ($item ? (int)$item['quantity'] : 0) + $qty);
        if ($newQty < 1) {
            ko_error(409, 'Product is out of stock.', 'out_of_stock');
        }
        $now = ko_utcnow();
        if ($item) {
            ko_db()->prepare('UPDATE cart_items SET quantity = :q WHERE id = :id')->execute([':q' => $newQty, ':id' => $item['id']]);
        } else {
            ko_db()->prepare('INSERT INTO cart_items (id, cart_id, product_id, quantity) VALUES (:id, :cid, :pid, :q)')
                ->execute([':id' => ko_uuid_db(ko_uuid4()), ':cid' => $cartId, ':pid' => $pid, ':q' => $newQty]);
        }
        ko_json(ko_build_cart_payload($cust['uid']));
    }

    if (preg_match('#^/api/v1/cart/items/([a-f0-9\-]+)$#i', $path, $m) && $method === 'PATCH') {
        ko_require_csrf();
        $cust = ko_current_customer(true);
        $b = ko_json_body();
        $qty = (int)($b['quantity'] ?? 0);
        $itemId = ko_uuid_db($m[1]);
        $cartId = ko_get_or_create_cart_id($cust['uid']);
        if ($qty <= 0) {
            ko_db()->prepare('DELETE FROM cart_items WHERE id = :id AND cart_id = :cid')->execute([':id' => $itemId, ':cid' => $cartId]);
        } else {
            ko_db()->prepare('UPDATE cart_items SET quantity = :q WHERE id = :id AND cart_id = :cid')->execute([':q' => min(50, $qty), ':id' => $itemId, ':cid' => $cartId]);
        }
        ko_json(ko_build_cart_payload($cust['uid']));
    }

    if (preg_match('#^/api/v1/cart/items/([a-f0-9\-]+)$#i', $path, $m) && $method === 'DELETE') {
        ko_require_csrf();
        $cust = ko_current_customer(true);
        $cartId = ko_get_or_create_cart_id($cust['uid']);
        ko_db()->prepare('DELETE FROM cart_items WHERE id = :id AND cart_id = :cid')->execute([':id' => ko_uuid_db($m[1]), ':cid' => $cartId]);
        ko_json(ko_build_cart_payload($cust['uid']));
    }

    if ($path === '/api/v1/orders' && $method === 'GET') {
        $cust = ko_current_customer(true);
        $stmt = ko_db()->prepare('SELECT * FROM orders WHERE user_id = :uid ORDER BY created_at DESC LIMIT 50');
        $stmt->execute([':uid' => $cust['uid']]);
        $orders = array_map(static function (array $o): array {
            $createdTs = strtotime((string)$o['created_at'] . ' UTC');
            $canCancel = in_array($o['status'], ['order_placed', 'order_confirmed'], true) && ((time() - $createdTs) <= 86400);
            return [
                'id' => ko_uuid_fmt($o['id']),
                'order_number' => $o['order_number'],
                'order_status' => $o['status'],
                'status' => $o['status'],
                'payment_status' => $o['payment_status'],
                'payment_method' => $o['payment_method'],
                'subtotal_inr' => (float)$o['subtotal_inr'],
                'discount_inr' => (float)($o['discount_inr'] ?? 0),
                'shipping_fee_inr' => (float)($o['shipping_charge_inr'] ?? 0),
                'gst_total_inr' => (float)($o['total_gst_inr'] ?? 0),
                'total_inr' => (float)$o['total_inr'],
                'can_cancel' => $canCancel,
                'created_at' => ko_iso_utc($o['created_at']),
                'shiprocket_awb_code' => $o['shiprocket_awb_code'] ?? null,
                'shiprocket_tracking_status' => $o['shiprocket_tracking_status'] ?? null,
            ];
        }, $stmt->fetchAll());
        ko_json($orders);
    }

    if ($path === '/api/v1/orders' && $method === 'POST') {
        ko_require_csrf();
        $cust = ko_current_customer(true);
        $b = ko_json_body();
        $paymentMethod = strtolower(trim((string)($b['payment_method'] ?? 'cod')));
        $shipState = ko_sanitize_text($b['shipping_state'] ?? 'Karnataka');
        $cart = ko_build_cart_payload($cust['uid'], $shipState);
        if (empty($cart['items'])) {
            ko_error(400, 'Your cart is empty.', 'empty_cart');
        }
        $orderId = ko_uuid4();
        $orderNumber = 'KO-' . gmdate('Ymd') . '-' . strtoupper(bin2hex(random_bytes(3)));
        $now = ko_utcnow();
        $s = ko_store_settings();
        $db = ko_db();
        $db->beginTransaction();
        try {
            $forUpd = ko_for_update_clause();
            foreach ($cart['items'] as $item) {
                $pidDb = ko_uuid_db($item['product_id']);
                $st = $db->prepare("SELECT available_quantity FROM inventory WHERE product_id = :id$forUpd");
                $st->execute([':id' => $pidDb]);
                $avail = (int)$st->fetchColumn();
                if ($avail < $item['quantity']) {
                    $db->rollBack();
                    ko_error(409, 'Insufficient stock for ' . $item['product']['name'], 'out_of_stock');
                }
                $db->prepare('UPDATE inventory SET available_quantity = available_quantity - :q, updated_at = :now WHERE product_id = :id')
                    ->execute([':q' => $item['quantity'], ':now' => $now, ':id' => $pidDb]);
            }
            $invoiceNo = ($cart['gst_enabled'] ? ($s['invoice_prefix'] ?? 'KO-INV') . '-' . gmdate('Ymd') . '-' . strtoupper(bin2hex(random_bytes(2))) : null);
            $pmNorm = in_array($paymentMethod, ['cod', 'upi_manual', 'gateway'], true) ? $paymentMethod : 'cod';
            $pStatus = ($pmNorm === 'cod') ? 'pending_collection' : 'verification_pending';
            $db->prepare(
                'INSERT INTO orders (
                    id, order_number, user_id,
                    customer_name_snapshot, customer_email_snapshot, customer_mobile_snapshot, shipping_address_snapshot,
                    subtotal_inr, discount_inr, shipping_charge_inr, total_inr,
                    invoice_number, gst_enabled_snapshot, gstin_snapshot, gst_price_mode_snapshot, gst_place_of_supply,
                    taxable_value_inr, cgst_inr, sgst_inr, igst_inr, total_gst_inr,
                    status, gps_verified, delivery_otp_attempts, payment_status, payment_method, created_at, updated_at
                ) VALUES (
                    :id, :onum, :uid,
                    :cname, :cem, :cmob, :addr,
                    :sub, 0, :ship, :tot,
                    :inv, :gsten, :gstin, :gmode, :pos,
                    :taxable, :cgst, :sgst, :igst, :gstt,
                    \'order_placed\', 0, 0, :pst, :pm, :now, :now2
                )'
            )->execute([
                ':id' => ko_uuid_db($orderId),
                ':onum' => $orderNumber,
                ':uid' => $cust['uid'],
                ':cname' => ko_encrypt_pii($cust['full_name_plain']),
                ':cem' => ko_encrypt_pii($cust['email_plain']),
                ':cmob' => ko_encrypt_pii(trim((string)($b['mobile_number'] ?? ''))),
                ':addr' => json_encode($b['shipping_address'] ?? $b, JSON_UNESCAPED_UNICODE),
                ':sub' => $cart['subtotal_inr'],
                ':ship' => $cart['shipping_fee_inr'],
                ':tot' => $cart['total_inr'],
                ':inv' => $invoiceNo,
                ':gsten' => $cart['gst_enabled'] ? 1 : 0,
                ':gstin' => (string)($s['gstin'] ?? ''),
                ':gmode' => $cart['gst_price_mode'],
                ':pos' => $shipState,
                ':taxable' => $cart['taxable_amount_inr'],
                ':cgst' => $cart['cgst_inr'],
                ':sgst' => $cart['sgst_inr'],
                ':igst' => $cart['igst_inr'],
                ':gstt' => $cart['gst_total_inr'],
                ':pst' => $pStatus,
                ':pm' => $pmNorm,
                ':now' => $now,
                ':now2' => $now,
            ]);
            foreach ($cart['items'] as $item) {
                $db->prepare(
                    'INSERT INTO order_items (
                        id, order_id, product_id, product_name_snapshot, weight_grams_snapshot,
                        unit_price_inr, unit_cost_inr, quantity, line_total_inr,
                        hsn_code_snapshot, gst_percent_snapshot, taxable_value_inr, gst_amount_inr, cgst_inr, sgst_inr, igst_inr
                    ) VALUES (
                        :id, :oid, :pid, :pn, :wg,
                        :up, :uc, :q, :lt,
                        :hsn, :gp, :tv, :ga, :cgst, :sgst, :igst
                    )'
                )->execute([
                    ':id' => ko_uuid_db(ko_uuid4()),
                    ':oid' => ko_uuid_db($orderId),
                    ':pid' => ko_uuid_db($item['product_id']),
                    ':pn' => $item['product']['name'],
                    ':wg' => (int)($item['product']['weight_grams'] ?? 100),
                    ':up' => $item['product']['price_inr'],
                    ':uc' => 0,
                    ':q' => $item['quantity'],
                    ':lt' => $item['line_total_inr'],
                    ':hsn' => (string)($item['product']['hsn_code'] ?? ''),
                    ':gp' => $item['gst_percent'],
                    ':tv' => $item['line_total_inr'],
                    ':ga' => $item['gst_amount_inr'],
                    ':cgst' => 0,
                    ':sgst' => 0,
                    ':igst' => 0,
                ]);
            }
            $cartId = ko_get_or_create_cart_id($cust['uid']);
            $db->prepare('DELETE FROM cart_items WHERE cart_id = :cid')->execute([':cid' => $cartId]);
            $db->commit();
        } catch (Throwable $e) {
            if ($db->inTransaction()) {
                $db->rollBack();
            }
            ko_error(500, 'Could not place order.', 'order_failed');
        }
        ko_send_email_if_configured(
            $cust['email_plain'],
            "Order Placed: {$orderNumber}",
            "Thank you for shopping with Karnatik Organics.\nOrder Number: {$orderNumber}\nTotal: INR {$cart['total_inr']}"
        );
        ko_json([
            'id' => $orderId,
            'order_number' => $orderNumber,
            'order_status' => 'order_placed',
            'status' => 'order_placed',
            'payment_status' => ($paymentMethod === 'cod' ? 'pending_collection' : 'verification_pending'),
            'total_inr' => $cart['total_inr'],
            'invoice_prefix' => $s['invoice_prefix'] ?? 'KO-INV',
        ], 201);
    }

    if ($path === '/api/v1/payments/razorpay/create-order' && $method === 'POST') {
        ko_require_csrf();
        $cust = ko_current_customer(true);
        $cfg = ko_config();
        if (!ko_razorpay_live_configured() && !$cfg['allow_mock_payments']) {
            ko_error(503, 'Online payment gateway is not configured yet. Choose COD or configure Razorpay keys.', 'payment_gateway_unavailable');
        }
        $b = ko_json_body();
        $orderNumber = trim((string)($b['order_number'] ?? ''));
        $stmt = ko_db()->prepare('SELECT * FROM orders WHERE order_number = :onum AND user_id = :uid LIMIT 1');
        $stmt->execute([':onum' => $orderNumber, ':uid' => $cust['uid']]);
        $order = $stmt->fetch();
        if (!$order) {
            ko_error(404, 'Order not found.', 'not_found');
        }
        if ($order['payment_status'] === 'paid') {
            ko_error(409, 'Order is already paid.', 'already_paid');
        }
        $amountPaise = (int)round(((float)$order['total_inr']) * 100);
        if (ko_razorpay_live_configured()) {
            $ch = curl_init('https://api.razorpay.com/v1/orders');
            curl_setopt_array($ch, [
                CURLOPT_POST => true,
                CURLOPT_RETURNTRANSFER => true,
                CURLOPT_USERPWD => $cfg['razorpay_key_id'] . ':' . $cfg['razorpay_key_secret'],
                CURLOPT_HTTPHEADER => ['Content-Type: application/json'],
                CURLOPT_POSTFIELDS => json_encode(['amount' => $amountPaise, 'currency' => 'INR', 'receipt' => $order['order_number']]),
                CURLOPT_TIMEOUT => 15,
            ]);
            $respRaw = curl_exec($ch);
            $code = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
            curl_close($ch);
            $rzp = is_string($respRaw) ? json_decode($respRaw, true) : null;
            if ($code < 200 || $code >= 300 || !isset($rzp['id'])) {
                ko_error(502, 'Unable to initialize Razorpay order.', 'gateway_error');
            }
            $rzpOrderId = (string)$rzp['id'];
            $keyId = $cfg['razorpay_key_id'];
            $mode = 'live';
        } else {
            $rzpOrderId = 'order_mock_' . bin2hex(random_bytes(8));
            $keyId = 'rzp_test_mock';
            $mode = 'mock';
        }
        ko_db()->prepare('UPDATE orders SET razorpay_order_id = :rid, updated_at = :now WHERE id = :id')
            ->execute([':rid' => $rzpOrderId, ':now' => ko_utcnow(), ':id' => $order['id']]);
        ko_json([
            'order_number' => $order['order_number'],
            'razorpay_order_id' => $rzpOrderId,
            'amount_paise' => $amountPaise,
            'currency' => 'INR',
            'key_id' => $keyId,
            'mode' => $mode,
        ]);
    }

    if ($path === '/api/v1/payments/razorpay/mock-signature' && $method === 'POST') {
        ko_require_csrf();
        ko_current_customer(true);
        if (ko_razorpay_live_configured() || !ko_config()['allow_mock_payments']) {
            ko_error(403, 'Mock payment signatures are disabled.', 'mock_disabled');
        }
        $b = ko_json_body();
        $oid = (string)($b['razorpay_order_id'] ?? '');
        $pid = (string)($b['razorpay_payment_id'] ?? ('pay_mock_' . bin2hex(random_bytes(6))));
        $sig = hash_hmac('sha256', $oid . '|' . $pid, 'mock_razorpay_secret_dev_only');
        ko_json(['razorpay_order_id' => $oid, 'razorpay_payment_id' => $pid, 'razorpay_signature' => $sig]);
    }

    if ($path === '/api/v1/payments/razorpay/verify' && $method === 'POST') {
        ko_require_csrf();
        $cust = ko_current_customer(true);
        $cfg = ko_config();
        $secret = ko_razorpay_live_configured()
            ? $cfg['razorpay_key_secret']
            : ($cfg['allow_mock_payments'] ? 'mock_razorpay_secret_dev_only' : '');
        if ($secret === '') {
            ko_error(503, 'Payment gateway verification is unavailable.', 'payment_gateway_unavailable');
        }
        $b = ko_json_body();
        $rzpOrderId = trim((string)($b['razorpay_order_id'] ?? ''));
        $rzpPayId = trim((string)($b['razorpay_payment_id'] ?? ''));
        $rzpSig = trim((string)($b['razorpay_signature'] ?? ''));
        $expected = hash_hmac('sha256', $rzpOrderId . '|' . $rzpPayId, $secret);
        if (!hash_equals($expected, $rzpSig)) {
            ko_error(400, 'Invalid payment signature.', 'invalid_signature');
        }
        $stmt = ko_db()->prepare('SELECT * FROM orders WHERE razorpay_order_id = :rid AND user_id = :uid LIMIT 1');
        $stmt->execute([':rid' => $rzpOrderId, ':uid' => $cust['uid']]);
        $order = $stmt->fetch();
        if (!$order) {
            ko_error(404, 'Matching order not found.', 'not_found');
        }
        if ($order['payment_status'] === 'paid') {
            ko_json(['verified' => true, 'order_number' => $order['order_number'], 'payment_status' => 'paid']);
        }
        ko_db()->prepare("UPDATE orders SET payment_status = 'paid', status = 'order_confirmed', razorpay_payment_id = :pid, razorpay_signature = :sig, updated_at = :now WHERE id = :id")
            ->execute([':pid' => $rzpPayId, ':sig' => $rzpSig, ':now' => ko_utcnow(), ':id' => $order['id']]);
        ko_json(['verified' => true, 'order_number' => $order['order_number'], 'payment_status' => 'paid']);
    }

    if ($path === '/api/v1/payments/razorpay/webhook' && $method === 'POST') {
        $cfg = ko_config();
        $secret = $cfg['razorpay_webhook_secret'] !== ''
            ? $cfg['razorpay_webhook_secret']
            : ($cfg['allow_mock_payments'] ? 'mock_razorpay_webhook_dev_only' : '');
        if ($secret === '') {
            ko_error(503, 'Webhook secret not configured.', 'webhook_unavailable');
        }
        $sig = (string)($_SERVER['HTTP_X_RAZORPAY_SIGNATURE'] ?? '');
        if (!ko_verify_webhook_signature(ko_raw_body(), 'sha256=' . $sig, $secret)) {
            ko_error(400, 'Invalid webhook signature.', 'invalid_signature');
        }
        $event = ko_json_body();
        $evtType = (string)($event['event'] ?? '');
        $entity = $event['payload']['payment']['entity'] ?? [];
        $rzpOrderId = (string)($entity['order_id'] ?? '');
        if ($rzpOrderId !== '' && $evtType === 'payment.captured') {
            ko_db()->prepare("UPDATE orders SET payment_status = 'paid', razorpay_payment_id = :pid, updated_at = :now WHERE razorpay_order_id = :rid")
                ->execute([':pid' => (string)($entity['id'] ?? ''), ':now' => ko_utcnow(), ':rid' => $rzpOrderId]);
        }
        ko_json(['received' => true]);
    }

    if ($path === '/api/v1/spin-wheel/spin' && $method === 'POST') {
        ko_require_csrf();
        $cust = ko_current_customer(true);
        ko_rate_limit('spin_wheel', $cust['uid'], 10, 300);
        $cfg = ko_db()->query('SELECT * FROM spin_wheel_config LIMIT 1')->fetch();
        if (!$cfg || (int)$cfg['is_enabled'] !== 1) {
            ko_error(400, 'Spin wheel is currently turned off.', 'spin_disabled');
        }
        $usedStmt = ko_db()->prepare('SELECT COUNT(*) FROM spin_wheel_entries WHERE user_id = :uid');
        $usedStmt->execute([':uid' => $cust['uid']]);
        if ((int)$usedStmt->fetchColumn() >= (int)($cfg['max_spins_per_customer'] ?? 1)) {
            ko_error(409, 'You have used all available spins.', 'spin_limit_reached');
        }
        $slices = ko_db()->query('SELECT * FROM spin_wheel_slices WHERE is_active = 1 ORDER BY display_order ASC')->fetchAll();
        if (count($slices) < 4) {
            ko_error(400, 'Spin wheel is not ready.', 'spin_disabled');
        }
        $totalWeight = array_sum(array_map(static fn($s) => max(1, (int)($s['weight'] ?? 1)), $slices));
        $pick = random_int(1, max(1, $totalWeight));
        $chosen = $slices[0];
        $acc = 0;
        foreach ($slices as $sl) {
            $acc += max(1, (int)($sl['weight'] ?? 1));
            if ($pick <= $acc) {
                $chosen = $sl;
                break;
            }
        }
        $entryId = ko_uuid4();
        ko_db()->prepare(
            'INSERT INTO spin_wheel_entries (id, user_id, slice_id, label, prize_type, coupon_code, created_at)
             VALUES (:id, :uid, :sid, :lbl, :pt, :cc, :now)'
        )->execute([
            ':id' => ko_uuid_db($entryId),
            ':uid' => $cust['uid'],
            ':sid' => $chosen['id'],
            ':lbl' => $chosen['label'],
            ':pt' => $chosen['prize_type'],
            ':cc' => $chosen['coupon_code'] ?? null,
            ':now' => ko_utcnow(),
        ]);
        ko_json([
            'entry_id' => $entryId,
            'slice_id' => ko_uuid_fmt($chosen['id']),
            'label' => $chosen['label'],
            'prize_type' => $chosen['prize_type'],
            'coupon_code' => $chosen['coupon_code'] ?? null,
        ]);
    }

    return false;
}
