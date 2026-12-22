"""Lightweight user auth service for Andaaz Se (single-table DynamoDB + local JSON backup).

Stores user profiles inside the EXISTING `andaaz-se-cookbook` DynamoDB table under:
  - pk = "USER#<email_lower>"
  - sk = "PROFILE"
with atomic local JSON backup (`data/users.json`) so login/signup remain reliable
even when temporary `aws login` credentials need refreshing.

Passwords are salted and hashed with stdlib `hashlib.scrypt` (never plaintext).
Sessions use HMAC-SHA256 signed tokens verified with constant-time compare.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional

from pydantic import BaseModel

from config.settings import get_settings
from services.dynamodb_service import DynamoDBService
from utils.logging_utils import get_logger

logger = get_logger(__name__)

_TOKEN_TTL_SECONDS = 60 * 60 * 24 * 14  # 14 days


class AuthError(RuntimeError):
    """Raised for invalid credentials, duplicate signup, or invalid tokens."""


class UserPublic(BaseModel):
    user_id: str
    email: str
    name: str
    created_at: str


class AuthResponse(BaseModel):
    token: str
    user: UserPublic
    storage_backend: str = "hybrid_cloud"


def _hash_password(password: str, salt_hex: Optional[str] = None) -> str:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return f"scrypt${salt.hex()}${derived.hex()}"


def _verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, salt_hex, expected_hex = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        candidate = _hash_password(password, salt_hex=salt_hex)
        return hmac.compare_digest(candidate, stored_hash)
    except Exception:
        return False


def _load_or_create_secret(data_dir: Path) -> bytes:
    env_secret = os.getenv("AUTH_SECRET", "").strip()
    if env_secret:
        return env_secret.encode("utf-8")
    secret_file = data_dir / ".auth_secret"
    if secret_file.exists():
        raw = secret_file.read_text(encoding="utf-8").strip()
        if len(raw) >= 32:
            return raw.encode("utf-8")
    data_dir.mkdir(parents=True, exist_ok=True)
    generated = secrets.token_hex(32)
    secret_file.write_text(generated, encoding="utf-8")
    return generated.encode("utf-8")


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


class AuthService:
    """Hybrid DynamoDB + local JSON authentication service."""

    def __init__(
        self,
        users_file: Optional[Path] = None,
        dynamo_service: Optional[DynamoDBService] = None,
    ) -> None:
        settings = get_settings()
        settings.ensure_local_dirs()
        self.users_file = users_file or (settings.local_data_dir / "users.json")
        self.secret = _load_or_create_secret(settings.local_data_dir)
        self.dynamo = dynamo_service or DynamoDBService()
        self.last_cloud_error: Optional[str] = None

    def _read_local(self) -> Dict[str, dict]:
        if not self.users_file.exists():
            return {}
        try:
            data = json.loads(self.users_file.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _write_local(self, users: Dict[str, dict]) -> None:
        self.users_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.users_file.with_suffix(".tmp")
        payload = json.dumps(users, ensure_ascii=False, indent=2)
        tmp.write_text(payload, encoding="utf-8")
        try:
            os.replace(tmp, self.users_file)
        except PermissionError:
            self.users_file.write_text(payload, encoding="utf-8")
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass

    def _get_user_record(self, email: str) -> Optional[dict]:
        cleaned = email.strip().lower()
        local = self._read_local().get(cleaned)
        if local:
            return local
        if self.dynamo.is_configured:
            try:
                cloud = self.dynamo.get_user(cleaned)
                self.last_cloud_error = None
                if cloud:
                    # Cache locally for snappy logins
                    users = self._read_local()
                    users[cleaned] = {
                        "user_id": cloud["user_id"],
                        "email": cloud["email"],
                        "name": cloud["name"],
                        "password_hash": cloud["password_hash"],
                        "created_at": cloud.get("created_at", ""),
                    }
                    self._write_local(users)
                    return users[cleaned]
            except Exception as exc:
                self.last_cloud_error = str(exc)
                logger.warning("DynamoDB get_user failed; using local backup: %s", exc)
        return None

    def issue_token(self, user: UserPublic) -> str:
        payload = {
            "sub": user.email,
            "name": user.name,
            "uid": user.user_id,
            "exp": int(time.time()) + _TOKEN_TTL_SECONDS,
        }
        body = _b64url(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
        sig = _b64url(hmac.new(self.secret, body.encode("ascii"), hashlib.sha256).digest())
        return f"{body}.{sig}"

    def verify_token(self, token: str) -> Optional[UserPublic]:
        try:
            body, sig = token.split(".", 1)
            expected_sig = _b64url(hmac.new(self.secret, body.encode("ascii"), hashlib.sha256).digest())
            if not hmac.compare_digest(sig, expected_sig):
                return None
            payload = json.loads(_b64url_decode(body).decode("utf-8"))
            if int(payload.get("exp", 0)) < int(time.time()):
                return None
            email = str(payload.get("sub") or "").strip().lower()
            if not email:
                return None
            record = self._get_user_record(email)
            if record:
                return UserPublic(
                    user_id=record["user_id"],
                    email=record["email"],
                    name=record["name"],
                    created_at=record.get("created_at", ""),
                )
            return UserPublic(
                user_id=str(payload.get("uid") or email),
                email=email,
                name=str(payload.get("name") or email.split("@")[0]),
                created_at="",
            )
        except Exception:
            return None

    def signup(self, name: str, email: str, password: str) -> AuthResponse:
        clean_name = (name or "").strip()
        clean_email = (email or "").strip().lower()
        if len(clean_name) < 2:
            raise AuthError("Please enter your name (at least 2 characters).")
        if "@" not in clean_email or "." not in clean_email.split("@")[-1]:
            raise AuthError("Please enter a valid email address.")
        if len(password or "") < 6:
            raise AuthError("Password must be at least 6 characters long.")

        if self._get_user_record(clean_email) is not None:
            raise AuthError("An account with this email already exists. Please log in instead.")

        record = {
            "user_id": f"usr_{hashlib.sha256(clean_email.encode('utf-8')).hexdigest()[:12]}",
            "email": clean_email,
            "name": clean_name,
            "password_hash": _hash_password(password),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        users = self._read_local()
        users[clean_email] = record
        self._write_local(users)

        backend = "local_json"
        if self.dynamo.is_configured:
            try:
                self.dynamo.save_user(record)
                self.last_cloud_error = None
                backend = "dynamodb"
            except Exception as exc:
                self.last_cloud_error = str(exc)
                backend = "local_backup"
                logger.warning("DynamoDB save_user failed; stored safely locally: %s", exc)

        user_pub = UserPublic(
            user_id=record["user_id"],
            email=record["email"],
            name=record["name"],
            created_at=record["created_at"],
        )
        return AuthResponse(token=self.issue_token(user_pub), user=user_pub, storage_backend=backend)

    def login(self, email: str, password: str) -> AuthResponse:
        clean_email = (email or "").strip().lower()
        record = self._get_user_record(clean_email)
        if record is None or not _verify_password(password or "", record.get("password_hash", "")):
            raise AuthError("Invalid email or password.")

        backend = "dynamodb" if (self.dynamo.is_configured and not self.last_cloud_error) else "local_backup"
        user_pub = UserPublic(
            user_id=record["user_id"],
            email=record["email"],
            name=record["name"],
            created_at=record.get("created_at", ""),
        )
        return AuthResponse(token=self.issue_token(user_pub), user=user_pub, storage_backend=backend)
