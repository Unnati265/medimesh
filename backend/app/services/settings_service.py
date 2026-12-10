from datetime import date, datetime, timedelta, timezone
import json
from typing import Any, Dict
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.audit import Setting

try:
    IST = ZoneInfo("Asia/Kolkata")
except ZoneInfoNotFoundError:
    IST = timezone(timedelta(hours=5, minutes=30))

DEFAULT_ENGINE_PARAMS: Dict[str, Any] = {
    "horizon_days": 60,
    "review_period_days": 7,
    "service_z_v": 1.65,
    "service_z_e": 1.28,
    "service_z_d": 1.04,
    "handling_hours": 12.0,
    "road_factor": 1.35,
    "avg_truck_speed_kmh": 35.0,
    "max_transfer_distance_km": 150.0,
    "eta_safety_margin_days": 0.25,
    "min_receiver_shelf_life_buffer_days": 7,
    "procurement_cycle_days": 14,
    "weight_urgency": 0.45,
    "weight_expiry": 0.25,
    "weight_cost": 0.15,
    "weight_speed": 0.15,
    "min_forecast_days": 28,
}


def default_as_of_date() -> date:
    env_date = get_settings().demo_as_of_date.strip()
    if env_date:
        return date.fromisoformat(env_date)
    return datetime.now(IST).date()


def ensure_default_settings(db: Session) -> None:
    if not db.get(Setting, "as_of_date"):
        db.add(Setting(key="as_of_date", value_json=json.dumps(default_as_of_date().isoformat())))
    if not db.get(Setting, "data_version"):
        db.add(Setting(key="data_version", value_json=json.dumps(1)))
    if not db.get(Setting, "engine_params"):
        db.add(Setting(key="engine_params", value_json=json.dumps(DEFAULT_ENGINE_PARAMS)))
    db.flush()


def get_as_of_date(db: Session) -> date:
    row = db.get(Setting, "as_of_date")
    if row:
        return date.fromisoformat(json.loads(row.value_json))
    return default_as_of_date()


def get_data_version(db: Session) -> int:
    row = db.get(Setting, "data_version")
    if row:
        return int(json.loads(row.value_json))
    return 1


def get_engine_params(db: Session) -> Dict[str, Any]:
    row = db.get(Setting, "engine_params")
    if row:
        merged = dict(DEFAULT_ENGINE_PARAMS)
        merged.update(json.loads(row.value_json))
        return merged
    return dict(DEFAULT_ENGINE_PARAMS)


def bump_data_version(db: Session) -> int:
    row = db.get(Setting, "data_version")
    if not row:
        new_val = 2
        db.add(Setting(key="data_version", value_json=json.dumps(new_val)))
        return new_val
    new_val = int(json.loads(row.value_json)) + 1
    row.value_json = json.dumps(new_val)
    db.flush()
    return new_val
