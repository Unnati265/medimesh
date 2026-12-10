from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.deps import get_current_user
from app.models.master import Facility, Medicine, Supplier, SupplierMedicine, Vehicle
from app.models.user import User
from app.schemas.common import (
    FacilityOut,
    MedicineOut,
    MetaOut,
    SupplierMedicineOut,
    SupplierOut,
    VehicleOut,
)
from app.services.cache import engine_cache
from app.services.settings_service import get_as_of_date, get_data_version, get_engine_params

router = APIRouter(prefix="/api", tags=["reference"])


@router.get("/facilities", response_model=List[FacilityOut])
def list_facilities(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.query(Facility).order_by(Facility.id).all()


@router.get("/medicines", response_model=List[MedicineOut])
def list_medicines(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.query(Medicine).order_by(Medicine.id).all()
    return [
        MedicineOut(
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
        for m in rows
    ]


@router.get("/suppliers", response_model=List[SupplierOut])
def list_suppliers(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    suppliers = db.query(Supplier).order_by(Supplier.id).all()
    sm_rows = db.query(SupplierMedicine).all()
    by_supplier: dict[int, list[SupplierMedicineOut]] = {}
    for sm in sm_rows:
        by_supplier.setdefault(sm.supplier_id, []).append(
            SupplierMedicineOut(
                id=sm.id,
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
        )
    return [
        SupplierOut(
            id=s.id,
            name=s.name,
            is_emergency_capable=s.is_emergency_capable,
            emergency_lead_days=s.emergency_lead_days,
            emergency_price_premium_pct=s.emergency_price_premium_pct,
            medicines=by_supplier.get(s.id, []),
        )
        for s in suppliers
    ]


@router.get("/vehicles", response_model=List[VehicleOut])
def list_vehicles(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.query(Vehicle).order_by(Vehicle.id).all()
    return [
        VehicleOut(
            id=v.id,
            name=v.name,
            capacity_kg=v.capacity_kg,
            cold_chain=v.cold_chain,
            cost_per_km=float(v.cost_per_km),
            is_available=v.is_available,
            max_range_km=v.max_range_km,
        )
        for v in rows
    ]


@router.get("/meta", response_model=MetaOut)
def get_meta(db: Session = Depends(get_db)):
    cfg = get_settings()
    ai_mode = "gemini" if cfg.gemini_api_key.strip() else "template"
    return MetaOut(
        as_of_date=get_as_of_date(db),
        data_version=get_data_version(db),
        engine_params=get_engine_params(db),
        ai_mode=ai_mode,
        ai_model=cfg.gemini_model if ai_mode == "gemini" else "deterministic-template",
        last_recompute_at=engine_cache.get_computed_at(),
    )
