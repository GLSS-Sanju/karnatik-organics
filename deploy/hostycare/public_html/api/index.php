<?php
declare(strict_types=1);

/**
 * Public web bridge inside public_html/api/index.php.
 * Keeps php_backend/, storage/, and .env safely OUTSIDE public_html/.
 */
require_once dirname(__DIR__, 2) . '/php_backend/index.php';
