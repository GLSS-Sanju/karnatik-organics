"""Initialize local PostgreSQL role/database, update backend/.env, migrate, and seed.

Usage (from backend\\):
    .\\.venv\\Scripts\\python.exe scripts\\init_local_postgres.py
"""

from __future__ import annotations

import getpass
import sys

import psycopg
from psycopg import sql

from _db_init_common import (
    APP_DB_NAME,
    APP_DB_USER,
    ENV_FILE,
    generate_url_safe_password,
    parse_port,
    run_migrations_and_seed,
    update_env_database_url,
)


def main() -> int:
    print("=== Karnatik Organics — Local PostgreSQL Setup ===")
    port = parse_port(input("PostgreSQL port [5432]: "), default=5432)
    if port is None:
        print("Invalid port number.", file=sys.stderr)
        return 1

    pg_password = getpass.getpass("Enter existing PostgreSQL 'postgres' superuser password: ")
    if not pg_password:
        print("No password entered; cancelled.", file=sys.stderr)
        return 1

    app_password = generate_url_safe_password(24)

    try:
        with psycopg.connect(
            host="127.0.0.1",
            port=port,
            user="postgres",
            password=pg_password,
            dbname="postgres",
            autocommit=True,
        ) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (APP_DB_USER,))
                if cur.fetchone():
                    cur.execute(
                        sql.SQL("ALTER ROLE {} WITH LOGIN PASSWORD {}").format(
                            sql.Identifier(APP_DB_USER),
                            sql.Literal(app_password),
                        )
                    )
                    print(f"Updated password for PostgreSQL role '{APP_DB_USER}'.")
                else:
                    cur.execute(
                        sql.SQL("CREATE ROLE {} WITH LOGIN PASSWORD {}").format(
                            sql.Identifier(APP_DB_USER),
                            sql.Literal(app_password),
                        )
                    )
                    print(f"Created PostgreSQL role '{APP_DB_USER}'.")

                cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (APP_DB_NAME,))
                if cur.fetchone():
                    cur.execute(
                        sql.SQL("ALTER DATABASE {} OWNER TO {}").format(
                            sql.Identifier(APP_DB_NAME),
                            sql.Identifier(APP_DB_USER),
                        )
                    )
                    print(f"Database '{APP_DB_NAME}' already exists; ensured owner '{APP_DB_USER}'.")
                else:
                    cur.execute(
                        sql.SQL("CREATE DATABASE {} OWNER {}").format(
                            sql.Identifier(APP_DB_NAME),
                            sql.Identifier(APP_DB_USER),
                        )
                    )
                    print(f"Created database '{APP_DB_NAME}'.")

        # PostgreSQL 15+ revokes CREATE on schema public from non-owners by default;
        # ensure karnatik_user owns schema public inside karnatik_organics for Alembic.
        with psycopg.connect(
            host="127.0.0.1",
            port=port,
            user="postgres",
            password=pg_password,
            dbname=APP_DB_NAME,
            autocommit=True,
        ) as db_conn:
            with db_conn.cursor() as cur:
                cur.execute(
                    sql.SQL("ALTER SCHEMA public OWNER TO {}").format(
                        sql.Identifier(APP_DB_USER)
                    )
                )

        # Verify application login succeeds directly before updating .env
        with psycopg.connect(
            host="127.0.0.1",
            port=port,
            user=APP_DB_USER,
            password=app_password,
            dbname=APP_DB_NAME,
        ) as verify_conn:
            with verify_conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
    except psycopg.OperationalError as exc:
        print(f"PostgreSQL connection failed: {str(exc).splitlines()[0]}", file=sys.stderr)
        return 1

    db_url = f"postgresql+psycopg://{APP_DB_USER}:{app_password}@127.0.0.1:{port}/{APP_DB_NAME}"
    update_env_database_url(ENV_FILE, db_url)
    print(f"Updated DATABASE_URL in {ENV_FILE}.")

    rc = run_migrations_and_seed()
    if rc != 0:
        return rc

    print("\nSetup complete!")
    print("Restart uvicorn if it is already running:")
    print("  .\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --reload --port 8000")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
