# Physical Server Installation & Hosting Guide — Karnatik Organics

This guide explains in beginner-friendly steps how to run Karnatik Organics on a **business-owned physical computer or physical server** with **zero paid cloud hosting, cloud databases, or cloud storage**.

Recommended OS: **Ubuntu Server 24.04 LTS** (free, open-source, stable for PostgreSQL/MariaDB + Nginx + Certbot). For MariaDB/MySQL deployments, update `backend/.env` `DATABASE_URL` and use `deploy/scripts/backup_mysql_and_media.sh` + `restore_mysql_and_media.sh`.

---

## 1. Install Base Software on the Physical Server

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3 python3-venv python3-pip nodejs npm postgresql postgresql-contrib nginx git ufw fail2ban ffmpeg
```

Verify versions:
```bash
python3 --version
psql --version
nginx -v
node -v
ffmpeg -version
ffprobe -version
```

> **Optional HEIC/HEIF Banner Support:** To convert Apple `.heic`/`.heif` banner or poster uploads automatically to WebP, install `pillow-heif` inside `backend/.venv`:
> ```bash
> pip install pillow-heif
> ```
> **Windows Local Development (FFmpeg):**
> ```powershell
> winget install Gyan.FFmpeg
> # Restart terminal and confirm:
> ffmpeg -version
> ffprobe -version
> ```
> Or set explicit executable paths via `FFMPEG_PATH` and `FFPROBE_PATH` in `backend/.env`.

---

## 2. Create Local PostgreSQL Database (Never Exposed Publicly)

1. Verify PostgreSQL listens **only on localhost (`127.0.0.1`)**:
   - Check `/etc/postgresql/16/main/postgresql.conf` has `listen_addresses = 'localhost'`.
   - Never set `listen_addresses = '*'` on a public server.
2. Create the dedicated database user and database:
   ```bash
   sudo -u postgres psql
   ```
   Inside `psql`:
   ```sql
   CREATE USER karnatik_user WITH PASSWORD 'USE_A_STRONG_UNIQUE_PASSWORD_HERE';
   CREATE DATABASE karnatik_organics OWNER karnatik_user;
   REVOKE ALL ON SCHEMA public FROM PUBLIC;
   GRANT ALL ON SCHEMA public TO karnatik_user;
   \q
   ```

---

## 3. Install Application Code & Run Migrations

1. Create dedicated service user & directory:
   ```bash
   sudo useradd --system --create-home --shell /bin/bash karnatik
   sudo mkdir -p /opt/karnatik-organics
   sudo chown -R karnatik:karnatik /opt/karnatik-organics
   ```
2. Copy or `git clone` the project into `/opt/karnatik-organics` as user `karnatik`.
3. Create and secure `backend/.env`:
   ```bash
   cp /opt/karnatik-organics/.env.example /opt/karnatik-organics/backend/.env
   chmod 600 /opt/karnatik-organics/backend/.env
   ```
   Edit `/opt/karnatik-organics/backend/.env`:
   - Set `APP_ENV=production`
   - Set `DATABASE_URL=mysql+pymysql://karnatik_user:YOUR_DB_PASSWORD@127.0.0.1:3306/karnatik_organics?charset=utf8mb4` (or `postgresql+psycopg://...` / `sqlite:///.../karnatik_organics.db`; phpMyAdmin DDL also exported at `deploy/sql/karnatik_organics_mysql.sql`)
   - Generate a unique `SECRET_KEY`: `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`
   - Set strong `BOOTSTRAP_ADMIN_EMAIL` and `BOOTSTRAP_ADMIN_PASSWORD`
   - Set `CORS_ALLOWED_ORIGINS` and `PUBLIC_BASE_URL` to your LAN URL or HTTPS domain.
   - Set `COOKIE_SECURE=true` once HTTPS is active (`false` only when testing over plain HTTP on LAN).
4. Set up Python environment, run Alembic migrations, and seed initial data:
   ```bash
   cd /opt/karnatik-organics/backend
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   alembic upgrade head
   python -m app.seed
   ```
5. Build the React frontend for production:
   ```bash
   cd /opt/karnatik-organics/frontend
   npm ci
   npm run build
   ```

---

## 4. Configure Systemd Services & Nginx

```bash
sudo cp /opt/karnatik-organics/deploy/systemd/karnatik-api.service /etc/systemd/system/
sudo cp /opt/karnatik-organics/deploy/systemd/karnatik-media-worker.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now karnatik-api karnatik-media-worker

# Prepare Nginx anonymous public micro-cache directory
sudo mkdir -p /var/cache/nginx/karnatik_public
sudo chown -R www-data:www-data /var/cache/nginx/karnatik_public

sudo cp /opt/karnatik-organics/deploy/nginx/karnatik-organics.conf /etc/nginx/sites-available/karnatik-organics
sudo ln -sf /etc/nginx/sites-available/karnatik-organics /etc/nginx/sites-enabled/karnatik-organics
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl reload nginx
```

