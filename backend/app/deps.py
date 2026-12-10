from typing import Callable, Optional
from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError
from app.models.user import User
from app.security import decode_access_token


def get_current_user(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AppError("UNAUTHORIZED", "Missing or invalid Authorization header", status_code=401)
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)
    user_id_str = payload.get("sub")
    if not user_id_str or not str(user_id_str).isdigit():
        raise AppError("INVALID_TOKEN", "Invalid token subject", status_code=401)
    user = db.get(User, int(user_id_str))
    if not user:
        raise AppError("UNAUTHORIZED", "User no longer exists", status_code=401)
    return user


def require_roles(*roles: str) -> Callable[[User], User]:
    def _checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise AppError(
                "FORBIDDEN",
                f"Role '{user.role}' is not permitted to perform this action",
                status_code=403,
                details={"required_roles": list(roles), "actual_role": user.role},
            )
        return user

    return _checker


def assert_facility_write_access(user: User, facility_id: int) -> None:
    if user.role in ("network_admin", "approver"):
        return
    if user.role == "pharmacist" and user.facility_id == facility_id:
        return
    raise AppError(
        "FORBIDDEN",
        "Pharmacists can only modify inventory or consumption for their assigned facility",
        status_code=403,
        details={"user_facility_id": user.facility_id, "target_facility_id": facility_id},
    )
