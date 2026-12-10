import csv
from datetime import date
import io
from typing import Dict, List
from sqlalchemy.orm import Session

from app.deps import assert_facility_write_access
from app.models.inventory import Batch, ConsumptionDaily, InventoryTransaction
from app.models.master import Facility, Medicine
from app.models.user import User
from app.schemas.inventory import ImportResultOut, ImportRowError
from app.services.audit_service import write_audit_log
from app.services.cache import engine_cache
from app.services.settings_service import bump_data_version, get_as_of_date, get_data_version


def import_consumption_csv(db: Session, csv_text: str, user: User) -> ImportResultOut:
    reader = csv.DictReader(io.StringIO(csv_text))
    required = {"facility_code", "medicine_code", "date", "qty_dispensed"}
    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
        return ImportResultOut(
            status="rejected",
            total_rows=0,
            imported_rows=0,
            data_version=get_data_version(db),
            errors=[
                ImportRowError(
                    row_number=1,
                    field="header",
                    message=f"CSV must contain columns: {', '.join(sorted(required))}",
                )
            ],
        )

    fac_map: Dict[str, Facility] = {f.code: f for f in db.query(Facility).all()}
    med_map: Dict[str, Medicine] = {m.code: m for m in db.query(Medicine).all()}
    errors: List[ImportRowError] = []
    parsed_rows = []
    total_rows = 0

    for idx, row in enumerate(reader, start=2):
        total_rows += 1
        fc = (row.get("facility_code") or "").strip()
        mc = (row.get("medicine_code") or "").strip()
        dt_str = (row.get("date") or "").strip()
        qty_str = (row.get("qty_dispensed") or "").strip()

        if fc not in fac_map:
            errors.append(ImportRowError(row_number=idx, field="facility_code", message=f"Unknown facility '{fc}'"))
            continue
        fac = fac_map[fc]
        if user.role == "pharmacist" and user.facility_id != fac.id:
            errors.append(
                ImportRowError(
                    row_number=idx,
                    field="facility_code",
                    message=f"Pharmacist cannot import for facility '{fc}'",
                )
            )
            continue
        if mc not in med_map:
            errors.append(ImportRowError(row_number=idx, field="medicine_code", message=f"Unknown medicine '{mc}'"))
            continue
        try:
            d_val = date.fromisoformat(dt_str)
        except ValueError:
            errors.append(ImportRowError(row_number=idx, field="date", message=f"Invalid ISO date '{dt_str}'"))
            continue
        try:
            qty = int(qty_str)
            if qty < 0 or qty > 100000:
                raise ValueError()
        except ValueError:
            errors.append(
                ImportRowError(row_number=idx, field="qty_dispensed", message=f"Invalid non-negative integer '{qty_str}'")
            )
            continue

        parsed_rows.append((fac, med_map[mc], d_val, qty))

    if errors or total_rows == 0:
        if total_rows == 0 and not errors:
            errors.append(ImportRowError(row_number=1, field="file", message="CSV contains no data rows"))
        return ImportResultOut(
            status="rejected",
            total_rows=total_rows,
            imported_rows=0,
            data_version=get_data_version(db),
            errors=errors,
        )

    for fac, med, d_val, qty in parsed_rows:
        assert_facility_write_access(user, fac.id)
        existing = (
            db.query(ConsumptionDaily)
            .filter(
                ConsumptionDaily.facility_id == fac.id,
                ConsumptionDaily.medicine_id == med.id,
                ConsumptionDaily.date == d_val,
            )
            .first()
        )
        if existing:
            existing.qty_dispensed = qty
        else:
            db.add(
                ConsumptionDaily(
                    facility_id=fac.id,
                    medicine_id=med.id,
                    date=d_val,
                    qty_dispensed=qty,
                )
            )

    write_audit_log(
        db,
        user_id=user.id,
        action="IMPORT_CONSUMPTION_CSV",
        entity_type="consumption_daily",
        detail={"rows": len(parsed_rows)},
    )
    new_ver = bump_data_version(db)
    db.commit()
    engine_cache.invalidate()
    return ImportResultOut(
        status="imported",
        total_rows=total_rows,
        imported_rows=len(parsed_rows),
        data_version=new_ver,
        errors=[],
    )


