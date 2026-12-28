<?php
declare(strict_types=1);

/**
 * Shared serializers, GST calculator, and safe upload helpers for Karnatik Organics PHP API.
 */

function ko_serialize_store_info(array $s): array
{
    $nowTs = time();
    $promoEnabled = (int)($s['promo_banner_enabled'] ?? 0) === 1;
    $startsOk = empty($s['promo_starts_at']) || strtotime((string)$s['promo_starts_at'] . ' UTC') <= $nowTs;
    $endsOk = empty($s['promo_ends_at']) || strtotime((string)$s['promo_ends_at'] . ' UTC') >= $nowTs;

    return [
        'business_name' => $s['business_name'] ?? 'Karnatik Organics',
        'tagline' => $s['tagline'] ?? 'Feel the real. Be the real.',
        'logo_url' => $s['logo_url'] ?? null,
        'previous_logo_url' => $s['previous_logo_url'] ?? null,
        'favicon_url' => $s['favicon_url'] ?? null,
        'og_image_url' => $s['og_image_url'] ?? null,
        'brand_primary_hex' => $s['brand_primary_hex'] ?? '#9C2220',
        'brand_hover_hex' => $s['brand_hover_hex'] ?? '#7E1B19',
        'branding_version' => (int)($s['branding_version'] ?? 1),
        'gst_enabled' => (int)($s['gst_enabled'] ?? 0) === 1,
        'gstin' => (string)($s['gstin'] ?? ''),
        'business_state' => (string)($s['business_state'] ?? 'Karnataka'),
        'default_gst_percent' => (float)($s['default_gst_percent'] ?? 18.0),
        'gst_price_mode' => (string)($s['gst_price_mode'] ?? 'inclusive'),
        'invoice_prefix' => (string)($s['invoice_prefix'] ?? 'KO-INV'),
        'our_story_heading' => $s['our_story_heading'] ?: 'Made slowly. Chosen thoughtfully.',
        'our_story_body' => $s['our_story_body'] ?: '',
        'our_story_mission' => $s['our_story_mission'] ?: '',
        'our_story_vision' => $s['our_story_vision'] ?: '',
        'business_email' => (string)($s['business_email'] ?? ''),
        'business_phone' => (string)($s['business_phone'] ?? ''),
        'whatsapp_number' => (string)($s['whatsapp_number'] ?? ''),
        'business_address' => (string)($s['business_address'] ?? ''),
        'shipping_fee_inr' => (float)($s['shipping_fee_inr'] ?? 60.0),
        'free_shipping_threshold_inr' => (float)($s['free_shipping_threshold_inr'] ?? 799.0),
        'cod_enabled' => (int)($s['cod_enabled'] ?? 1) === 1,
        'upi_manual_enabled' => (int)($s['upi_manual_enabled'] ?? 0) === 1,
        'upi_vpa' => (string)($s['upi_vpa'] ?? ''),
        'upi_payee_name' => (string)($s['upi_payee_name'] ?? 'Karnatik Organics'),
        'newsletter_enabled' => (int)($s['newsletter_enabled'] ?? 0) === 1,
        'google_maps_embed_url' => (string)($s['google_maps_embed_url'] ?? ''),
        'reservation_hold_minutes' => (int)($s['reservation_hold_minutes'] ?? 15),
        'crm_reminder_min_days' => (int)($s['crm_reminder_min_days'] ?? 10),
        'crm_reminder_max_days' => (int)($s['crm_reminder_max_days'] ?? 25),
        'promo_banner_enabled' => $promoEnabled && $startsOk && $endsOk,
        'promo_banner_text' => (string)($s['promo_banner_text'] ?? ''),
        'promo_offer_percent' => (float)($s['promo_offer_percent'] ?? 0),
        'promo_offer_code' => (string)($s['promo_offer_code'] ?? ''),
        'promo_starts_at' => ko_iso_utc($s['promo_starts_at'] ?? null),
        'promo_ends_at' => ko_iso_utc($s['promo_ends_at'] ?? null),
        'support_hours' => (string)($s['support_hours'] ?? 'Mon–Sat, 9:30 AM – 6:30 PM IST'),
        'support_notes' => (string)($s['support_notes'] ?? ''),
        'home_banners_enabled' => (int)($s['home_banners_enabled'] ?? 1) === 1,
        'home_banner_autoplay_seconds' => (int)($s['home_banner_autoplay_seconds'] ?? 5),
        'home_banner_show_arrows' => (int)($s['home_banner_show_arrows'] ?? 1) === 1,
        'home_banner_show_dots' => (int)($s['home_banner_show_dots'] ?? 1) === 1,
        'home_ticker_enabled' => (int)($s['home_ticker_enabled'] ?? 1) === 1,
        'home_ticker_direction' => (string)($s['home_ticker_direction'] ?? 'rtl'),
        'home_ticker_speed_seconds' => (int)($s['home_ticker_speed_seconds'] ?? 28),
        'home_ticker_separator' => (string)($s['home_ticker_separator'] ?? '•'),
        'home_videos_enabled' => (int)($s['home_videos_enabled'] ?? 1) === 1,
        'home_video_visible_count' => (int)($s['home_video_visible_count'] ?? 5),
        'home_video_autoplay_seconds' => (int)($s['home_video_autoplay_seconds'] ?? 6),
    ];
}

