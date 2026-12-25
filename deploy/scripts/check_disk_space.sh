#!/usr/bin/env bash
# Disk space alert script for Karnatik Organics (cron/systemd timer friendly)
# Exit codes: 0 = OK, 1 = WARNING (>= WARN_PCT), 2 = CRITICAL (>= CRIT_PCT)
set -euo pipefail

TARGET_PATH="${1:-/opt/karnatik-organics/storage}"
WARN_PCT="${WARN_PCT:-80}"
CRIT_PCT="${CRIT_PCT:-90}"

if [ ! -e "${TARGET_PATH}" ]; then
  TARGET_PATH="/"
fi

USED_PCT="$(df -P "${TARGET_PATH}" | awk 'NR==2 {gsub(/%/,"",$5); print $5}')"
FREE_HUMAN="$(df -Ph "${TARGET_PATH}" | awk 'NR==2 {print $4}')"

if [ "${USED_PCT}" -ge "${CRIT_PCT}" ]; then
  echo "CRITICAL: Disk usage on ${TARGET_PATH} is ${USED_PCT}% (free: ${FREE_HUMAN}). Clean old backups/staging files immediately."
  exit 2
elif [ "${USED_PCT}" -ge "${WARN_PCT}" ]; then
  echo "WARNING: Disk usage on ${TARGET_PATH} is ${USED_PCT}% (free: ${FREE_HUMAN})."
  exit 1
fi

echo "OK: Disk usage on ${TARGET_PATH} is ${USED_PCT}% (free: ${FREE_HUMAN})."
exit 0
