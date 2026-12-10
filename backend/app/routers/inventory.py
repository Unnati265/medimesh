from datetime import timedelta
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import assert_facility_write_access, get_current_user
from app.errors import AppError
from app.models.inventory import Batch, InventoryTransaction
from app.models.master import Facility, Medicine
from app.models.user import User
from app.schemas.intel import (
    DailySeriesPointOut,
    PairDetailResponse,
    SurplusRowOut,
)
from app.schemas.inventory import (
    BatchAdjustRequest,
    BatchOut,
    BatchReceiveRequest,
    InventoryListResponse,
    InventorySummaryRow,
    MutationResponse,
    WriteOffExpiredRequest,
)
from app.services.audit_service import write_audit_log
from app.services.cache import engine_cache
from app.services.intel_serializer import (
    serialize_expiry_item,
    serialize_procurement_rec,
    serialize_projection_points,
    serialize_proposal,
    serialize_risk_row,
    serialize_unmatched,
)
from app.services.settings_service import bump_data_version, get_as_of_date

router = APIRouter(prefix="/api/inventory", tags=["inventory"])


@router.get("", response_model=InventoryListResponse)
def list_inventory(
    facility_id: Optional[int] = Query(default=None, ge=1),
    medicine_id: Optional[int] = Query(default=None, ge=1),
    risk: Optional[str] = Query(default=None, pattern="^(CRITICAL|HIGH|MEDIUM|LOW)$"),
    status: Optional[str] = Query(default=None, pattern="^(low|expiring|surplus|ok)$"),
    search: Optional[str] = Query(default=None, max_length=100),
    sort_by: str = Query(default="risk_score", pattern="^(risk_score|cover_days|usable_stock|nearest_expiry|facility|medicine)$"),
    sort_dir: str = Query(default="desc", pattern="^(asc|desc)$"),
    include_batches: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    snap, res = engine_cache.get_or_compute(db)
    batches_by_pair: dict[tuple[int, int], list] = {}
    for b in snap.batches:
        if b.qty_on_hand > 0 and b.status != "depleted":
            batches_by_pair.setdefault((b.facility_id, b.medicine_id), []).append(b)

    rows: list[InventorySummaryRow] = []
    q = (search or "").strip().lower()

    for (fid, mid), proj in res.baseline_projections.items():
        if facility_id and fid != facility_id:
            continue
        if medicine_id and mid != medicine_id:
            continue
        fac = snap.facilities[fid]
        med = snap.medicines[mid]
        rk = res.baseline_risks[(fid, mid)]
        sr = res.surpluses[(fid, mid)]
        exp_items = res.baseline_expiry.get((fid, mid), [])

        if risk and rk.risk_class != risk:
            continue

        if q and q not in fac.name.lower() and q not in fac.code.lower() and q not in med.name.lower() and q not in med.code.lower():
            continue

        has_expiring = any(e.expiry_class in ("EXPIRED", "RED", "AMBER") for e in exp_items)
        if rk.risk_class in ("CRITICAL", "HIGH"):
            status_tag = "low"
        elif has_expiring:
            status_tag = "expiring"
        elif sr.transferable_surplus_qty > 0:
            status_tag = "surplus"
        else:
            status_tag = "ok"

        if status and status_tag != status:
            continue

        pair_batches = batches_by_pair.get((fid, mid), [])
        active_dates = [b.expiry_date for b in pair_batches if b.status == "active" and b.qty_on_hand > 0]
        nearest_exp = min(active_dates) if active_dates else None

        exp_map = {e.batch_id: e for e in exp_items}
        batch_outs = None
        if include_batches:
            batch_outs = [
                BatchOut(
                    id=b.id,
                    facility_id=b.facility_id,
                    medicine_id=b.medicine_id,
                    batch_no=b.batch_no,
                    manufacture_date=b.manufacture_date,
                    expiry_date=b.expiry_date,
                    qty_received=b.qty_received,
                    qty_on_hand=b.qty_on_hand,
                    unit_cost=b.unit_cost,
                    received_date=b.received_date,
                    status=b.status,
                    days_to_expiry=(b.expiry_date - snap.as_of_date).days,
                    expiry_class=exp_map[b.id].expiry_class if b.id in exp_map else "GREEN",
                    wastage_qty_p50=round(exp_map[b.id].wastage_qty_p50, 1) if b.id in exp_map else 0.0,
                    wastage_value_p50=round(exp_map[b.id].wastage_value_p50, 2) if b.id in exp_map else 0.0,
                    recommended_action=exp_map[b.id].recommended_action if b.id in exp_map else "NONE",
                )
                for b in sorted(pair_batches, key=lambda x: (x.expiry_date, x.id))
            ]

        rows.append(
            InventorySummaryRow(
                facility_id=fid,
                facility_code=fac.code,
                facility_name=fac.name,
                facility_tier=fac.tier,
                medicine_id=mid,
                medicine_code=med.code,
                medicine_name=med.name,
                ved_class=med.ved_class,
                cold_chain_required=med.cold_chain_required,
                unit_label=med.unit_label,
                on_hand_total=proj.on_hand_total,
                usable_stock=proj.usable_stock_now,
                expired_quarantine_qty=proj.expired_quarantine_qty,
                committed_outgoing_qty=proj.committed_outgoing_qty,
                committed_inbound_qty=proj.committed_inbound_qty,
                open_po_qty=proj.open_po_qty,
                nearest_expiry=nearest_exp,
                cover_days=round(rk.p50_stockout_days, 1) if rk.p50_stockout_days is not None else None,
                risk_class=rk.risk_class,
                is_overstock=rk.is_overstock,
                risk_score=rk.risk_score,
                status_tag=status_tag,
                batch_count=len(pair_batches),
                batches=batch_outs,
            )
        )

    reverse = sort_dir == "desc"
    if sort_by == "risk_score":
        rows.sort(key=lambda r: (r.risk_score, -r.facility_id), reverse=reverse)
    elif sort_by == "cover_days":
        rows.sort(key=lambda r: (r.cover_days if r.cover_days is not None else 999.0), reverse=reverse)
    elif sort_by == "usable_stock":
        rows.sort(key=lambda r: r.usable_stock, reverse=reverse)
    elif sort_by == "nearest_expiry":
        rows.sort(key=lambda r: (r.nearest_expiry.isoformat() if r.nearest_expiry else "9999-12-31"), reverse=reverse)
    elif sort_by == "facility":
        rows.sort(key=lambda r: (r.facility_code, r.medicine_code), reverse=reverse)
    elif sort_by == "medicine":
        rows.sort(key=lambda r: (r.medicine_name, r.facility_code), reverse=reverse)

    total = len(rows)
    start = (page - 1) * page_size
    paged = rows[start : start + page_size]

    return InventoryListResponse(
        as_of_date=snap.as_of_date,
        data_version=snap.data_version,
        total=total,
        page=page,
        page_size=page_size,
        items=paged,
    )


@router.get("/{facility_id}/{medicine_id}", response_model=PairDetailResponse)
def get_inventory_detail(
    facility_id: int,
    medicine_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    snap, res = engine_cache.get_or_compute(db)
    pair = (facility_id, medicine_id)
    if pair not in res.baseline_risks:
        raise AppError("NOT_FOUND", "Facility-medicine pair not found", status_code=404)

    fac = snap.facilities[facility_id]
    med = snap.medicines[medicine_id]
    fc = res.forecasts[pair]
    after_rk = res.after_risks[pair]
    sr = res.surpluses[pair]

    props_in = [
        serialize_proposal(snap, p)
        for p in res.redistribution.proposals
        if p.receiver_facility_id == facility_id and p.medicine_id == medicine_id
    ]
    props_out = [
        serialize_proposal(snap, p)
        for p in res.redistribution.proposals
        if p.donor_facility_id == facility_id and p.medicine_id == medicine_id
    ]
    unm = next(
        (
            serialize_unmatched(snap, u)
            for u in res.redistribution.unmatched_shortages
            if u.facility_id == facility_id and u.medicine_id == medicine_id
        ),
        None,
    )
    proc = next(
        (
            serialize_procurement_rec(snap, r)
            for r in res.procurement
            if r.facility_id == facility_id and r.medicine_id == medicine_id
        ),
        None,
    )

    return PairDetailResponse(
        as_of_date=snap.as_of_date,
        data_version=snap.data_version,
        facility_id=facility_id,
        facility_code=fac.code,
        facility_name=fac.name,
        medicine_id=medicine_id,
        medicine_code=med.code,
        medicine_name=med.name,
        unit_label=med.unit_label,
        ved_class=med.ved_class,
        cold_chain_required=med.cold_chain_required,
        risk=serialize_risk_row(snap, res, facility_id, medicine_id),
        after_risk_class=after_rk.risk_class,
        after_p50_stockout_days=round(after_rk.p50_stockout_days, 2) if after_rk.p50_stockout_days is not None else None,
        batches=[serialize_expiry_item(snap, e) for e in res.baseline_expiry.get(pair, [])],
        history_series=[DailySeriesPointOut(date=d, qty=round(v, 2)) for d, v in zip(fc.history_dates, fc.history_raw)],
        forecast_series=[DailySeriesPointOut(date=d, qty=round(v, 2)) for d, v in zip(fc.forecast_dates, fc.mu_daily)],
        projection_baseline=serialize_projection_points(res.baseline_projections[pair]),
        projection_after=serialize_projection_points(res.after_projections[pair]),
        proposals_inbound=props_in,
        proposals_outbound=props_out,
        unmatched=unm,
        procurement=proc,
        surplus=SurplusRowOut(
            facility_id=facility_id,
            facility_code=fac.code,
            facility_name=fac.name,
            medicine_id=medicine_id,
            medicine_code=med.code,
            medicine_name=med.name,
            usable_stock_now=sr.usable_stock_now,
            retention_target=round(sr.retention_target, 1),
            safety_stock=round(sr.safety_stock, 1),
            transferable_surplus_qty=sr.transferable_surplus_qty,
            transferable_value=round(sr.transferable_value, 2),
        ),
    )


@router.post("/receive", response_model=MutationResponse)
def receive_batch(
    body: BatchReceiveRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fac = db.get(Facility, body.facility_id)
    med = db.get(Medicine, body.medicine_id)
    if not fac or not med:
        raise AppError("NOT_FOUND", "Facility or medicine not found", status_code=404)
    assert_facility_write_access(user, body.facility_id)

    as_of = get_as_of_date(db)
    rec_date = body.received_date or as_of
    cost = body.unit_cost if body.unit_cost is not None else float(med.unit_cost)

    existing = (
        db.query(Batch)
        .filter(
            Batch.facility_id == body.facility_id,
            Batch.medicine_id == body.medicine_id,
            Batch.batch_no == body.batch_no.strip(),
        )
        .first()
    )
    if existing:
        existing.qty_received += body.qty
        existing.qty_on_hand += body.qty
        existing.expiry_date = body.expiry_date
        existing.status = "active"
        batch_obj = existing
    else:
        batch_obj = Batch(
            facility_id=body.facility_id,
            medicine_id=body.medicine_id,
            batch_no=body.batch_no.strip(),
            manufacture_date=body.manufacture_date,
            expiry_date=body.expiry_date,
            qty_received=body.qty,
            qty_on_hand=body.qty,
            unit_cost=cost,
            received_date=rec_date,
            status="active",
        )
        db.add(batch_obj)
        db.flush()

    db.add(
        InventoryTransaction(
            facility_id=body.facility_id,
            medicine_id=body.medicine_id,
            batch_id=batch_obj.id,
            type="receipt",
            qty_delta=body.qty,
            ref_type="manual_receipt",
            ref_id=batch_obj.id,
            created_by=user.id,
            note=body.note or f"Received batch {batch_obj.batch_no}",
        )
    )
    write_audit_log(
        db,
        user_id=user.id,
        action="RECEIVE_BATCH",
        entity_type="batch",
        entity_id=batch_obj.id,
        detail={"facility_id": body.facility_id, "medicine_id": body.medicine_id, "qty": body.qty},
    )
    new_ver = bump_data_version(db)
    db.commit()
    engine_cache.invalidate()
    return MutationResponse(
        status="ok",
        data_version=new_ver,
        message=f"Received {body.qty} units into batch {batch_obj.batch_no}",
        detail={"batch_id": batch_obj.id},
    )


@router.post("/adjust", response_model=MutationResponse)
def adjust_batch(
    body: BatchAdjustRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    batch = db.get(Batch, body.batch_id)
    if not batch:
        raise AppError("NOT_FOUND", f"Batch {body.batch_id} not found", status_code=404)
    assert_facility_write_access(user, batch.facility_id)

    new_qty = batch.qty_on_hand + body.qty_delta
    if new_qty < 0:
        raise AppError(
            "NEGATIVE_STOCK",
            f"Adjustment would result in negative stock ({new_qty})",
            status_code=400,
            details={"current_qty": batch.qty_on_hand, "qty_delta": body.qty_delta},
        )
    batch.qty_on_hand = new_qty
    batch.status = "depleted" if new_qty == 0 else "active"

    db.add(
        InventoryTransaction(
            facility_id=batch.facility_id,
            medicine_id=batch.medicine_id,
            batch_id=batch.id,
            type="adjustment",
            qty_delta=body.qty_delta,
            ref_type="manual_adjustment",
            ref_id=batch.id,
            created_by=user.id,
            note=body.reason,
        )
    )
    write_audit_log(
        db,
        user_id=user.id,
        action="ADJUST_BATCH",
        entity_type="batch",
        entity_id=batch.id,
        detail={"qty_delta": body.qty_delta, "reason": body.reason, "new_qty": new_qty},
    )
    new_ver = bump_data_version(db)
    db.commit()
    engine_cache.invalidate()
    return MutationResponse(
        status="ok",
        data_version=new_ver,
        message=f"Adjusted batch {batch.batch_no} by {body.qty_delta:+d} (new on-hand: {new_qty})",
        detail={"batch_id": batch.id, "qty_on_hand": new_qty},
    )


@router.post("/writeoff-expired", response_model=MutationResponse)
def writeoff_expired(
    body: WriteOffExpiredRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    as_of = get_as_of_date(db)
    cutoff = as_of + timedelta(days=1)
    query = db.query(Batch).filter(Batch.qty_on_hand > 0, Batch.expiry_date < cutoff)
    if body.batch_ids:
        query = query.filter(Batch.id.in_(body.batch_ids))
    if body.facility_id:
        query = query.filter(Batch.facility_id == body.facility_id)

    targets = query.all()
    if not targets:
        raise AppError("NO_EXPIRED_BATCHES", "No eligible expired batches found to write off", status_code=404)

    written_off_units = 0
    for b in targets:
        assert_facility_write_access(user, b.facility_id)
        qty_removed = b.qty_on_hand
        written_off_units += qty_removed
        b.qty_on_hand = 0
        b.status = "quarantined"
        db.add(
            InventoryTransaction(
                facility_id=b.facility_id,
                medicine_id=b.medicine_id,
                batch_id=b.id,
                type="expiry_writeoff",
                qty_delta=-qty_removed,
                ref_type="expiry_writeoff",
                ref_id=b.id,
                created_by=user.id,
                note=body.note,
            )
        )

    write_audit_log(
        db,
        user_id=user.id,
        action="WRITEOFF_EXPIRED",
        entity_type="batch",
        detail={"batches": [b.id for b in targets], "units_written_off": written_off_units},
    )
    new_ver = bump_data_version(db)
    db.commit()
    engine_cache.invalidate()
    return MutationResponse(
        status="ok",
        data_version=new_ver,
        message=f"Quarantined and wrote off {written_off_units} expired units across {len(targets)} batch(es)",
        detail={"batch_count": len(targets), "units_written_off": written_off_units},
    )
