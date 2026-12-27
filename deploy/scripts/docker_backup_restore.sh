#!/usr/bin/env bash
# Backup or restore MySQL + media volume from Docker Compose.
# Usage:
#   ./deploy/scripts/docker_backup_restore.sh backup
#   ./deploy/scripts/docker_backup_restore.sh restore ./backups/karnatik_20261227_120000.sql.gz

set -euo pipefail

ACTION="${1:-}"
BACKUP_DIR="${BACKUP_DIR:-./storage/backups}"
DB_NAME="${MYSQL_DATABASE:-karnatik_organics}"
DB_USER="${MYSQL_USER:-karnatik_user}"
DB_PASS="${MYSQL_PASSWORD:-}"

if [ -z "$DB_PASS" ]; then
  echo "ERROR: Export MYSQL_PASSWORD before running this script."
  exit 1
fi

mkdir -p "$BACKUP_DIR"

case "$ACTION" in
  backup)
    TS="$(date +%Y%m%d_%H%M%S)"
    SQL_OUT="$BACKUP_DIR/karnatik_${TS}.sql.gz"
    echo "[backup] Dumping MySQL database $DB_NAME -> $SQL_OUT"
    docker compose exec -T mysql mysqldump -u"$DB_USER" -p"$DB_PASS" --single-transaction --routines --triggers "$DB_NAME" | gzip > "$SQL_OUT"
    echo "[backup] Done: $SQL_OUT"
    ;;
  restore)
    FILE="${2:-}"
    if [ -z "$FILE" ] || [ ! -f "$FILE" ]; then
      echo "ERROR: Provide path to a valid .sql.gz backup file."
      exit 1
    fi
    echo "[restore] Restoring $FILE into $DB_NAME..."
    gunzip -c "$FILE" | docker compose exec -T mysql mysql -u"$DB_USER" -p"$DB_PASS" "$DB_NAME"
    echo "[restore] Done."
    ;;
  *)
    echo "Usage: $0 {backup|restore <file.sql.gz>}"
    exit 1
    ;;
esac
