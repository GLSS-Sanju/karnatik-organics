#!/usr/bin/env bash
# Verified restoration script for MySQL/MariaDB database + product media
set -euo pipefail

if [ "$#" -ne 1 ]; then
  echo "Usage: $0 /path/to/backup/YYYYMMDD_HHMMSS"
  exit 1
fi

BACKUP_DIR="$1"
APP_ROOT="${APP_ROOT:-/opt/karnatik-organics}"
DB_NAME="${DB_NAME:-karnatik_organics}"
DB_USER="${DB_USER:-karnatik_user}"
DB_PORT="${DB_PORT:-3306}"

echo "[1/4] Verifying SHA-256 checksums in ${BACKUP_DIR}..."
(cd "${BACKUP_DIR}" && sha256sum -c SHA256SUMS)

echo "[2/4] Stopping application service before restore (if systemd active)..."
if command -v systemctl >/dev/null 2>&1; then
  sudo systemctl stop karnatik-api || true
fi

echo "[3/4] Restoring MySQL/MariaDB database ${DB_NAME}..."
MYSQL_PWD="${MYSQL_PWD:-}" mysql \
  -h 127.0.0.1 \
  -P "${DB_PORT}" \
  -u "${DB_USER}" \
  "${DB_NAME}" < "${BACKUP_DIR}/db_${DB_NAME}.sql"

echo "[4/4] Restoring product image storage..."
tar -xzf "${BACKUP_DIR}/media_products.tar.gz" -C "${APP_ROOT}/storage"

if command -v systemctl >/dev/null 2>&1; then
  sudo systemctl start karnatik-api
fi

echo "MySQL database and media restoration completed cleanly."
