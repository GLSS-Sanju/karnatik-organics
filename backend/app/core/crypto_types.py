"""SQLAlchemy TypeDecorators for transparent Fernet authenticated encryption at rest."""

import json
from typing import Any, Optional

from sqlalchemy import JSON, Text
from sqlalchemy.types import TypeDecorator

from app.core.security import decrypt_pii, encrypt_pii

try:
    from sqlalchemy.dialects.postgresql import JSONB

    _JSON_IMPL = JSON().with_variant(JSONB(), "postgresql")
except ImportError:
    _JSON_IMPL = JSON()


class ProtectedText(TypeDecorator):
    """Encrypt text columns transparently on DB write and decrypt on DB read."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Optional[str], dialect: Any) -> Optional[str]:
        if value is None:
            return None
        return encrypt_pii(str(value))

    def process_result_value(self, value: Optional[str], dialect: Any) -> Optional[str]:
        if value is None:
            return None
        return decrypt_pii(value)


class ProtectedJSON(TypeDecorator):
    """Store structured PII snapshots as encrypted payloads inside JSON/JSONB columns."""

    impl = _JSON_IMPL
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, dict) and "_enc" in value:
            return value
        serialized = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        return {"_enc": encrypt_pii(serialized)}

    def process_result_value(self, value: Any, dialect: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, dict) and isinstance(value.get("_enc"), str):
            raw = decrypt_pii(value["_enc"])
            return json.loads(raw) if raw else {}
        return value
