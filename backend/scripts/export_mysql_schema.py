"""Generate standalone MySQL / MariaDB (phpMyAdmin) and SQLite SQL schema exports.

Reads SQLAlchemy ORM metadata (`backend/app/models`) including Alembic revision
`0004_invest_otp_offer` and writes:
    deploy/sql/karnatik_organics_mysql.sql
    deploy/sql/karnatik_organics_sqlite.sql

Usage (from backend\\):
    .\\.venv\\Scripts\\python.exe scripts\\export_mysql_schema.py
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

from sqlalchemy.dialects import mysql, sqlite
from sqlalchemy.schema import CreateIndex, CreateTable

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
SQL_DIR = ROOT_DIR / "deploy" / "sql"
MYSQL_OUT_PATH = SQL_DIR / "karnatik_organics_mysql.sql"
SQLITE_OUT_PATH = SQL_DIR / "karnatik_organics_sqlite.sql"
HEAD_REVISION = "0007_product_videos"


def generate_mysql_ddl() -> str:
    import app.models  # noqa: F401  Ensure all ORM models register with Base.metadata
    from app.core.database import Base

    dialect = mysql.dialect()
    timestamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    lines: list[str] = [
        "-- =============================================================================",
        "-- Karnatik Organics — Standalone MySQL / MariaDB Schema Export (phpMyAdmin)",
        f"-- Alembic Head Revision: {HEAD_REVISION}",
        f"-- Generated: {timestamp}",
        "-- Compatible with: MySQL 8.0+, MariaDB 10.6+ (XAMPP phpMyAdmin)",
        "-- =============================================================================",
        "",
        "SET NAMES utf8mb4;",
        "SET time_zone = '+00:00';",
        "SET FOREIGN_KEY_CHECKS = 0;",
        "",
        "CREATE DATABASE IF NOT EXISTS `karnatik_organics`",
        "  CHARACTER SET utf8mb4",
        "  COLLATE utf8mb4_unicode_ci;",
        "USE `karnatik_organics`;",
        "",
    ]

    for table in Base.metadata.sorted_tables:
        create_ddl = str(CreateTable(table, if_not_exists=True).compile(dialect=dialect)).strip()
        if "ENGINE=" not in create_ddl:
            create_ddl = f"{create_ddl} ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"
        lines.append(f"-- Table: `{table.name}`")
        lines.append(f"{create_ddl};")
        for index in sorted(table.indexes, key=lambda idx: str(idx.name or "")):
            idx_ddl = str(CreateIndex(index).compile(dialect=dialect)).strip()
            lines.append(f"{idx_ddl};")
        lines.append("")

    lines.extend(
        [
            "-- Alembic schema version tracker",
            "CREATE TABLE IF NOT EXISTS `alembic_version` (",
            "  `version_num` VARCHAR(32) NOT NULL,",
            "  PRIMARY KEY (`version_num`)",
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;",
            "DELETE FROM `alembic_version`;",
            f"INSERT INTO `alembic_version` (`version_num`) VALUES ('{HEAD_REVISION}');",
            "",
            "SET FOREIGN_KEY_CHECKS = 1;",
            "",
            "-- After importing schema via phpMyAdmin, run from backend\\ to seed RBAC, products & super_admin:",
            "--   .\\.venv\\Scripts\\python.exe -m app.seed",
            "",
        ]
    )

    return "\n".join(lines)


def generate_sqlite_ddl() -> str:
    import app.models  # noqa: F401
    from app.core.database import Base

    dialect = sqlite.dialect()
    timestamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    lines: list[str] = [
        "-- =============================================================================",
        "-- Karnatik Organics — Standalone SQLite (LiteSQL) Schema Export",
        f"-- Alembic Head Revision: {HEAD_REVISION}",
        f"-- Generated: {timestamp}",
        "-- Compatible with: SQLite 3.35+ / PHP pdo_sqlite / Python sqlite3",
        "-- =============================================================================",
        "",
        "PRAGMA foreign_keys = ON;",
        "BEGIN TRANSACTION;",
        "",
    ]

    for table in Base.metadata.sorted_tables:
        create_ddl = str(CreateTable(table, if_not_exists=True).compile(dialect=dialect)).strip()
        lines.append(f"-- Table: {table.name}")
        lines.append(f"{create_ddl};")
        for index in sorted(table.indexes, key=lambda idx: str(idx.name or "")):
            idx_ddl = str(CreateIndex(index, if_not_exists=True).compile(dialect=dialect)).strip()
            lines.append(f"{idx_ddl};")
        lines.append("")

    lines.extend(
        [
            "-- Alembic schema version tracker",
            "CREATE TABLE IF NOT EXISTS alembic_version (",
            "  version_num VARCHAR(32) NOT NULL PRIMARY KEY",
            ");",
            "DELETE FROM alembic_version;",
            f"INSERT INTO alembic_version (version_num) VALUES ('{HEAD_REVISION}');",
            "",
            "COMMIT;",
            "",
        ]
    )

    return "\n".join(lines)


def main() -> int:
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    SQL_DIR.mkdir(parents=True, exist_ok=True)

    mysql_ddl = generate_mysql_ddl()
    MYSQL_OUT_PATH.write_text(mysql_ddl, encoding="utf-8", newline="\n")
    print(f"Exported MySQL/phpMyAdmin schema ({len(mysql_ddl)} bytes) -> {MYSQL_OUT_PATH}")

    sqlite_ddl = generate_sqlite_ddl()
    SQLITE_OUT_PATH.write_text(sqlite_ddl, encoding="utf-8", newline="\n")
    print(f"Exported SQLite schema ({len(sqlite_ddl)} bytes) -> {SQLITE_OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
