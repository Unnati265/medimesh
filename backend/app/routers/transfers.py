import json
from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user, require_roles
from app.errors import AppError
from app.models.master import Facility, Medicine, Vehicle
from app.models.user import User
from app.models.workflow import TransferOrder
from app.schemas.workflow import (
    TransferActionResponse,
    TransferCreateRequest,
    TransferLineOut,
    TransferOrderOut,
)
from app.services.settings_service import get_data_version
from app.services.workflow_service import (
    approve_transfer,
    create_transfer_from_proposal,
    dispatch_transfer,
    receive_transfer,
    reject_transfer,
)

router = APIRouter(prefix="/api/transfers", tags=["transfers"])


def _serialize_transfer(db: Session, order: TransferOrder) -> TransferOrderOut:
    facs = {f.id: f for f in db.query(Facility).all()}
    meds = {m.id: m for m in db.query(Medicine).all()}
    vehs = {v.id: v for v in db.query(Vehicle).all()}
    don = facs[order.donor_facility_id]
    rec = facs[order.receiver_facility_id]
    veh = vehs[order.vehicle_id]
    return TransferOrderOut(
        id=order.id,
        status=order.status,
        donor_facility_id=order.donor_facility_id,
        donor_code=don.code,
        donor_name=don.name,
        receiver_facility_id=order.receiver_facility_id,
        receiver_code=rec.code,
        receiver_name=rec.name,
        vehicle_id=order.vehicle_id,
        vehicle_name=veh.name,
        distance_km=order.distance_km,
        transit_hours=order.transit_hours,
        eta_days=order.eta_days,
        transport_cost=float(order.transport_cost),
        proposal_key=order.proposal_key,
        rationale=json.loads(order.rationale_json or "{}"),
        created_by=order.created_by,
        approved_by=order.approved_by,
        created_at=order.created_at,
        dispatched_at=order.dispatched_at,
        received_at=order.received_at,
        lines=[
            TransferLineOut(
                id=l.id,
                medicine_id=l.medicine_id,
                medicine_code=meds[l.medicine_id].code,
                medicine_name=meds[l.medicine_id].name,
                batch_id=l.batch_id,
                batch_no="",
                qty=l.qty,
                expiry_date=l.expiry_date,
            )
            for l in order.lines
        ],
    )


@router.get("", response_model=List[TransferOrderOut])
def list_transfers(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    orders = db.query(TransferOrder).order_by(TransferOrder.id.desc()).all()
    return [_serialize_transfer(db, o) for o in orders]


@router.get("/{transfer_id}", response_model=TransferOrderOut)
def get_transfer(
    transfer_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.get(TransferOrder, transfer_id)
    if not order:
        raise AppError("NOT_FOUND", f"Transfer order {transfer_id} not found", status_code=404)
    return _serialize_transfer(db, order)


@router.post("", response_model=TransferActionResponse)
def create_transfer(
    body: TransferCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order, ver = create_transfer_from_proposal(db, body.proposal_key, user)
    return TransferActionResponse(transfer=_serialize_transfer(db, order), data_version=ver)


@router.post("/{transfer_id}/approve", response_model=TransferActionResponse)
def approve_transfer_endpoint(
    transfer_id: int,
    user: User = Depends(require_roles("network_admin", "approver")),
    db: Session = Depends(get_db),
):
    order, ver = approve_transfer(db, transfer_id, user)
    return TransferActionResponse(transfer=_serialize_transfer(db, order), data_version=ver)


@router.post("/{transfer_id}/reject", response_model=TransferActionResponse)
def reject_transfer_endpoint(
    transfer_id: int,
    user: User = Depends(require_roles("network_admin", "approver")),
    db: Session = Depends(get_db),
):
    order, ver = reject_transfer(db, transfer_id, user)
    return TransferActionResponse(transfer=_serialize_transfer(db, order), data_version=ver)


@router.post("/{transfer_id}/dispatch", response_model=TransferActionResponse)
def dispatch_transfer_endpoint(
    transfer_id: int,
    user: User = Depends(require_roles("network_admin", "approver")),
    db: Session = Depends(get_db),
):
    order, ver = dispatch_transfer(db, transfer_id, user)
    return TransferActionResponse(transfer=_serialize_transfer(db, order), data_version=ver)


@router.post("/{transfer_id}/receive", response_model=TransferActionResponse)
def receive_transfer_endpoint(
    transfer_id: int,
    user: User = Depends(require_roles("network_admin", "approver")),
    db: Session = Depends(get_db),
):
    order, ver = receive_transfer(db, transfer_id, user)
    return TransferActionResponse(transfer=_serialize_transfer(db, order), data_version=ver)
