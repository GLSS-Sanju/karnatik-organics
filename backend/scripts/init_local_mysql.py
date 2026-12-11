"""Initialize local MySQL/MariaDB (XAMPP) database/user, update backend/.env, migrate, and seed.

Usage (from backend\\):
    .\\.venv\\Scripts\\python.exe scripts\\init_local_mysql.py
"""

from __future__ import annotations

import getpass
import sys

import pymysql

from _db_init_common import (
    APP_DB_NAME,
    APP_DB_USER,
    ENV_FILE,
    ensure_schema_and_seed,
    generate_url_safe_password,
    parse_port,
    update_env_database_url,
)


def main() -> int:
    print("=== Karnatik Organics — Local MySQL / MariaDB (XAMPP) Setup ===")
    port = parse_port(input("MySQL port [3306]: "), default=3306)
    if port is None:
        print("Invalid port number.", file=sys.stderr)
        return 1

    admin_user = input("MySQL admin user [root]: ").strip() or "root"
    admin_password = getpass.getpass(
        f"Enter MySQL '{admin_user}' password (just press Enter if XAMPP root has no password): "
    )

    app_password = generate_url_safe_password(24)

    try:
        conn = pymysql.connect(
            host="127.0.0.1",
            port=port,
            user=admin_user,
            password=admin_password,
            charset="utf8mb4",
            autocommit=True,
        )
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{APP_DB_NAME}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
                print(f"Database '{APP_DB_NAME}' is ready.")

                for host_scope in ("127.0.0.1", "localhost"):
                    cur.execute(
                        "SELECT 1 FROM mysql.user WHERE user = %s AND host = %s",
                        (APP_DB_USER, host_scope),
                    )
                    if cur.fetchone():
                        cur.execute(
                            "ALTER USER %s@%s IDENTIFIED BY %s",
                            (APP_DB_USER, host_scope, app_password),
                        )
                    else:
                        cur.execute(
                            "CREATE USER %s@%s IDENTIFIED BY %s",
                            (APP_DB_USER, host_scope, app_password),
                        )
                    cur.execute(
                        f"GRANT ALL PRIVILEGES ON `{APP_DB_NAME}`.* TO %s@%s",
                        (APP_DB_USER, host_scope),
                    )
                cur.execute("FLUSH PRIVILEGES")
                print(f"Configured MySQL role '{APP_DB_USER}' for '{APP_DB_NAME}'.")
        finally:
            conn.close()

        # Verify application login directly before updating .env
        verify_conn = pymysql.connect(
            host="127.0.0.1",
            port=port,
            user=APP_DB_USER,
            password=app_password,
            database=APP_DB_NAME,
            charset="utf8mb4",
        )
        try:
            with verify_conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
        finally:
            verify_conn.close()
    except pymysql.Error as exc:
        print(f"MySQL connection failed: {exc}", file=sys.stderr)
        print(
            "Make sure MySQL is started in XAMPP Control Panel (port 3306) and retry.",
            file=sys.stderr,
        )
        return 1

    db_url = (
        f"mysql+pymysql://{APP_DB_USER}:{app_password}@127.0.0.1:{port}/{APP_DB_NAME}"
        "?charset=utf8mb4"
    )
    update_env_database_url(ENV_FILE, db_url)
    print(f"Updated DATABASE_URL in {ENV_FILE}.")

    rc = ensure_schema_and_seed(db_url)
    if rc != 0:
        return rc

    print("\nMySQL setup complete!")
    print("Restart uvicorn if it is already running:")
    print("  .\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --reload --port 8000")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
