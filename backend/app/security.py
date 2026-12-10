from collections import defaultdict
from datetime import datetime, timedelta, timezone
import time
from typing import Dict, List
import bcrypt
import jwt

from app.config import get_settings
from app.errors import AppError


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user_id: int, username: str, role: str, facility_id: int | None) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "facility_id": facility_id,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=settings.jwt_expire_hours)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> Dict:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise AppError("TOKEN_EXPIRED", "Authentication token has expired", status_code=401) from exc
    except jwt.InvalidTokenError as exc:
        raise AppError("INVALID_TOKEN", "Invalid authentication token", status_code=401) from exc


class LoginRateLimiter:
    def __init__(self, max_attempts: int = 10, window_seconds: int = 60):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: Dict[str, List[float]] = defaultdict(list)

    def check_and_record(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        recent = [ts for ts in self._attempts[key] if ts > cutoff]
        if len(recent) >= self.max_attempts:
            self._attempts[key] = recent
            raise AppError(
                "RATE_LIMITED",
                "Too many login attempts. Please wait a minute before trying again.",
                status_code=429,
                details={"retry_after_seconds": self.window_seconds},
            )
        recent.append(now)
        self._attempts[key] = recent

    def reset(self) -> None:
        self._attempts.clear()


login_rate_limiter = LoginRateLimiter()