### Recommended Production `.env` Flags
- `EXTERNAL_MEDIA_WORKER=true` — isolates FFmpeg video conversion inside `karnatik-media-worker.service` (`Nice=10`, `CPUQuota=100%`, `MemoryMax=1G`).
- `REQUIRE_ADMIN_2FA=true` — forces TOTP 2FA enrollment on every admin account (defaults to `true` when `APP_ENV=production`).
- `REDIS_URL=redis://127.0.0.1:6379/0` — enables shared cross-worker rate limits & public response caching (install with `sudo apt install -y redis-server` bound to `127.0.0.1` + `pip install redis`).
- `MIN_FREE_DISK_MB=512` — monitored by `GET /api/v1/health/ready`.

### Recommended Daily Maintenance Cron Jobs (`crontab -e`)
```cron
# Prune expired/revoked sessions & reset tokens daily at 03:15
15 3 * * * /opt/karnatik-organics/backend/.venv/bin/python /opt/karnatik-organics/backend/scripts/cleanup_expired_sessions.py >> /var/log/karnatik-cleanup.log 2>&1

# Check disk space every hour (warns at 80%, critical at 90%)
0 * * * * /opt/karnatik-organics/deploy/scripts/check_disk_space.sh /opt/karnatik-organics/storage >> /var/log/karnatik-disk.log 2>&1

# Daily DB + media backup (includes both storage/products and storage/home)
30 2 * * * /opt/karnatik-organics/deploy/scripts/backup_db_and_media.sh >> /var/log/karnatik-backup.log 2>&1
```
*(For MySQL/MariaDB deployments, use `backup_mysql_and_media.sh` instead.)*

---

## 5. Firewall & SSH Hardening

1. Configure UFW firewall (allow **only** SSH, HTTP, and HTTPS — **never 5432 or 8000**):
   ```bash
   sudo ufw default deny incoming
   sudo ufw default allow outgoing
   sudo ufw allow 22/tcp
   sudo ufw allow 80/tcp
   sudo ufw allow 443/tcp
   sudo ufw enable
   ```
2. Harden SSH (`/etc/ssh/sshd_config`):
   - Set `PermitRootLogin no`
   - Set `PasswordAuthentication no` (after adding your Ed25519 SSH public key to `~/.ssh/authorized_keys`)
   - Restart SSH: `sudo systemctl restart ssh`
3. Enable `fail2ban`:
   ```bash
   sudo systemctl enable --now fail2ban
   ```

---

## 6. Local LAN Mode vs. Public Internet Access (Important!)

Hosting on a physical computer at your shop/home does **not** automatically make it reachable from the public internet.

### Option A: Local Business Network (LAN-Only Mode)
- Works immediately with zero domain or router configuration.
- Find the server's LAN IP (`hostname -I`, e.g., `192.168.1.50`).
- Open `http://192.168.1.50` from any phone/laptop on the same Wi-Fi/LAN.
- Keep `COOKIE_SECURE=false` in `backend/.env` when using plain HTTP inside a private LAN.

### Option B: Public Internet Access (`https://yourdomain.in`)
Verify these 5 prerequisites before exposing the site publicly:

1. **Check for ISP CGNAT (Carrier-Grade NAT):**
   - Many Indian broadband ISPs (JioFiber, Airtel, ACT residential plans) put customers behind CGNAT.
   - Check your router's WAN IP address and compare it with `curl -s https://ifconfig.me`.
   - If the router WAN IP is `100.64.x.x` or differs from `ifconfig.me`, **you are behind CGNAT** and standard IPv4 router port forwarding will fail. Request a **Public Static IPv4** from your ISP (or use native IPv6 if supported end-to-end).
2. **Router Static DHCP & Port Forwarding:**
   - Reserve a fixed LAN IP (e.g., `192.168.1.50`) for your server in your router's DHCP settings.
   - Forward **ONLY TCP Port 80 and TCP Port 443** to `192.168.1.50`.
   - **NEVER** forward PostgreSQL (`5432`) or FastAPI (`8000`).
3. **Domain & DNS / DDNS:**
   - Point your domain's `A` record (and `AAAA` if using IPv6) at your registrar to your public IP.
   - If your ISP gives a non-CGNAT *dynamic* public IP, install `ddclient` on the server or enable DDNS in your router so DNS stays updated when the IP changes.
4. **Free HTTPS with Let's Encrypt Certbot:**
   ```bash
   sudo apt install -y certbot python3-certbot-nginx
   sudo certbot --nginx -d yourdomain.in -d www.yourdomain.in
   ```
   Verify `deploy/nginx/karnatik-organics.conf` enforces HTTPS redirect (`308`/`301`), upstream load balancing (`karnatik_api_pool`), and `Permissions-Policy: geolocation=(self)` for checkout GPS verification. Update `backend/.env` (`COOKIE_SECURE=true`, `CORS_ALLOWED_ORIGINS=https://yourdomain.in,https://www.yourdomain.in`, `PUBLIC_BASE_URL=https://yourdomain.in`) and restart `karnatik-api`.
5. **Secure Remote Access:**
   - Keep SSH restricted to LAN or a local WireGuard VPN running on your router/server rather than leaving port `22` open to the entire internet.
