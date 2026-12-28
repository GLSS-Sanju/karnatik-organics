# Hosty Care Deployment Guide (Zero Python / Zero Node.js / Zero Composer)

This deployment edition matches **Hosty Care shared PHP + MySQL/MariaDB hosting** (`LiteSpeed`, `cPanel`, `PHP Worker`, `MySQL MariaDB`, `No Python`, `No Node.js`, `No Terminal`, `No Composer`).

## Folder Structure on Hosty Care (`/home/<cpanel-user>/`)

Upload via **cPanel File Manager** or **FTP** (no SSH/Terminal commands required):

```text
/home/<cpanel-user>/
├── .env                         # Copy from .env.hostycare.example (chmod 600)
├── php_backend/                 # Copy from project root php_backend/ (kept OUTSIDE public_html!)
│   ├── index.php
│   ├── backup_cron.php          # Monthly backup cron runner
│   ├── core/
│   ├── routes/
│   └── storage/                 # Uploads, rate limits & private DB backups (non-public)
└── public_html/                 # Copy from deploy/hostycare/public_html/
    ├── .htaccess
    ├── index.html               # Pre-built React SPA (100% original design & #9C2220 theme)
    ├── assets/                  # Compiled CSS/JS chunks (zero Node.js needed on server!)
    ├── images/
    └── api/
        └── index.php            # Bridge to ../../php_backend/index.php
```

## Step-by-Step Setup (cPanel + phpMyAdmin)

1. **Create MySQL/MariaDB Database:**
   - In **cPanel → MySQL Databases**, create a database and user, and grant **ALL PRIVILEGES**.
2. **Import Schema in phpMyAdmin:**
   - Open **cPanel → phpMyAdmin**, select your new database, click **Import**, and upload [karnatik_organics_mysql.sql](../sql/karnatik_organics_mysql.sql) (matches full `0001`–`0016_db_backups` schema).
3. **Upload Files:**
   - Upload `php_backend/` to `/home/<cpanel-user>/php_backend/`.
   - Upload contents of `deploy/hostycare/public_html/` to `/home/<cpanel-user>/public_html/`.
   - Copy `.env.hostycare.example` to `/home/<cpanel-user>/.env`, fill in `SECRET_KEY` (64 random chars), `PUBLIC_BASE_URL`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, SMTP (Hosty Care Email or Gmail App Password), and Razorpay/Shiprocket keys.
4. **Select PHP 8.1+ in cPanel:**
   - Open **cPanel → Select PHP Version** and pick **PHP 8.2 / 8.3** with extensions `pdo_mysql`, `openssl`, `curl`, `mbstring`, `fileinfo`, and `zlib`.
5. **Enable HTTPS:**
   - Activate **Free SSL (AutoSSL / Let's Encrypt)** in cPanel, then uncomment the 2 HTTPS redirect lines in `public_html/.htaccess`.
6. **Optional Monthly DB Backup Cron Job:**
   - In **cPanel → Cron Jobs**, schedule daily at `02:30`:
     `php /home/<cpanel-user>/php_backend/backup_cron.php`
   - The script automatically enforces **once-per-month** execution on/after the day configured in `/admin/settings` → **Database Backups**, emails the compressed `.sql.gz` archive (up to 18 MB), and enforces retention.
7. **Verify Live:**
   - Open `https://yourdomain.com/api/v1/health` → expect `{"status":"ok","database":"connected"}`.
   - Open `https://yourdomain.com/` → storefront renders with `#9C2220` theme, zero Python/Node.js processes.

## Important Shared-Hosting Notes
- **Same-origin cookies:** Because frontend (`https://yourdomain.com/`) and PHP API (`https://yourdomain.com/api/`) share the same domain, HttpOnly session cookies and CSRF tokens work natively.
- **Videos:** Without server-side FFmpeg/Terminal, upload web-ready **`.mp4`** videos directly (up to 200 MB).
- **Reports:** Without Composer/PhpSpreadsheet, `/api/v1/admin/reports/export` exports formula-safe **CSV** (opens directly in Excel/Google Sheets).
- **Source of truth:** Your original `frontend/src/` and Python `backend/` stay untouched in the repo so all automated Vitest (`35/35`) and pytest (`78`) tests remain intact. After future frontend edits, re-run `npm run build` locally and copy `frontend/dist/` into `deploy/hostycare/public_html/`.
