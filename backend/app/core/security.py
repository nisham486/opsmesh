"""Security utilities: password hashing, JWT tokens, Fernet secret encryption, and HMAC verification."""
import base64
import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import jwt
from cryptography.fernet import Fernet, InvalidToken
from passlib.context import CryptContext

from app.core.config import get_settings

settings = get_settings()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(subject: str, role: str, expires_delta: Optional[timedelta] = None) -> str:
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload = {"sub": subject, "role": role, "exp": expire}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> Dict[str, Any]:
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])


def _get_fernet() -> Fernet:
    if settings.FERNET_KEY:
        key = settings.FERNET_KEY.encode("utf-8")
    else:
        digest = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
        key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_credentials(data: Dict[str, Any]) -> str:
    """Encrypt credential dictionary so secrets are never stored or logged in plaintext."""
    if not data:
        return ""
    raw = json.dumps(data).encode("utf-8")
    return _get_fernet().encrypt(raw).decode("utf-8")


def decrypt_credentials(token: Optional[str]) -> Dict[str, Any]:
    """Decrypt stored credentials safely."""
    if not token:
        return {}
    try:
        raw = _get_fernet().decrypt(token.encode("utf-8"))
        return json.loads(raw.decode("utf-8"))
    except (InvalidToken, json.JSONDecodeError):
        return {}


def mask_credentials(data: Dict[str, Any]) -> Dict[str, str]:
    """Return masked representation of credential keys for safe frontend display."""
    masked: Dict[str, str] = {}
    for k, v in data.items():
        val = str(v)
        if len(val) <= 4:
            masked[k] = "****"
        else:
            masked[k] = f"{'*' * min(8, len(val) - 4)}{val[-4:]}"
    return masked


def verify_hmac_signature(payload: bytes, secret: str, signature_header: Optional[str]) -> bool:
    """Verify HMAC-SHA256 webhook signature (supports 'sha256=<hex>' or raw hex)."""
    if not secret or not signature_header:
        return False
    provided = signature_header.strip()
    if provided.startswith("sha256="):
        provided = provided[7:]
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, provided)
