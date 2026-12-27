#!/bin/sh
set -e

mkdir -p "${UPLOAD_DIR:-/data/storage/products}" "${HOME_UPLOAD_DIR:-/data/storage/home}"

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  echo "[entrypoint] Running Alembic migrations..."
  alembic upgrade head
fi

if [ "${RUN_SEED:-false}" = "true" ]; then
  echo "[entrypoint] Running idempotent database seed..."
  python -m app.seed
fi

exec "$@"
