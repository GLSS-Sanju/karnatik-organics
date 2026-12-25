# Automated Database Backup & Recovery Guide — Karnatik Organics

Never rely solely on the same disk for backups. Always test restoration periodically on a staging copy.

> **Important `SECRET_KEY` Backup Rule:** Keep an encrypted/offline backup of `backend/.env` (specifically `SECRET_KEY`) alongside your backups. Encrypted user/admin PII columns (`enc:v1:...`), blind-index hashes (`HMAC-SHA512`), `HMAC-SHA512 + Argon2id` password verification, and TOTP secrets depend on `SECRET_KEY`.

---

## 1. Automated Daily Backups (PostgreSQL or MySQL/MariaDB + Local Media)

### Option A: PostgreSQL
1. Make scripts executable:
   ```bash
   chmod +x /opt/karnatik-organics/deploy/scripts/backup_db_and_media.sh
   chmod +x /opt/karnatik-organics/deploy/scripts/restore_db_and_media.sh
   ```
2. Add a PostgreSQL `.pgpass` file for the `karnatik` service user (`chmod 600 ~/.pgpass`):
   ```text
   127.0.0.1:5432:karnatik_organics:karnatik_user:YOUR_DB_PASSWORD
   ```
3. Schedule daily backups at 02:30 AM via `crontab -e`:
   ```cron
   30 2 * * * /opt/karnatik-organics/deploy/scripts/backup_db_and_media.sh >> /var/log/karnatik-backup.log 2>&1
   ```

### Option B: MySQL / MariaDB
1. Make MySQL scripts executable:
   ```bash
   chmod +x /opt/karnatik-organics/deploy/scripts/backup_mysql_and_media.sh
   chmod +x /opt/karnatik-organics/deploy/scripts/restore_mysql_and_media.sh
   ```
2. Configure `~/.my.cnf` (`chmod 600 ~/.my.cnf`) with `[client]` credentials (`host=127.0.0.1`, `user=karnatik_user`, `password=...`) and schedule `backup_mysql_and_media.sh` cleanly via `crontab -e`.

### Off-Disk Protection (Zero Cloud Cost)
Plug a dedicated external USB drive or local shop NAS (mounted at `/mnt/karnatik-backup-usb`) and add a nightly sync job:
```cron
45 2 * * * rsync -a --delete /opt/karnatik-organics/storage/backups/ /mnt/karnatik-backup-usb/karnatik-backups/
```

---

## 2. Database & Media Recovery Procedure

1. Identify the backup timestamp directory (e.g., `/opt/karnatik-organics/storage/backups/20261212_023000`).
2. Run the matching restore script:
   - **PostgreSQL:**
     ```bash
     /opt/karnatik-organics/deploy/scripts/restore_db_and_media.sh /opt/karnatik-organics/storage/backups/20261212_023000
     ```
   - **MySQL / MariaDB:**
     ```bash
     /opt/karnatik-organics/deploy/scripts/restore_mysql_and_media.sh /opt/karnatik-organics/storage/backups/20261212_023000
     ```
3. Ensure `backend/.env` (`SECRET_KEY` and `DATABASE_URL`) is restored if rebuilding the host, verify checksums (`sha256sum -c SHA256SUMS`), confirm `karnatik-api` is active (`systemctl status karnatik-api`), and verify `/api/v1/health` returns `{"status": "ok"}`.
4. Verify recent orders, product images, and inventory counts inside `/admin/dashboard`.
