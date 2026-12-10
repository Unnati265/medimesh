from datetime import datetime, timedelta, timezone
import json
from typing import Dict
from sqlalchemy.orm import Session

from app.engine.pipeline import run_pipeline
from app.errors import AppError
from app.models.inventory import Batch, InventoryTransaction
from app.models.master import Facility, Medicine, Supplier, Vehicle
from app.models.user import User
from app.models.workflow import PurchaseOrder, PurchaseOrderLine, TransferLine, TransferOrder
from app.services.audit_service import write_audit_log
from app.services.cache import engine_cache
from app.services.settings_service import bump_data_version, get_as_of_date
from app.services.snapshot_service import build_snapshot


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def create_transfer_from_proposal(db: Session, proposal_key: str, user: User) -> tuple[TransferOrder, int]:
    # Recompute fresh snapshot & pipeline (never trust client quantities)
    snap = build_snapshot(db)
    res = run_pipeline(snap)
    prop = next((p for p in res.redistribution.proposals if p.proposal_key == proposal_key), None)
    if prop is None:
        raise AppError(
            "STALE_PROPOSAL",
            "Proposal is no longer valid under current inventory and constraints",
            status_code=409,
            details={"proposal_key": proposal_key, "data_version": snap.data_version},
        )

    # Double-check all constraints passed and donor batches have enough uncommitted stock
    if not all(c.passed for c in prop.constraints):
        raise AppError(
            "CONSTRAINT_VIOLATION",
            "Proposal constraints are no longer satisfied",
            status_code=409,
        )

    # Check if already committed for this proposal_key
    existing = (
        db.query(TransferOrder)
        .filter(
            TransferOrder.proposal_key == proposal_key,
            TransferOrder.status.in_(["requested", "approved", "in_transit"]),
        )
        .first()
    )
    if existing:
        raise AppError(
            "DUPLICATE_TRANSFER",
            "A transfer order for this proposal is already active",
            status_code=409,
            details={"transfer_id": existing.id},
        )

    is_approver = user.role in ("network_admin", "approver")
    initial_status = "approved" if is_approver else "requested"

    rationale = {
        "edge_score": prop.edge_score,
        "receiver_before_risk": prop.receiver_before_risk,
        "receiver_after_risk": prop.receiver_after_risk,
        "receiver_before_p50": prop.receiver_before_p50,
        "receiver_after_p50": prop.receiver_after_p50,
        "donor_after_risk": prop.donor_after_risk,
        "wastage_avoided_units": prop.wastage_avoided_units,
        "wastage_avoided_value": prop.wastage_avoided_value,
        "constraints": [
            {"name": c.name, "passed": c.passed, "measured": c.measured, "threshold": c.threshold}
            for c in prop.constraints
        ],
    }

    order = TransferOrder(
        status=initial_status,
        donor_facility_id=prop.donor_facility_id,
        receiver_facility_id=prop.receiver_facility_id,
        vehicle_id=prop.vehicle_id,
        distance_km=prop.distance_km,
        transit_hours=prop.transit_hours,
        eta_days=prop.eta_days,
        transport_cost=prop.transport_cost,
        proposal_key=prop.proposal_key,
        rationale_json=json.dumps(rationale),
        created_by=user.id,
        approved_by=user.id if is_approver else None,
    )
    db.add(order)
    db.flush()

    for b in prop.batches:
        db.add(
            TransferLine(
                transfer_id=order.id,
                medicine_id=prop.medicine_id,
                batch_id=b.batch_id,
                qty=b.qty,
                expiry_date=b.expiry_date,
            )
        )

    write_audit_log(
        db,
        user_id=user.id,
        action="CREATE_TRANSFER",
        entity_type="transfer_order",
        entity_id=order.id,
        detail={"proposal_key": proposal_key, "status": initial_status, "qty": prop.qty},
    )
    new_ver = bump_data_version(db)
    db.commit()
    engine_cache.invalidate()
    db.refresh(order)
    return order, new_ver


def approve_transfer(db: Session, transfer_id: int, user: User) -> tuple[TransferOrder, int]:
    order = db.get(TransferOrder, transfer_id)
    if not order:
        raise AppError("NOT_FOUND", f"Transfer order {transfer_id} not found", status_code=404)
    if order.status != "requested":
        raise AppError(
            "INVALID_TRANSITION",
            f"Cannot approve transfer in status '{order.status}'",
            status_code=409,
        )
    order.status = "approved"
    order.approved_by = user.id
    write_audit_log(db, user_id=user.id, action="APPROVE_TRANSFER", entity_type="transfer_order", entity_id=order.id)
    new_ver = bump_data_version(db)
    db.commit()
    engine_cache.invalidate()
    db.refresh(order)
    return order, new_ver