def import_inventory_csv(db: Session, csv_text: str, user: User) -> ImportResultOut:
    reader = csv.DictReader(io.StringIO(csv_text))
    required = {"facility_code", "medicine_code", "batch_no", "manufacture_date", "expiry_date", "qty"}
    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
        return ImportResultOut(
            status="rejected",
            total_rows=0,
            imported_rows=0,
            data_version=get_data_version(db),
            errors=[
                ImportRowError(
                    row_number=1,
                    field="header",
                    message=f"CSV must contain columns: {', '.join(sorted(required))}",
                )
            ],
        )

    fac_map: Dict[str, Facility] = {f.code: f for f in db.query(Facility).all()}
    med_map: Dict[str, Medicine] = {m.code: m for m in db.query(Medicine).all()}
    as_of = get_as_of_date(db)
    errors: List[ImportRowError] = []
    parsed_rows = []
    total_rows = 0

    for idx, row in enumerate(reader, start=2):
        total_rows += 1
        fc = (row.get("facility_code") or "").strip()
        mc = (row.get("medicine_code") or "").strip()
        batch_no = (row.get("batch_no") or "").strip()
        mfg_str = (row.get("manufacture_date") or "").strip()
        exp_str = (row.get("expiry_date") or "").strip()
        qty_str = (row.get("qty") or "").strip()

        if fc not in fac_map:
            errors.append(ImportRowError(row_number=idx, field="facility_code", message=f"Unknown facility '{fc}'"))
            continue
        fac = fac_map[fc]
        if user.role == "pharmacist" and user.facility_id != fac.id:
            errors.append(
                ImportRowError(row_number=idx, field="facility_code", message=f"Pharmacist cannot import for '{fc}'")
            )
            continue
        if mc not in med_map:
            errors.append(ImportRowError(row_number=idx, field="medicine_code", message=f"Unknown medicine '{mc}'"))
            continue
        if not batch_no:
            errors.append(ImportRowError(row_number=idx, field="batch_no", message="batch_no is required"))
            continue
        try:
            mfg_d = date.fromisoformat(mfg_str)
        except ValueError:
            errors.append(ImportRowError(row_number=idx, field="manufacture_date", message=f"Invalid date '{mfg_str}'"))
            continue
        try:
            exp_d = date.fromisoformat(exp_str)
        except ValueError:
            errors.append(ImportRowError(row_number=idx, field="expiry_date", message=f"Invalid date '{exp_str}'"))
            continue
        if exp_d <= mfg_d:
            errors.append(
                ImportRowError(row_number=idx, field="expiry_date", message="expiry_date must be after manufacture_date")
            )
            continue
        try:
            qty = int(qty_str)
            if qty <= 0 or qty > 100000:
                raise ValueError()
        except ValueError:
            errors.append(ImportRowError(row_number=idx, field="qty", message=f"Invalid positive integer '{qty_str}'"))
            continue

        parsed_rows.append((fac, med_map[mc], batch_no, mfg_d, exp_d, qty))

    if errors or total_rows == 0:
        if total_rows == 0 and not errors:
            errors.append(ImportRowError(row_number=1, field="file", message="CSV contains no data rows"))
        return ImportResultOut(
            status="rejected",
            total_rows=total_rows,
            imported_rows=0,
            data_version=get_data_version(db),
            errors=errors,
        )

    for fac, med, batch_no, mfg_d, exp_d, qty in parsed_rows:
        assert_facility_write_access(user, fac.id)
        existing = (
            db.query(Batch)
            .filter(
                Batch.facility_id == fac.id,
                Batch.medicine_id == med.id,
                Batch.batch_no == batch_no,
            )
            .first()
        )
        if existing:
            existing.qty_received += qty
            existing.qty_on_hand += qty
            existing.expiry_date = exp_d
            existing.status = "active"
            batch_obj = existing
        else:
            batch_obj = Batch(
                facility_id=fac.id,
                medicine_id=med.id,
                batch_no=batch_no,
                manufacture_date=mfg_d,
                expiry_date=exp_d,
                qty_received=qty,
                qty_on_hand=qty,
                unit_cost=med.unit_cost,
                received_date=as_of,
                status="active",
            )
            db.add(batch_obj)
            db.flush()

        db.add(
            InventoryTransaction(
                facility_id=fac.id,
                medicine_id=med.id,
                batch_id=batch_obj.id,
                type="receipt",
                qty_delta=qty,
                ref_type="csv_import",
                ref_id=batch_obj.id,
                created_by=user.id,
                note=f"CSV batch import {batch_no}",
            )
        )

    write_audit_log(
        db,
        user_id=user.id,
        action="IMPORT_INVENTORY_CSV",
        entity_type="batches",
        detail={"rows": len(parsed_rows)},
    )
    new_ver = bump_data_version(db)
    db.commit()
    engine_cache.invalidate()
    return ImportResultOut(
        status="imported",
        total_rows=total_rows,
        imported_rows=len(parsed_rows),
        data_version=new_ver,
        errors=[],
    )
