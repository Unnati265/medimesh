from datetime import timedelta
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import assert_facility_write_access, get_current_user
from app.errors import AppError
from app.models.inventory import Batch, ConsumptionDaily, InventoryTransaction
from app.models.master import Facility, Medicine
from app.models.user import User
from app.schemas.inventory import ConsumptionUpsertRequest, MutationResponse
from app.services.audit_service import write_audit_log
from app.services.cache import engine_cache
from app.services.settings_service import bump_data_version, get_as_of_date

router = APIRouter(prefix="/api/consumption", tags=["consumption"])


@router.post("", response_model=MutationResponse)
def upsert_consumption(
    body: ConsumptionUpsertRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fac = db.get(Facility, body.facility_id)
    med = db.get(Medicine, body.medicine_id)
    if not fac or not med:
        raise AppError("NOT_FOUND", "Facility or medicine not found", status_code=404)
    assert_facility_write_access(user, body.facility_id)

    as_of = get_as_of_date(db)
    existing = (
        db.query(ConsumptionDaily)
        .filter(
            ConsumptionDaily.facility_id == body.facility_id,
            ConsumptionDaily.medicine_id == body.medicine_id,
            ConsumptionDaily.date == body.date,
        )
        .first()
    )
    prev_qty = existing.qty_dispensed if existing else 0
    delta_dispensed = body.qty_dispensed - prev_qty

    if existing:
        existing.qty_dispensed = body.qty_dispensed
    else:
        db.add(
            ConsumptionDaily(
                facility_id=body.facility_id,
                medicine_id=body.medicine_id,
                date=body.date,
                qty_dispensed=body.qty_dispensed,
            )
        )

    # Decrement active usable batches in FEFO order for net newly dispensed units
    if delta_dispensed > 0:
        usable_batches = (
            db.query(Batch)
            .filter(
                Batch.facility_id == body.facility_id,
                Batch.medicine_id == body.medicine_id,
                Batch.status == "active",
                Batch.qty_on_hand > 0,
                Batch.expiry_date >= as_of + timedelta(days=1),
            )
            .order_by(Batch.expiry_date.asc(), Batch.id.asc())
            .all()
        )
        rem = delta_dispensed
        for b in usable_batches:
            if rem <= 0:
                break
            take = min(b.qty_on_hand, rem)
            b.qty_on_hand -= take
            if b.qty_on_hand == 0:
                b.status = "depleted"
            rem -= take
            db.add(
                InventoryTransaction(
                    facility_id=body.facility_id,
                    medicine_id=body.medicine_id,
                    batch_id=b.id,
                    type="dispense",
                    qty_delta=-take,
                    ref_type="consumption_daily",
                    created_by=user.id,
                    note=body.note or f"Dispensed on {body.date.isoformat()}",
                )
            )

    write_audit_log(
        db,
        user_id=user.id,
        action="UPSERT_CONSUMPTION",
        entity_type="consumption_daily",
        detail={
            "facility_id": body.facility_id,
            "medicine_id": body.medicine_id,
            "date": body.date.isoformat(),
            "qty_dispensed": body.qty_dispensed,
            "net_delta": delta_dispensed,
        },
    )
    new_ver = bump_data_version(db)
    db.commit()
    engine_cache.invalidate()
    return MutationResponse(
        status="ok",
        data_version=new_ver,
        message=f"Recorded {body.qty_dispensed} dispensed units on {body.date.isoformat()}",
        detail={"delta_applied_to_batches": max(0, delta_dispensed)},
    )