def reject_transfer(db: Session, transfer_id: int, user: User) -> tuple[TransferOrder, int]:
    order = db.get(TransferOrder, transfer_id)
    if not order:
        raise AppError("NOT_FOUND", f"Transfer order {transfer_id} not found", status_code=404)
    if order.status not in ("requested", "approved"):
        raise AppError(
            "INVALID_TRANSITION",
            f"Cannot reject transfer in status '{order.status}'",
            status_code=409,
        )
    order.status = "rejected"
    write_audit_log(db, user_id=user.id, action="REJECT_TRANSFER", entity_type="transfer_order", entity_id=order.id)
    new_ver = bump_data_version(db)
    db.commit()
    engine_cache.invalidate()
    db.refresh(order)
    return order, new_ver


def dispatch_transfer(db: Session, transfer_id: int, user: User) -> tuple[TransferOrder, int]:
    order = db.get(TransferOrder, transfer_id)
    if not order:
        raise AppError("NOT_FOUND", f"Transfer order {transfer_id} not found", status_code=404)
    if order.status != "approved":
        raise AppError(
            "INVALID_TRANSITION",
            f"Transfer must be 'approved' before dispatch (current: '{order.status}')",
            status_code=409,
        )

    for line in order.lines:
        batch = db.get(Batch, line.batch_id)
        if not batch or batch.qty_on_hand < line.qty:
            raise AppError(
                "INSUFFICIENT_BATCH_STOCK",
                f"Donor batch {line.batch_id} has insufficient stock for dispatch",
                status_code=409,
            )
        batch.qty_on_hand -= line.qty
        if batch.qty_on_hand == 0:
            batch.status = "depleted"
        db.add(
            InventoryTransaction(
                facility_id=order.donor_facility_id,
                medicine_id=line.medicine_id,
                batch_id=batch.id,
                type="transfer_out",
                qty_delta=-line.qty,
                ref_type="transfer_order",
                ref_id=order.id,
                created_by=user.id,
                note=f"Dispatched transfer #{order.id} to facility {order.receiver_facility_id}",
            )
        )

    order.status = "in_transit"
    order.dispatched_at = utcnow()
    write_audit_log(db, user_id=user.id, action="DISPATCH_TRANSFER", entity_type="transfer_order", entity_id=order.id)
    new_ver = bump_data_version(db)
    db.commit()
    engine_cache.invalidate()
    db.refresh(order)
    return order, new_ver


def receive_transfer(db: Session, transfer_id: int, user: User) -> tuple[TransferOrder, int]:
    order = db.get(TransferOrder, transfer_id)
    if not order:
        raise AppError("NOT_FOUND", f"Transfer order {transfer_id} not found", status_code=404)
    if order.status != "in_transit":
        raise AppError(
            "INVALID_TRANSITION",
            f"Transfer must be 'in_transit' before receiving (current: '{order.status}')",
            status_code=409,
        )

    as_of = get_as_of_date(db)
    for line in order.lines:
        donor_batch = db.get(Batch, line.batch_id)
        # Check if receiver already has same batch_no
        rec_batch_no = donor_batch.batch_no if donor_batch else f"TR-{order.id}-{line.batch_id}"
        existing_rec = (
            db.query(Batch)
            .filter(
                Batch.facility_id == order.receiver_facility_id,
                Batch.medicine_id == line.medicine_id,
                Batch.batch_no == rec_batch_no,
            )
            .first()
        )
        if existing_rec:
            existing_rec.qty_received += line.qty
            existing_rec.qty_on_hand += line.qty
            if existing_rec.status == "depleted" and existing_rec.qty_on_hand > 0:
                existing_rec.status = "active"
            target_batch = existing_rec
        else:
            mfg = donor_batch.manufacture_date if donor_batch else (line.expiry_date - timedelta(days=365))
            cost = donor_batch.unit_cost if donor_batch else db.get(Medicine, line.medicine_id).unit_cost
            target_batch = Batch(
                facility_id=order.receiver_facility_id,
                medicine_id=line.medicine_id,
                batch_no=rec_batch_no,
                manufacture_date=mfg,
                expiry_date=line.expiry_date,
                qty_received=line.qty,
                qty_on_hand=line.qty,
                unit_cost=cost,
                received_date=as_of,
                status="active",
            )
            db.add(target_batch)
            db.flush()

        db.add(
            InventoryTransaction(
                facility_id=order.receiver_facility_id,
                medicine_id=line.medicine_id,
                batch_id=target_batch.id,
                type="transfer_in",
                qty_delta=line.qty,
                ref_type="transfer_order",
                ref_id=order.id,
                created_by=user.id,
                note=f"Received transfer #{order.id} from facility {order.donor_facility_id}",
            )
        )

    order.status = "received"
    order.received_at = utcnow()
    write_audit_log(db, user_id=user.id, action="RECEIVE_TRANSFER", entity_type="transfer_order", entity_id=order.id)
    new_ver = bump_data_version(db)
    db.commit()
    engine_cache.invalidate()
    db.refresh(order)
    return order, new_ver


