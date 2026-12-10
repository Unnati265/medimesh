import json
from typing import List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import require_roles
from app.models.audit import AuditLog
from app.models.user import User
from app.schemas.common import AuditLogOut
from app.seed.generate import seed_database
from app.services.cache import engine_cache

router = APIRouter(prefix="/api", tags=["admin"])


@router.get("/health")
def health_check():
    return {"status": "ok", "service": "medimesh"}


@router.post("/admin/reseed")
def reseed_demo_data(
    _user: User = Depends(require_roles("network_admin")),
    db: Session = Depends(get_db),
):
    summary = seed_database(db, drop_existing=True)
    engine_cache.invalidate()
    return {"status": "ok", "summary": summary}


@router.get("/admin/audit", response_model=List[AuditLogOut])
def get_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    _user: User = Depends(require_roles("network_admin", "approver")),
    db: Session = Depends(get_db),
):
    rows = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(limit).all()
    user_map = {u.id: u.username for u in db.query(User).all()}
    return [
        AuditLogOut(
            id=r.id,
            user_id=r.user_id,
            username=user_map.get(r.user_id) if r.user_id else None,
            action=r.action,
            entity_type=r.entity_type,
            entity_id=r.entity_id,
            detail=json.loads(r.detail_json or "{}"),
            created_at=r.created_at,
        )
        for r in rows
    ]