function ko_gst_compute_line(float $lineTotalInr, float $gstPct, string $mode, string $sellerState, string $buyerState): array
{
    $rate = max(0.0, min(100.0, $gstPct));
    $intra = strtolower(trim($sellerState)) === strtolower(trim($buyerState)) || trim($buyerState) === '';
    if ($rate <= 0.0 || $lineTotalInr <= 0.0) {
        return ['taxable' => round($lineTotalInr, 2), 'tax' => 0.0, 'cgst' => 0.0, 'sgst' => 0.0, 'igst' => 0.0, 'gross' => round($lineTotalInr, 2)];
    }
    if ($mode === 'exclusive') {
        $taxable = round($lineTotalInr, 2);
        $tax = round($taxable * ($rate / 100.0), 2);
        $gross = round($taxable + $tax, 2);
    } else {
        $gross = round($lineTotalInr, 2);
        $taxable = round($gross / (1.0 + ($rate / 100.0)), 2);
        $tax = round($gross - $taxable, 2);
    }
    if ($intra) {
        $cgst = round($tax / 2.0, 2);
        $sgst = round($tax - $cgst, 2);
        return ['taxable' => $taxable, 'tax' => $tax, 'cgst' => $cgst, 'sgst' => $sgst, 'igst' => 0.0, 'gross' => $gross];
    }
    return ['taxable' => $taxable, 'tax' => $tax, 'cgst' => 0.0, 'sgst' => 0.0, 'igst' => $tax, 'gross' => $gross];
}

function ko_load_product_images_map(array $productIds): array
{
    if (empty($productIds)) {
        return [];
    }
    $placeholders = implode(',', array_fill(0, count($productIds), '?'));
    $stmt = ko_db()->prepare("SELECT * FROM product_images WHERE product_id IN ($placeholders) ORDER BY is_primary DESC, display_order ASC");
    $stmt->execute(array_values($productIds));
    $map = [];
    foreach ($stmt->fetchAll() as $img) {
        $map[$img['product_id']][] = [
            'id' => ko_uuid_fmt($img['id']),
            'file_path' => $img['file_path'],
            'url' => str_starts_with((string)$img['file_path'], '/') || str_starts_with((string)$img['file_path'], 'http')
                ? $img['file_path']
                : '/media/' . ltrim((string)$img['file_path'], '/'),
            'alt_text' => (string)($img['alt_text'] ?? ''),
            'is_primary' => (int)($img['is_primary'] ?? 0) === 1,
            'sort_order' => (int)($img['display_order'] ?? 0),
            'display_order' => (int)($img['display_order'] ?? 0),
        ];
    }
    return $map;
}

function ko_load_product_videos_map(array $productIds): array
{
    if (empty($productIds)) {
        return [];
    }
    $placeholders = implode(',', array_fill(0, count($productIds), '?'));
    $stmt = ko_db()->prepare("SELECT * FROM product_videos WHERE product_id IN ($placeholders) ORDER BY display_order ASC");
    $stmt->execute(array_values($productIds));
    $map = [];
    foreach ($stmt->fetchAll() as $v) {
        $map[$v['product_id']][] = [
            'id' => ko_uuid_fmt($v['id']),
            'title' => (string)($v['title'] ?? ''),
            'mp4_url' => !empty($v['mp4_path']) ? '/media/' . ltrim((string)$v['mp4_path'], '/') : null,
            'webm_url' => !empty($v['webm_path']) ? '/media/' . ltrim((string)$v['webm_path'], '/') : null,
            'poster_url' => !empty($v['poster_path']) ? '/media/' . ltrim((string)$v['poster_path'], '/') : null,
            'status' => (string)($v['status'] ?? 'ready'),
            'display_order' => (int)($v['display_order'] ?? 0),
        ];
    }
    return $map;
}