def create_po_from_recommendation(db: Session, recommendation_key: str, user: User) -> tuple[PurchaseOrder, int]:
    snap = build_snapshot(db)
    res = run_pipeline(snap)
    rec = next((r for r in res.procurement if r.recommendation_key == recommendation_key), None)
    if rec is None:
        raise AppError(
            "STALE_RECOMMENDATION",
            "Procurement recommendation is no longer valid under current inventory",
            status_code=409,
        )

    as_of = snap.as_of_date
    exp_date = as_of + timedelta(days=max(1, int(round(rec.effective_lead_days))))
    is_approver = user.role in ("network_admin", "approver")
    initial_status = "approved" if is_approver else "draft"

    po = PurchaseOrder(
        facility_id=rec.facility_id,
        supplier_id=rec.supplier_id,
        status=initial_status,
        created_by=user.id,
        approved_by=user.id if is_approver else None,
        expected_date=exp_date,
        is_emergency=rec.is_emergency,
        recommendation_key=rec.recommendation_key,
    )
    db.add(po)
    db.flush()
    db.add(
        PurchaseOrderLine(
            po_id=po.id,
            medicine_id=rec.medicine_id,
            qty=rec.recommended_qty,
            unit_price=rec.unit_price,
            expected_date=exp_date,
        )
    )
    write_audit_log(
        db,
        user_id=user.id,
        action="CREATE_PO",
        entity_type="purchase_order",
        entity_id=po.id,
        detail={"recommendation_key": recommendation_key, "qty": rec.recommended_qty, "status": initial_status},
    )
    new_ver = bump_data_version(db)
    db.commit()
    engine_cache.invalidate()
    db.refresh(po)
    return po, new_ver


def approve_po(db: Session, po_id: int, user: User) -> tuple[PurchaseOrder, int]:
    po = db.get(PurchaseOrder, po_id)
    if not po:
        raise AppError("NOT_FOUND", f"Purchase order {po_id} not found", status_code=404)
    if po.status != "draft":
        raise AppError("INVALID_TRANSITION", f"Cannot approve PO in status '{po.status}'", status_code=409)
    po.status = "approved"
    po.approved_by = user.id
    write_audit_log(db, user_id=user.id, action="APPROVE_PO", entity_type="purchase_order", entity_id=po.id)
    new_ver = bump_data_version(db)
    db.commit()
    engine_cache.invalidate()
    db.refresh(po)
    return po, new_ver


def receive_po(db: Session, po_id: int, user: User) -> tuple[PurchaseOrder, int]:
    po = db.get(PurchaseOrder, po_id)
    if not po:
        raise AppError("NOT_FOUND", f"Purchase order {po_id} not found", status_code=404)
    if po.status not in ("approved", "ordered"):
        raise AppError("INVALID_TRANSITION", f"PO must be approved/ordered before receive (current: '{po.status}')", status_code=409)

    as_of = get_as_of_date(db)
    for line in po.lines:
        med = db.get(Medicine, line.medicine_id)
        batch_no = f"PO-{po.id}-M{line.medicine_id}"
        batch = Batch(
            facility_id=po.facility_id,
            medicine_id=line.medicine_id,
            batch_no=batch_no,
            manufacture_date=as_of - timedelta(days=30),
            expiry_date=as_of + timedelta(days=med.typical_shelf_life_days),
            qty_received=line.qty,
            qty_on_hand=line.qty,
            unit_cost=line.unit_price,
            received_date=as_of,
            status="active",
        )
        db.add(batch)
        db.flush()
        db.add(
            InventoryTransaction(
                facility_id=po.facility_id,
                medicine_id=line.medicine_id,
                batch_id=batch.id,
                type="receipt",
                qty_delta=line.qty,
                ref_type="purchase_order",
                ref_id=po.id,
                created_by=user.id,
                note=f"Received PO #{po.id}",
            )
        )

    po.status = "received"
    write_audit_log(db, user_id=user.id, action="RECEIVE_PO", entity_type="purchase_order", entity_id=po.id)
    new_ver = bump_data_version(db)
    db.commit()
    engine_cache.invalidate()
    db.refresh(po)
    return po, new_ver
