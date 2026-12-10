from datetime import date, timedelta
import json
import numpy as np
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.inventory import Batch, ConsumptionDaily, InventoryTransaction
from app.models.master import Facility, Medicine, Supplier, SupplierMedicine, Vehicle
from app.models.user import User
from app.security import hash_password
from app.seed.hero_scenarios import get_hero_batch_overrides, get_hero_rate_override
from app.seed.reference_data import FACILITIES, MEDICINES, SUPPLIERS, TIER_MULTIPLIER, VEHICLES
from app.services.audit_service import write_audit_log
from app.services.settings_service import DEFAULT_ENGINE_PARAMS, default_as_of_date
from app.models.audit import Setting


def _negbin_sample(rng: np.random.Generator, mean: float, dispersion: float = 4.0) -> int:
    if mean <= 0.0:
        return 0
    # Negative binomial parameterized by (r=dispersion, p=r/(r+mean))
    p = dispersion / (dispersion + mean)
    return int(rng.negative_binomial(dispersion, p))


def seed_database(db: Session, as_of_override: date | None = None, drop_existing: bool = True) -> dict:
    if drop_existing:
        # Delete in FK-safe order
        for table in (
            "audit_log",
            "transfer_lines",
            "transfer_orders",
            "purchase_order_lines",
            "purchase_orders",
            "inventory_transactions",
            "consumption_daily",
            "batches",
            "supplier_medicines",
            "vehicles",
            "suppliers",
            "medicines",
            "users",
            "facilities",
            "settings",
        ):
            db.execute(text(f"DELETE FROM {table}"))
        db.flush()

    as_of = as_of_override or default_as_of_date()
    rng = np.random.Generator(np.random.PCG64(42))

    # Settings
    db.merge(Setting(key="as_of_date", value_json=json.dumps(as_of.isoformat())))
    db.merge(Setting(key="data_version", value_json=json.dumps(1)))
    db.merge(Setting(key="engine_params", value_json=json.dumps(DEFAULT_ENGINE_PARAMS)))

    # Facilities
    fac_by_code: dict[str, Facility] = {}
    for f_data in FACILITIES:
        fac = Facility(**f_data, is_active=True)
        db.add(fac)
        db.flush()
        fac_by_code[fac.code] = fac

    # Users (demo roles)
    admin_user = User(
        username="admin",
        password_hash=hash_password("admin123"),
        full_name="Dr. Kavitha Rao (District Drug Controller)",
        role="network_admin",
        facility_id=None,
    )
    approver_user = User(
        username="approver",
        password_hash=hash_password("approver123"),
        full_name="Suresh Nair (Regional Approver)",
        role="approver",
        facility_id=None,
    )
    pharma_a = User(
        username="pharmacist_a",
        password_hash=hash_password("pharma123"),
        full_name="Meera Kulkarni (Hunsur CHC Pharmacist)",
        role="pharmacist",
        facility_id=fac_by_code["F-A"].id,
    )
    pharma_b = User(
        username="pharmacist_b",
        password_hash=hash_password("pharma123"),
        full_name="Raghavendra Shetty (Mysuru DH Pharmacist)",
        role="pharmacist",
        facility_id=fac_by_code["F-B"].id,
    )
    db.add_all([admin_user, approver_user, pharma_a, pharma_b])
    db.flush()

    # Suppliers
    sup_by_name: dict[str, Supplier] = {}
    for s_data in SUPPLIERS:
        sup = Supplier(**s_data)
        db.add(sup)
        db.flush()
        sup_by_name[sup.name] = sup
    cms = sup_by_name["Central Medical Stores (simulated)"]
    rdm = sup_by_name["Regional Distributor Mysuru (simulated)"]
    ccb = sup_by_name["Cold Chain Biologics (simulated)"]

    # Vehicles
    for v_data in VEHICLES:
        db.add(Vehicle(**v_data))

    # Medicines & SupplierMedicines
    med_by_code: dict[str, Medicine] = {}
    med_base_rate: dict[str, float] = {}
    for m_data in MEDICINES:
        base_rate = m_data["base_daily_rate"]
        fields = {k: v for k, v in m_data.items() if k != "base_daily_rate"}
        med = Medicine(**fields)
        db.add(med)
        db.flush()
        med_by_code[med.code] = med
        med_base_rate[med.code] = base_rate

        if med.cold_chain_required:
            # Cold-chain items use Cold Chain Biologics
            lead_d = 7 if med.code == "MED-02" else 5
            db.add(
                SupplierMedicine(
                    supplier_id=ccb.id,
                    medicine_id=med.id,
                    unit_price=med.unit_cost,
                    lead_time_days=lead_d,
                    moq_units=10,
                    pack_multiple=5,
                    reliability=0.92,
                    accepts_returns=False,
                    return_min_days_before_expiry=60,
                )
            )
        else:
            # Primary Central Medical Stores (7d)
            accepts_ret = med.code in ("MED-07", "MED-15")
            db.add(
                SupplierMedicine(
                    supplier_id=cms.id,
                    medicine_id=med.id,
                    unit_price=med.unit_cost,
                    lead_time_days=7,
                    moq_units=10,
                    pack_multiple=5,
                    reliability=0.90,
                    accepts_returns=accepts_ret,
                    return_min_days_before_expiry=60,
                )
            )
            # Secondary Regional Distributor Mysuru (4d, +8%) for non-Amoxicillin/Metformin items
            # Keeping MED-01/MED-03 on CMS (7d) keeps baseline E = 7d cleanly for hero cases
            if med.code not in ("MED-01", "MED-03"):
                db.add(
                    SupplierMedicine(
                        supplier_id=rdm.id,
                        medicine_id=med.id,
                        unit_price=round(med.unit_cost * 1.08, 2),
                        lead_time_days=4,
                        moq_units=10,
                        pack_multiple=5,
                        reliability=0.85,
                        accepts_returns=False,
                        return_min_days_before_expiry=60,
                    )
                )

    db.flush()

    # Consumption history: 150 days before as_of_date
    weekday_mult = [1.18, 1.15, 1.02, 1.00, 0.98, 0.92, 0.75]  # Mon..Sun
    consumption_rows: list[ConsumptionDaily] = []
    pair_emp_mean: dict[tuple[str, str], float] = {}

    for fac_code, fac in fac_by_code.items():
        tier_mult = TIER_MULTIPLIER[fac.tier]
        for med_code, med in med_by_code.items():
            # Sparse <28 day series at F-F Ondansetron (MED-13)
            is_short_series = fac_code == "F-F" and med_code == "MED-13"
            history_days = 18 if is_short_series else 150

            hero_rate = get_hero_rate_override(fac_code, med_code)
            base_rate = hero_rate if hero_rate is not None else (med_base_rate[med_code] * tier_mult)

            # Skip cold-chain items? No, keep minimal/zero or normal dispensing; non-cold-chain facilities still track
            # If facility is not cold-chain capable and med requires cold chain, zero consumption & zero stock
            if med.cold_chain_required and not fac.cold_chain_capable:
                base_rate = 0.0

            series_vals = []
            for offset in range(history_days - 1, -1, -1):
                day_date = as_of - timedelta(days=offset)
                dow = day_date.weekday()
                rate = base_rate * (weekday_mult[dow] if base_rate >= 5.0 else 1.0)

                # Hero Amoxicillin at F-A: steady ~1.12/day earlier, +25% seasonal rise in last 14 days
                # so 14d trend_pct > +10% while overall mean ~1.25/day
                if fac_code == "F-A" and med_code == "MED-01":
                    if offset < 14:
                        rate = 1.48
                    elif offset < 28:
                        rate = 1.15
                    else:
                        rate = 1.22

                # Deterministic-style realistic count via negative binomial
                if rate <= 0.0:
                    qty = 0
                elif (fac_code, med_code) in {
                    ("F-A", "MED-01"),
                    ("F-B", "MED-01"),
                    ("F-C", "MED-01"),
                    ("F-A", "MED-02"),
                    ("F-B", "MED-02"),
                    ("F-C", "MED-02"),
                    ("F-A", "MED-03"),
                    ("F-B", "MED-03"),
                    ("F-C", "MED-03"),
                    ("F-F", "MED-08"),
                    ("F-B", "MED-08"),
                    ("F-D", "MED-04"),
                    ("F-E", "MED-04"),
                    ("F-E", "MED-07"),
                    ("F-D", "MED-09"),
                }:
                    # Tighter dispersion on hero series so averages stay reliably inside acceptance bands
                    qty = int(rng.poisson(rate))
                else:
                    qty = _negbin_sample(rng, rate, dispersion=5.0)
                    # Occasional outlier day (~2% chance)
                    if rng.random() < 0.02 and rate > 0.5:
                        qty = int(qty * 3 + 2)
                    # Occasional zero day at small PHC facilities
                    if fac.tier == "PHC" and rng.random() < 0.15:
                        qty = 0

                series_vals.append(qty)
                consumption_rows.append(
                    ConsumptionDaily(
                        facility_id=fac.id,
                        medicine_id=med.id,
                        date=day_date,
                        qty_dispensed=qty,
                    )
                )

            pair_emp_mean[(fac_code, med_code)] = float(np.mean(series_vals[-30:])) if series_vals else 0.0

    db.bulk_save_objects(consumption_rows)
    db.flush()

    # Batches
    hero_batches = get_hero_batch_overrides(as_of)
    batches_to_add: list[Batch] = []
    batch_counter = 1

    for fac_code, fac in fac_by_code.items():
        for med_code, med in med_by_code.items():
            if med.cold_chain_required and not fac.cold_chain_capable:
                continue

            if (fac_code, med_code) in hero_batches:
                for bdef in hero_batches[(fac_code, med_code)]:
                    batches_to_add.append(
                        Batch(
                            facility_id=fac.id,
                            medicine_id=med.id,
                            batch_no=bdef["batch_no"],
                            manufacture_date=bdef["manufacture_date"],
                            expiry_date=bdef["expiry_date"],
                            qty_received=bdef["qty_received"],
                            qty_on_hand=bdef["qty_on_hand"],
                            unit_cost=med.unit_cost,
                            received_date=bdef["received_date"],
                            status="active",
                        )
                    )
                continue

            # Regular realistic batches: 22 to 45 days of cover, mostly 4-24 months out
            emp_mean = max(0.3, pair_emp_mean[(fac_code, med_code)])
            cover_days = float(rng.integers(22, 46))
            total_qty = max(10, int(round(emp_mean * cover_days)))
            # Split into 1 or 2 batches
            if total_qty >= 40 and rng.random() < 0.5:
                q1 = total_qty // 2
                q2 = total_qty - q1
                exp1 = as_of + timedelta(days=int(rng.integers(120, 300)))
                exp2 = as_of + timedelta(days=int(rng.integers(320, 620)))
                for idx, (q, exp_d) in enumerate(((q1, exp1), (q2, exp2)), start=1):
                    rec_d = as_of - timedelta(days=int(rng.integers(10, 45)))
                    mfg_d = exp_d - timedelta(days=med.typical_shelf_life_days)
                    if mfg_d >= rec_d:
                        mfg_d = rec_d - timedelta(days=30)
                    batches_to_add.append(
                        Batch(
                            facility_id=fac.id,
                            medicine_id=med.id,
                            batch_no=f"{med.code.replace('-', '')}-{fac.code.replace('-', '')}-{batch_counter}-{idx}",
                            manufacture_date=mfg_d,
                            expiry_date=exp_d,
                            qty_received=q + 15,
                            qty_on_hand=q,
                            unit_cost=med.unit_cost,
                            received_date=rec_d,
                            status="active",
                        )
                    )
            else:
                exp_d = as_of + timedelta(days=int(rng.integers(150, 540)))
                rec_d = as_of - timedelta(days=int(rng.integers(10, 45)))
                mfg_d = exp_d - timedelta(days=med.typical_shelf_life_days)
                if mfg_d >= rec_d:
                    mfg_d = rec_d - timedelta(days=30)
                batches_to_add.append(
                    Batch(
                        facility_id=fac.id,
                        medicine_id=med.id,
                        batch_no=f"{med.code.replace('-', '')}-{fac.code.replace('-', '')}-{batch_counter}",
                        manufacture_date=mfg_d,
                        expiry_date=exp_d,
                        qty_received=total_qty + 15,
                        qty_on_hand=total_qty,
                        unit_cost=med.unit_cost,
                        received_date=rec_d,
                        status="active",
                    )
                )
            batch_counter += 1

    db.add_all(batches_to_add)
    db.flush()

    # Initial receipt ledger transactions
    txs = [
        InventoryTransaction(
            facility_id=b.facility_id,
            medicine_id=b.medicine_id,
            batch_id=b.id,
            type="receipt",
            qty_delta=b.qty_received,
            ref_type="seed",
            ref_id=b.id,
            created_by=admin_user.id,
            note=f"Initial seeded batch {b.batch_no}",
        )
        for b in batches_to_add
    ]
    db.bulk_save_objects(txs)

    write_audit_log(
        db,
        user_id=admin_user.id,
        action="SEED_DATABASE",
        entity_type="system",
        detail={"as_of_date": as_of.isoformat(), "batches": len(batches_to_add), "consumption": len(consumption_rows)},
    )
    db.commit()

    return {
        "as_of_date": as_of.isoformat(),
        "facilities": len(fac_by_code),
        "medicines": len(med_by_code),
        "batches": len(batches_to_add),
        "consumption_rows": len(consumption_rows),
    }


def seed_if_empty(db: Session) -> bool:
    if db.query(Facility).count() == 0:
        seed_database(db, drop_existing=False)
        return True
    return False
