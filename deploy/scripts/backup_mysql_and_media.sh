#!/usr/bin/env bash
# Automated local MySQL/MariaDB + product media backup script for Karnatik Organics
set -euo pipefail

APP_ROOT="${APP_ROOT:-/opt/karnatik-organics}"
BACKUP_ROOT="${BACKUP_ROOT:-${APP_ROOT}/storage/backups}"
DB_NAME="${DB_NAME:-karnatik_organics}"
DB_USER="${DB_USER:-karnatik_user}"
DB_PORT="${DB_PORT:-3306}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"

TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
TARGET_DIR="${BACKUP_ROOT}/${TIMESTAMP}"
mkdir -p "${TARGET_DIR}"
chmod 700 "${BACKUP_ROOT}" "${TARGET_DIR}"

echo "[1/3] Dumping MySQL/MariaDB database ${DB_NAME}..."
MYSQL_PWD="${MYSQL_PWD:-}" mysqldump \
  -h 127.0.0.1 \
  -P "${DB_PORT}" \
  -u "${DB_USER}" \
  --single-transaction \
  --routines \
  --triggers \
  "${DB_NAME}" > "${TARGET_DIR}/db_${DB_NAME}.sql"

echo "[2/3] Archiving local product & homepage media storage..."
MEDIA_DIRS=()
[ -d "${APP_ROOT}/storage/products" ] && MEDIA_DIRS+=("products")
[ -d "${APP_ROOT}/storage/home" ] && MEDIA_DIRS+=("home")
tar -czf "${TARGET_DIR}/media_storage.tar.gz" -C "${APP_ROOT}/storage" "${MEDIA_DIRS[@]}"

echo "[3/3] Generating SHA-256 verification checksums..."
(cd "${TARGET_DIR}" && sha256sum "db_${DB_NAME}.sql" "media_storage.tar.gz" > SHA256SUMS)

# Prune backups older than RETENTION_DAYS
find "${BACKUP_ROOT}" -mindepth 1 -maxdepth 1 -type d -mtime +"${RETENTION_DAYS}" -exec rm -rf {} +

echo "MySQL backup completed successfully at ${TARGET_DIR}"
