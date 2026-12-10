from typing import Dict, List, Tuple
from sqlalchemy.orm import Session

from app.engine.domain import (
    BatchRecord,
    CommittedTransferArrival,
    DailyPoint,
    EngineParams,
    FacilityInfo,
    MedicineInfo,
    OpenPORecord,
    Snapshot,
    SupplierInfo,
    SupplierMedicineInfo,
    VehicleInfo,
)
from app.models.inventory import Batch, ConsumptionDaily
from app.models.master import Facility, Medicine, Supplier, SupplierMedicine, Vehicle
from app.models.workflow import PurchaseOrder, TransferOrder
from app.services.settings_service import get_as_of_date, get_data_version, get_engine_params


def build_snapshot(db: Session) -> Snapshot:
    as_of = get_as_of_date(db)
    data_version = get_data_version(db)
    params = EngineParams.from_dict(get_engine_params(db))

    facilities: Dict[int, FacilityInfo] = {}
    for f in db.query(Facility).all():
        facilities[f.id] = FacilityInfo(
            id=f.id,
            code=f.code,
            name=f.name,
            tier=f.tier,
            district=f.district,
            latitude=f.latitude,
            longitude=f.longitude,
            storage_capacity_units=f.storage_capacity_units,
            cold_chain_capable=f.cold_chain_capable,
            operating_days_per_week=f.operating_days_per_week,
            is_active=f.is_active,
        )

    medicines: Dict[int, MedicineInfo] = {}
    for m in db.query(Medicine).all():
        medicines[m.id] = MedicineInfo(
            id=m.id,
            code=m.code,
            name=m.name,
            strength=m.strength,
            form=m.form,
            unit_label=m.unit_label,
            ved_class=m.ved_class,
            cold_chain_required=m.cold_chain_required,
            unit_cost=float(m.unit_cost),
            weight_per_unit_kg=m.weight_per_unit_kg,
            transfer_multiple=m.transfer_multiple,
            min_remaining_shelf_life_days=m.min_remaining_shelf_life_days,
            typical_shelf_life_days=m.typical_shelf_life_days,
        )

    suppliers: Dict[int, SupplierInfo] = {}
    for s in db.query(Supplier).all():
        suppliers[s.id] = SupplierInfo(
            id=s.id,
            name=s.name,
            is_emergency_capable=s.is_emergency_capable,
            emergency_lead_days=s.emergency_lead_days,
            emergency_price_premium_pct=s.emergency_price_premium_pct,
        )

    supplier_medicines: List[SupplierMedicineInfo] = [
        SupplierMedicineInfo(
            supplier_id=sm.supplier_id,
            medicine_id=sm.medicine_id,
            unit_price=float(sm.unit_price),
            lead_time_days=sm.lead_time_days,
            moq_units=sm.moq_units,
            pack_multiple=sm.pack_multiple,
            reliability=sm.reliability,
            accepts_returns=sm.accepts_returns,
            return_min_days_before_expiry=sm.return_min_days_before_expiry,
        )
        for sm in db.query(SupplierMedicine).all()
    ]

    vehicles: Dict[int, VehicleInfo] = {}
    for v in db.query(Vehicle).all():
        vehicles[v.id] = VehicleInfo(
            id=v.id,
            name=v.name,
            capacity_kg=v.capacity_kg,
            cold_chain=v.cold_chain,
            cost_per_km=float(v.cost_per_km),
            is_available=v.is_available,
            max_range_km=v.max_range_km,
        )

    batches: List[BatchRecord] = [
        BatchRecord(
            id=b.id,
            facility_id=b.facility_id,
            medicine_id=b.medicine_id,
            batch_no=b.batch_no,
            manufacture_date=b.manufacture_date,
            expiry_date=b.expiry_date,
            qty_received=b.qty_received,
            qty_on_hand=b.qty_on_hand,
            unit_cost=float(b.unit_cost),
            received_date=b.received_date,
            status=b.status,
        )
        for b in db.query(Batch).all()
    ]

    consumption: Dict[Tuple[int, int], List[DailyPoint]] = {}
    for c in db.query(ConsumptionDaily).order_by(ConsumptionDaily.date).all():
        consumption.setdefault((c.facility_id, c.medicine_id), []).append(
            DailyPoint(date=c.date, qty_dispensed=c.qty_dispensed)
        )

    committed_transfers: List[CommittedTransferArrival] = []
    committed_outgoing_by_batch: Dict[int, int] = {}
    committed_outgoing_by_pair: Dict[Tuple[int, int], int] = {}

    active_transfers = (
        db.query(TransferOrder)
        .filter(TransferOrder.status.in_(["approved", "in_transit"]))
        .all()
    )
    for tr in active_transfers:
        for line in tr.lines:
            committed_transfers.append(
                CommittedTransferArrival(
                    transfer_id=tr.id,
                    donor_facility_id=tr.donor_facility_id,
                    receiver_facility_id=tr.receiver_facility_id,
                    medicine_id=line.medicine_id,
                    batch_id=line.batch_id,
                    qty=line.qty,
                    expiry_date=line.expiry_date,
                    eta_days=tr.eta_days,
                    status=tr.status,
                )
            )
            # Only 'approved' hasn't decremented donor batches yet ('in_transit' already reduced donor on dispatch)
            if tr.status == "approved":
                committed_outgoing_by_batch[line.batch_id] = (
                    committed_outgoing_by_batch.get(line.batch_id, 0) + line.qty
                )
                pair = (tr.donor_facility_id, line.medicine_id)
                committed_outgoing_by_pair[pair] = committed_outgoing_by_pair.get(pair, 0) + line.qty

    open_pos: List[OpenPORecord] = []
    active_pos = (
        db.query(PurchaseOrder)
        .filter(PurchaseOrder.status.in_(["approved", "ordered"]))
        .all()
    )
    for po in active_pos:
        for line in po.lines:
            open_pos.append(
                OpenPORecord(
                    po_id=po.id,
                    facility_id=po.facility_id,
                    supplier_id=po.supplier_id,
                    medicine_id=line.medicine_id,
                    qty=line.qty,
                    unit_price=float(line.unit_price),
                    expected_date=line.expected_date,
                    status=po.status,
                    is_emergency=po.is_emergency,
                )
            )

    return Snapshot(
        as_of_date=as_of,
        data_version=data_version,
        params=params,
        facilities=facilities,
        medicines=medicines,
        suppliers=suppliers,
        supplier_medicines=supplier_medicines,
        vehicles=vehicles,
        batches=batches,
        consumption=consumption,
        committed_transfers=committed_transfers,
        open_pos=open_pos,
        committed_outgoing_by_batch=committed_outgoing_by_batch,
        committed_outgoing_by_pair=committed_outgoing_by_pair,
    )
