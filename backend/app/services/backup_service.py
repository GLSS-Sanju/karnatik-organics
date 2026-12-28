"""Compressed database backup service with safe local storage, retention & SMTP delivery."""

from __future__ import annotations

import gzip
import hashlib
import json
import logging
import os
import shutil
import sqlite3
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import urlparse

from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session

from app.core.config import BASE_DIR, get_settings
from app.core.database import utcnow
from app.core.email import send_email_if_configured
from app.models.backup import BackupRun
from app.services.order_service import get_store_settings

logger = logging.getLogger(__name__)

# Stay well below Gmail's 25 MB MIME-encoded attachment limit (~18 MB raw bytes).
MAX_EMAIL_ATTACHMENT_BYTES = 18 * 1024 * 1024


def get_backup_dir() -> Path:
    """Return non-public directory for database backup archives."""
    raw = os.getenv("BACKUP_DIR", "").strip()
    if raw:
        target = Path(raw).resolve()
    else:
        target = (BASE_DIR / "storage" / "backups").resolve()
    target.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(target, 0o700)
    except OSError:
        pass
    return target


def safe_backup_path(filename: str) -> Path:
    """Resolve a backup archive path strictly inside the backup directory."""
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        raise ValueError("Invalid backup filename.")
    if Path(filename).name != filename:
        raise ValueError("Invalid backup filename.")
    base_dir = get_backup_dir().resolve()
    candidate = (base_dir / filename).resolve()
    if candidate.parent != base_dir:
        raise ValueError("Backup path escapes backup directory.")
    return candidate


def _detect_engine_name(database_url: str) -> str:
    lowered = database_url.lower()
    if lowered.startswith("sqlite"):
        return "sqlite"
    if lowered.startswith("mysql") or lowered.startswith("mariadb"):
        return "mysql"
    if lowered.startswith("postgresql") or lowered.startswith("postgres"):
        return "postgresql"
    return "unknown"


def _json_default(value: Any) -> Any:
    if isinstance(value, (datetime,)):
        return value.isoformat()
    if isinstance(value, (uuid.UUID,)):
        return str(value)
    if isinstance(value, bytes):
        return value.hex()
    return str(value)


def _dump_sqlite_to_gz(db: Session, dest_path: Path) -> None:
    """Produce a consistent gzip-compressed SQL dump from the connected SQLite database."""
    raw_conn = db.connection().connection
    dbapi_conn = getattr(raw_conn, "driver_connection", None) or getattr(
        raw_conn, "dbapi_connection", raw_conn
    )
    if isinstance(dbapi_conn, sqlite3.Connection):
        with gzip.open(dest_path, "wt", encoding="utf-8", compresslevel=6) as gz:
            for line in dbapi_conn.iterdump():
                gz.write(f"{line}\n")
        return
    # Fallback via file path when SQLAlchemy wraps a non-direct connection
    parsed = urlparse(get_settings().database_url)
    sqlite_file = parsed.path
    if os.name == "nt" and sqlite_file.startswith("/") and len(sqlite_file) > 2 and sqlite_file[2] == ":":
        sqlite_file = sqlite_file[1:]
    with sqlite3.connect(sqlite_file) as conn:
        with gzip.open(dest_path, "wt", encoding="utf-8", compresslevel=6) as gz:
            for line in conn.iterdump():
                gz.write(f"{line}\n")


def _dump_mysql_to_gz(database_url: str, dest_path: Path) -> bool:
    """Attempt native mysqldump --single-transaction into gzip archive; return False if unavailable."""
    mysqldump_bin = shutil.which("mysqldump")
    if not mysqldump_bin:
        return False
    parsed = urlparse(database_url.replace("mysql+pymysql://", "mysql://", 1))
    db_name = (parsed.path or "").lstrip("/")
    if not db_name:
        return False
    env = os.environ.copy()
    if parsed.password:
        env["MYSQL_PWD"] = parsed.password
    cmd = [
        mysqldump_bin,
        "--single-transaction",
        "--quick",
        "--routines",
        "--triggers",
        "-h",
        parsed.hostname or "127.0.0.1",
        "-P",
        str(parsed.port or 3306),
    ]
    if parsed.username:
        cmd.extend(["-u", parsed.username])
    cmd.append(db_name)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    assert proc.stdout is not None
    with gzip.open(dest_path, "wb", compresslevel=6) as gz:
        shutil.copyfileobj(proc.stdout, gz)
    _, stderr_bytes = proc.communicate(timeout=300)
    if proc.returncode != 0:
        dest_path.unlink(missing_ok=True)
        raise RuntimeError(
            f"mysqldump failed (exit {proc.returncode}): {stderr_bytes.decode('utf-8', 'ignore')[:200]}"
        )
    return True


