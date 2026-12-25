"""Cryptographic password hashing, token helpers, CSRF validation, and TOTP MFA."""

import base64
import hashlib
import hmac
import re
import secrets
from typing import Optional

import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

CUSTOMER_SESSION_COOKIE = "ko_customer_session"
ADMIN_SESSION_COOKIE = "ko_admin_session"
CSRF_COOKIE = "ko_csrf_token"

_PASSWORD_HASHER = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SIMPLE_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_COMMON_PASSWORDS = {
    "password123",
    "password@123",
    "1234567890",
    "qwerty12345",
    "admin12345",
    "karnatik123",
    "welcome@123",
}


def _pepper_sha512(password: str) -> str:
    """Compute a keyed HMAC-SHA512 pre-hash before Argon2id KDF."""
    settings = get_settings()
    return hmac.new(
        settings.secret_key.encode("utf-8"),
        password.encode("utf-8"),
        hashlib.sha512,
    ).hexdigest()


def hash_password(password: str) -> str:
    """Hash a password with HMAC-SHA512 + Argon2id."""
    return _PASSWORD_HASHER.hash(_pepper_sha512(password))


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against HMAC-SHA512+Argon2id (with legacy Argon2id fallback)."""
    if not password or not password_hash:
        return False
    try:
        return _PASSWORD_HASHER.verify(password_hash, _pepper_sha512(password))
    except VerifyMismatchError:
        try:
            return _PASSWORD_HASHER.verify(password_hash, password)
        except (VerifyMismatchError, InvalidHashError):
            return False
    except InvalidHashError:
        return False


def validate_password_strength(password: str, email: Optional[str] = None) -> Optional[str]:
    """Enforce strong password complexity; return error string or None if valid."""
    if len(password) < 10:
        return "Password must be at least 10 characters long."
    if len(password) > 128:
        return "Password must not exceed 128 characters."
    if not re.search(r"[A-Z]", password):
        return "Password must include at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return "Password must include at least one lowercase letter."
    if not re.search(r"\d", password):
        return "Password must include at least one digit."
    if not re.search(r"[^A-Za-z0-9]", password):
        return "Password must include at least one special character."
    lowered = password.lower()
    if lowered in _COMMON_PASSWORDS:
        return "Choose a less predictable password."
    if email and "@" in email:
        local_part = email.split("@", 1)[0].strip().lower()
        if len(local_part) >= 3 and local_part in lowered:
            return "Password must not contain your email username."
    return None


def generate_opaque_token(nbytes: int = 32) -> str:
    """Generate a URL-safe cryptographically random token."""
    return secrets.token_urlsafe(nbytes)


def hash_token(token: str) -> str:
    """Return lowercase SHA-512 hex digest (128 chars) for DB token storage."""
    return hashlib.sha512(token.encode("utf-8")).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    """Compare two strings without timing leaks."""
    if not a or not b:
        return False
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def verify_webhook_signature(payload: bytes, signature: Optional[str], secret: str) -> bool:
    """Verify HMAC-SHA512 or HMAC-SHA256 webhook signature in constant time."""
    if not payload or not signature or not secret:
        return False
    cleaned = signature.strip()
    algo = hashlib.sha512
    if cleaned.lower().startswith("sha256="):
        algo = hashlib.sha256
        cleaned = cleaned[7:]
    elif cleaned.lower().startswith("sha512="):
        algo = hashlib.sha512
        cleaned = cleaned[7:]
    expected = hmac.new(secret.encode("utf-8"), payload, algo).hexdigest()
    return hmac.compare_digest(expected.lower(), cleaned.lower())


def _get_fernet() -> Fernet:
    settings = get_settings()
    digest = hashlib.sha256(settings.secret_key.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


_PII_PREFIX = "enc:v1:"


def hash_lookup_key(value: str, *, purpose: str = "lookup") -> str:
    """Compute a 128-char keyed HMAC-SHA512 blind-index hash for database lookups."""
    settings = get_settings()
    normalized = f"{purpose}:{value.strip().lower()}".encode("utf-8")
    return hmac.new(settings.secret_key.encode("utf-8"), normalized, hashlib.sha512).hexdigest()


def hash_lookup_key_legacy_sha256(value: str, *, purpose: str = "lookup") -> str:
    """Legacy 64-char HMAC-SHA256 digest used solely during schema/migration transitions."""
    settings = get_settings()
    normalized = f"{purpose}:{value.strip().lower()}".encode("utf-8")
    return hmac.new(settings.secret_key.encode("utf-8"), normalized, hashlib.sha256).hexdigest()


def encrypt_pii(plaintext: Optional[str]) -> Optional[str]:
    """Encrypt user PII with Fernet (AES-128-CBC + HMAC-SHA256) prefixed by enc:v1:."""
    if plaintext is None or plaintext == "":
        return plaintext
    if plaintext.startswith(_PII_PREFIX):
        return plaintext
    token = _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")
    return f"{_PII_PREFIX}{token}"


def decrypt_pii(value: Optional[str]) -> Optional[str]:
    """Decrypt enc:v1: ciphertext back to plaintext, preserving unprefixed legacy text safely."""
    if value is None or value == "":
        return value
    if not value.startswith(_PII_PREFIX):
        return value
    token = value[len(_PII_PREFIX) :]
    try:
        return _get_fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt protected database value; verify SECRET_KEY.") from exc


def encrypt_secret(plaintext: str) -> str:
    """Encrypt server-side MFA secret for DB persistence."""
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str) -> Optional[str]:
    """Decrypt server-side MFA secret safely."""
    try:
        return _get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return None


def generate_totp_secret() -> str:
    """Create a new Base32 TOTP secret."""
    return pyotp.random_base32()


def build_totp_uri(secret: str, email: str, issuer: str = "Karnatik Organics Admin") -> str:
    """Build otpauth URI for authenticator apps."""
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=issuer)


def verify_totp_code(encrypted_secret: Optional[str], code: Optional[str]) -> bool:
    """Verify a 6-digit TOTP code against encrypted DB secret."""
    if not encrypted_secret or not code:
        return False
    secret = decrypt_secret(encrypted_secret)
    if not secret:
        return False
    cleaned = re.sub(r"\s+", "", code)
    if not cleaned.isdigit() or len(cleaned) != 6:
        return False
    return pyotp.TOTP(secret).verify(cleaned, valid_window=1)


def sanitize_text(value: str) -> str:
    """Strip HTML tags and dangerous control characters from user text."""
    stripped = _HTML_TAG_RE.sub("", value)
    stripped = _CONTROL_CHAR_RE.sub("", stripped)
    return stripped.strip()


def sanitize_csv_cell(value: object) -> str:
    """Neutralize spreadsheet formula injection in CSV/Excel string cells."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def normalize_email_address(value: str, *, allow_local: bool = False) -> str:
    """Validate and lowercase an email address, optionally permitting .local LAN domains."""
    from email_validator import EmailNotValidError, validate_email

    cleaned = value.strip().lower()
    if len(cleaned) > 254:
        raise ValueError("Email address is too long.")
    if allow_local and cleaned.endswith(".local"):
        if not _SIMPLE_EMAIL_RE.match(cleaned):
            raise ValueError("Enter a valid email address.")
        return cleaned
    try:
        info = validate_email(cleaned, test_environment=True, check_deliverability=False)
        return info.normalized.lower()
    except EmailNotValidError as exc:
        raise ValueError(str(exc)) from exc
