from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user
from app.errors import AppError
from app.models.master import Facility
from app.models.user import User
from app.schemas.common import LoginRequest, LoginResponse, UserOut
from app.security import create_access_token, login_rate_limiter, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _to_user_out(db: Session, user: User) -> UserOut:
    facility = db.get(Facility, user.facility_id) if user.facility_id else None
    return UserOut(
        id=user.id,
        username=user.username,
        full_name=user.full_name,
        role=user.role,
        facility_id=user.facility_id,
        facility_code=facility.code if facility else None,
        facility_name=facility.name if facility else None,
    )


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    login_rate_limiter.check_and_record(client_ip)

    user = db.query(User).filter(User.username == body.username.strip()).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise AppError("INVALID_CREDENTIALS", "Invalid username or password", status_code=401)

    token = create_access_token(
        user_id=user.id,
        username=user.username,
        role=user.role,
        facility_id=user.facility_id,
    )
    return LoginResponse(access_token=token, user=_to_user_out(db, user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _to_user_out(db, current_user)