def _dump_postgres_to_gz(database_url: str, dest_path: Path) -> bool:
    """Attempt native pg_dump into gzip archive; return False if unavailable."""
    pg_dump_bin = shutil.which("pg_dump")
    if not pg_dump_bin:
        return False
    clean_url = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    cmd = [pg_dump_bin, "--no-owner", "--no-privileges", clean_url]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdout is not None
    with gzip.open(dest_path, "wb", compresslevel=6) as gz:
        shutil.copyfileobj(proc.stdout, gz)
    _, stderr_bytes = proc.communicate(timeout=300)
    if proc.returncode != 0:
        dest_path.unlink(missing_ok=True)
        raise RuntimeError(
            f"pg_dump failed (exit {proc.returncode}): {stderr_bytes.decode('utf-8', 'ignore')[:200]}"
        )
    return True


def _dump_sqlalchemy_json_gz(db: Session, dest_path: Path) -> None:
    """Portable fallback snapshot when native mysqldump/pg_dump binaries are absent."""
    bind = db.get_bind()
    inspector = inspect(bind)
    snapshot: Dict[str, Any] = {
        "exported_at": utcnow().isoformat(),
        "engine": bind.dialect.name,
        "tables": {},
    }
    for table_name in sorted(inspector.get_table_names()):
        quoted = bind.dialect.identifier_preparer.quote(table_name)
        rows = db.execute(text(f"SELECT * FROM {quoted}")).mappings().all()
        snapshot["tables"][table_name] = [dict(r) for r in rows]
    with gzip.open(dest_path, "wt", encoding="utf-8", compresslevel=6) as gz:
        json.dump(snapshot, gz, default=_json_default)


def _compute_sha256_and_size(path: Path) -> Tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def prune_old_backups(db: Session, keep_count: int) -> int:
    """Delete oldest backup files and records beyond keep_count."""
    limit = max(1, int(keep_count))
    runs = (
        db.execute(select(BackupRun).order_by(BackupRun.created_at.desc()))
        .scalars()
        .all()
    )
    removed = 0
    for old in runs[limit:]:
        try:
            path = safe_backup_path(old.filename)
            path.unlink(missing_ok=True)
        except Exception:  # noqa: BLE001
            pass
        db.delete(old)
        removed += 1
    if removed:
        db.commit()
    return removed