function ko_serialize_product(array $p, array $images = [], array $videos = [], bool $includeCost = false): array
{
    $price = (float)($p['price_inr'] ?? 0);
    $discountPct = (float)($p['discount_percent'] ?? 0);
    $mrp = ($discountPct > 0 && $discountPct < 100) ? round($price / (1.0 - ($discountPct / 100.0)), 2) : $price;
    $out = [
        'id' => ko_uuid_fmt($p['id']),
        'category_id' => ko_uuid_fmt($p['category_id']),
        'category_name' => $p['category_name'] ?? '',
        'category_slug' => $p['category_slug'] ?? '',
        'name' => $p['name'],
        'slug' => $p['slug'],
        'sku' => $p['sku'],
        'short_description' => (string)($p['short_description'] ?? ''),
        'description' => (string)($p['description'] ?? ''),
        'ingredients' => (string)($p['ingredients'] ?? ''),
        'benefits' => (string)($p['benefits'] ?? ''),
        'how_to_use' => (string)($p['usage_instructions'] ?? ''),
        'storage_instructions' => (string)($p['storage_instructions'] ?? ''),
        'weight_grams' => (int)($p['weight_grams'] ?? 100),
        'price_inr' => $price,
        'mrp_inr' => $mrp,
        'discount_percent' => $discountPct,
        'gst_percent' => $p['gst_percent'] !== null ? (float)$p['gst_percent'] : null,
        'hsn_code' => (string)($p['hsn_code'] ?? ''),
        'stock_quantity' => (int)($p['available_quantity'] ?? 0),
        'available_quantity' => (int)($p['available_quantity'] ?? 0),
        'low_stock_threshold' => (int)($p['low_stock_threshold'] ?? 5),
        'is_featured' => (int)($p['is_featured'] ?? 0) === 1,
        'is_bestseller' => (int)($p['is_bestseller'] ?? 0) === 1,
        'is_active' => (int)($p['is_active'] ?? 1) === 1,
        'is_placeholder_data' => (int)($p['is_placeholder_data'] ?? 0) === 1,
        'images' => $images,
        'videos' => $videos,
        'primary_image_url' => $images[0]['url'] ?? null,
    ];
    if ($includeCost) {
        $out['cost_price_inr'] = (float)($p['cost_price_inr'] ?? 0);
    }
    return $out;
}

function ko_save_uploaded_image(array $file, string $targetDir, int $maxBytes = 8388608): string
{
    if (($file['error'] ?? UPLOAD_ERR_NO_FILE) !== UPLOAD_ERR_OK) {
        ko_error(400, 'Image upload failed.', 'upload_failed');
    }
    $size = (int)($file['size'] ?? 0);
    if ($size <= 0 || $size > $maxBytes) {
        ko_error(400, 'Image size must be between 1 byte and 8 MB.', 'invalid_file_size');
    }
    $tmp = (string)$file['tmp_name'];
    $finfo = new finfo(FILEINFO_MIME_TYPE);
    $mime = (string)$finfo->file($tmp);
    $allowed = [
        'image/jpeg' => 'jpg',
        'image/png' => 'png',
        'image/webp' => 'webp',
    ];
    if (!isset($allowed[$mime])) {
        ko_error(400, 'Only JPEG, PNG, and WebP images are allowed.', 'invalid_mime');
    }
    if (!is_dir($targetDir)) {
        @mkdir($targetDir, 0750, true);
    }
    $filename = bin2hex(random_bytes(16)) . '.' . $allowed[$mime];
    $dest = rtrim($targetDir, '/\\') . '/' . $filename;
    if (!move_uploaded_file($tmp, $dest)) {
        ko_error(500, 'Unable to save uploaded image.', 'save_failed');
    }
    return $filename;
}

function ko_save_uploaded_video(array $file, string $targetDir, int $maxBytes = 209715200): string
{
    if (($file['error'] ?? UPLOAD_ERR_NO_FILE) !== UPLOAD_ERR_OK) {
        ko_error(400, 'Video upload failed.', 'upload_failed');
    }
    $size = (int)($file['size'] ?? 0);
    if ($size <= 0 || $size > $maxBytes) {
        ko_error(400, 'Video size must not exceed 200 MB.', 'invalid_file_size');
    }
    $tmp = (string)$file['tmp_name'];
    $finfo = new finfo(FILEINFO_MIME_TYPE);
    $mime = (string)$finfo->file($tmp);
    $allowed = ['video/mp4' => 'mp4', 'video/webm' => 'webm', 'video/quicktime' => 'mov'];
    if (!isset($allowed[$mime])) {
        ko_error(400, 'Upload web-ready MP4, WebM, or MOV video files.', 'invalid_mime');
    }
    if (!is_dir($targetDir)) {
        @mkdir($targetDir, 0750, true);
    }
    $filename = bin2hex(random_bytes(16)) . '.' . $allowed[$mime];
    $dest = rtrim($targetDir, '/\\') . '/' . $filename;
    if (!move_uploaded_file($tmp, $dest)) {
        ko_error(500, 'Unable to save uploaded video.', 'save_failed');
    }
    return $filename;
}
