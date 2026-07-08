"""
Symmetric encryption for sensitive fields stored at rest (GitHub OAuth tokens).
Uses Fernet (AES-128-CBC + HMAC) — free, stdlib-adjacent via `cryptography` package.
Add `cryptography` to requirements.txt if not already pulled in transitively.
"""
from cryptography.fernet import Fernet

from app.core.config import settings


def _get_fernet() -> Fernet:
    # In production, ENCRYPTION_KEY must be a persistent, securely-stored 32-byte
    # urlsafe-base64 key (generate once with Fernet.generate_key(), store as a secret).
    key = getattr(settings, "ENCRYPTION_KEY", None) or Fernet.generate_key()
    return Fernet(key)


def encrypt_token(raw_token: str) -> str:
    return _get_fernet().encrypt(raw_token.encode()).decode()


def decrypt_token(encrypted_token: str) -> str:
    return _get_fernet().decrypt(encrypted_token.encode()).decode()
