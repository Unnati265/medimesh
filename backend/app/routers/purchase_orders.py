from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user, require_roles
from app.models.master import Facility, Medicine, Supplier
from app.models.user import User
from app.models.workflow import PurchaseOrder
from app.schemas.workflow import (
    POActionResponse,
    POCreateRequest,
    PurchaseOrderLineOut,
    PurchaseOrderOut,
)
from app.services.workflow_service import (
    approve_po,
    create_po_from_recommendation,
    receive_po,
)

router = APIRouter(prefix="/api/purchase-orders", tags=["purchase_orders"])


def _serialize_po(db: Session, po: PurchaseOrder) -> PurchaseOrderOut:
    facs = {f.id: f for f in db.query(Facility).all()}
    meds = {m.id: m for m in db.query(Medicine).all()}
    sups = {s.id: s for s in db.query(Supplier).all()}
    fac = facs[po.facility_id]
    sup = sups[po.supplier_id]
    total_cost = sum(float(l.unit_price) * l.qty for l in po.lines)
    return PurchaseOrderOut(
        id=po.id,
        facility_id=po.facility_id,
        facility_code=fac.code,
        facility_name=fac.name,
        supplier_id=po.supplier_id,
        supplier_name=sup.name,
        status=po.status,
        created_by=po.created_by,
        approved_by=po.approved_by,
        created_at=po.created_at,
        expected_date=po.expected_date,
        is_emergency=po.is_emergency,
        recommendation_key=po.recommendation_key,
        total_cost=round(total_cost, 2),
        lines=[
            PurchaseOrderLineOut(
                id=l.id,
                medicine_id=l.medicine_id,
                medicine_code=meds[l.medicine_id].code,
                medicine_name=meds[l.medicine_id].name,
                qty=l.qty,
                unit_price=float(l.unit_price),
                expected_date=l.expected_date,
            )
            for l in po.lines
        ],
    )


@router.get("", response_model=List[PurchaseOrderOut])
def list_pos(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pos = db.query(PurchaseOrder).order_by(PurchaseOrder.id.desc()).all()
    return [_serialize_po(db, po) for po in pos]


@router.post("", response_model=POActionResponse)
def create_po(
    body: POCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    po, ver = create_po_from_recommendation(db, body.recommendation_key, user)
    return POActionResponse(purchase_order=_serialize_po(db, po), data_version=ver)


@router.post("/{po_id}/approve", response_model=POActionResponse)
def approve_po_endpoint(
    po_id: int,
    user: User = Depends(require_roles("network_admin", "approver")),
    db: Session = Depends(get_db),
):
    po, ver = approve_po(db, po_id, user)
    return POActionResponse(purchase_order=_serialize_po(db, po), data_version=ver)


@router.post("/{po_id}/receive", response_model=POActionResponse)
def receive_po_endpoint(
    po_id: int,
    user: User = Depends(require_roles("network_admin", "approver")),
    db: Session = Depends(get_db),
):
    po, ver = receive_po(db, po_id, user)
    return POActionResponse(purchase_order=_serialize_po(db, po), data_version=ver)
