"""Database backup history model for scheduled and manual super-admin backups."""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto_types import ProtectedText
from app.core.database import Base, utcnow


class BackupRun(Base):
    """Metadata record for a compressed database backup archive stored outside public media."""

    __tablename__ = "backup_runs"
    __table_args__ = (
        Index("ix_backup_runs_created_at", "created_at"),
        Index("ix_backup_runs_trigger_status", "trigger_type", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trigger_type: Mapped[str] = mapped_column(String(20), nullable=False, default="manual")
    engine: Mapped[str] = mapped_column(String(24), nullable=False, default="sqlite")
    filename: Mapped[str] = mapped_column(String(180), nullable=False, unique=True)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="completed")
    email_sent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    email_recipient: Mapped[Optional[str]] = mapped_column(ProtectedText, nullable=True)
    email_note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