def create_database_backup(
    db: Session,
    *,
    trigger_type: str = "manual",
    created_by_user_id: Optional[uuid.UUID] = None,
    send_email: bool = True,
    recipient_override: Optional[str] = None,
) -> BackupRun:
    """Create a compressed DB backup archive, store metadata, prune retention & optionally email."""
    settings = get_settings()
    store_cfg = get_store_settings(db)
    engine_name = _detect_engine_name(settings.database_url)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    short_id = uuid.uuid4().hex[:8]
    backup_dir = get_backup_dir()

    filename = f"karnatik_backup_{stamp}_{short_id}.sql.gz"
    dest_path = safe_backup_path(filename)
    tmp_path = backup_dir / f".tmp_{short_id}.gz"

    try:
        if engine_name == "sqlite":
            _dump_sqlite_to_gz(db, tmp_path)
        elif engine_name == "mysql":
            used_native = _dump_mysql_to_gz(settings.database_url, tmp_path)
            if not used_native:
                filename = f"karnatik_backup_{stamp}_{short_id}.json.gz"
                dest_path = safe_backup_path(filename)
                _dump_sqlalchemy_json_gz(db, tmp_path)
        elif engine_name == "postgresql":
            used_native = _dump_postgres_to_gz(settings.database_url, tmp_path)
            if not used_native:
                filename = f"karnatik_backup_{stamp}_{short_id}.json.gz"
                dest_path = safe_backup_path(filename)
                _dump_sqlalchemy_json_gz(db, tmp_path)
        else:
            filename = f"karnatik_backup_{stamp}_{short_id}.json.gz"
            dest_path = safe_backup_path(filename)
            _dump_sqlalchemy_json_gz(db, tmp_path)

        tmp_path.replace(dest_path)
        try:
            os.chmod(dest_path, 0o600)
        except OSError:
            pass
        sha256_hex, size_bytes = _compute_sha256_and_size(dest_path)
        status_str = "completed"
        err_msg: Optional[str] = None
    except Exception as exc:  # noqa: BLE001
        tmp_path.unlink(missing_ok=True)
        dest_path.unlink(missing_ok=True)
        sha256_hex = ""
        size_bytes = 0
        status_str = "failed"
        err_msg = f"{type(exc).__name__}: {str(exc)[:420]}"
        logger.warning("Database backup failed (%s).", type(exc).__name__)

    target_email = (recipient_override or store_cfg.backup_recipient_email or "").strip()
    email_sent = False
    email_note: Optional[str] = None

    if status_str == "completed" and send_email and target_email:
        subject = f"Karnatik Organics — {trigger_type.title()} Database Backup ({stamp})"
        size_mb = size_bytes / (1024 * 1024)
        body_lines = [
            f"Backup trigger: {trigger_type}",
            f"Database engine: {engine_name}",
            f"Archive filename: {filename}",
            f"Size: {size_bytes} bytes ({size_mb:.2f} MB)",
            f"SHA-256 checksum: {sha256_hex}",
            "",
            "Security reminder: Restoring encrypted customer data requires the matching server SECRET_KEY.",
        ]
        attachments = None
        if size_bytes <= MAX_EMAIL_ATTACHMENT_BYTES and dest_path.exists():
            attachments = [(filename, dest_path.read_bytes(), "application/gzip")]
            body_lines.append("The compressed database archive is attached to this email.")
        else:
            body_lines.append(
                "Archive exceeds Gmail attachment limit (18 MB). Download it securely from Admin Console -> Settings -> Database Backups."
            )
        result = send_email_if_configured(
            target_email,
            subject,
            "\n".join(body_lines),
            attachments=attachments,
            timeout_seconds=30,
        )
        email_sent = bool(result.get("delivered"))
        if email_sent:
            email_note = "attached" if attachments else "summary_only_large_file"
        else:
            email_note = str(result.get("reason") or "not_sent")

    run = BackupRun(
        trigger_type="scheduled" if trigger_type == "scheduled" else "manual",
        engine=engine_name,
        filename=filename,
        file_size_bytes=size_bytes,
        sha256_checksum=sha256_hex,
        status=status_str,
        email_sent=email_sent,
        email_recipient=target_email or None,
        email_note=email_note,
        error_message=err_msg,
        created_by_user_id=created_by_user_id,
    )
    db.add(run)
    if status_str == "completed":
        store_cfg.backup_last_run_at = utcnow()
    db.commit()
    db.refresh(run)

    if status_str == "completed":
        prune_old_backups(db, store_cfg.backup_retention_count)

    return run


def run_scheduled_backup_if_due(db: Session, *, now: Optional[datetime] = None) -> Optional[BackupRun]:
    """Run monthly backup if enabled, day >= configured day, and not yet run in current YYYY-MM."""
    cfg = get_store_settings(db)
    if not cfg.backup_enabled:
        return None
    current = now or datetime.now(timezone.utc)
    if current.day < int(cfg.backup_day_of_month or 1):
        return None

    month_start = datetime(current.year, current.month, 1, tzinfo=timezone.utc)
    existing = db.execute(
        select(BackupRun.id)
        .where(
            BackupRun.trigger_type == "scheduled",
            BackupRun.status == "completed",
            BackupRun.created_at >= month_start,
        )
        .limit(1)
    ).scalar_one_or_none()
    if existing is not None:
        return None

    return create_database_backup(
        db,
        trigger_type="scheduled",
        created_by_user_id=None,
        send_email=bool(cfg.backup_recipient_email.strip()),
    )
