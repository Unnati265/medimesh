from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.engine.domain import MedicineInfo
from app.engine.forecast import ForecastResult
from app.engine.projection import PairProjection


RISK_RANK = {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}


def clamp(val: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, val))


@dataclass
class RiskDriver:
    code: str
    label: str
    measured_value: str
    threshold: str
    severity: str  # critical | warning | info


@dataclass
class RiskAssessment:
    facility_id: int
    medicine_id: int
    risk_class: str  # CRITICAL | HIGH | MEDIUM | LOW
    is_overstock: bool
    risk_score: float
    p50_stockout_days: Optional[float]
    p90_stockout_days: Optional[float]
    p10_stockout_days: Optional[float]
    lead_time_eff_days: float
    stockout_prob_in_lead: float
    approx_cover_days: Optional[float]
    drivers: List[RiskDriver] = field(default_factory=list)


def assess_risk(
    facility_id: int,
    medicine: MedicineInfo,
    forecast: ForecastResult,
    projection: PairProjection,
    total_wastage_qty: float,
    po_delayed: bool = False,
    horizon_days: int = 60,
) -> RiskAssessment:
    t50 = projection.p50.stockout_time_days
    t90 = projection.p90.stockout_time_days
    t10 = projection.p10.stockout_time_days
    e = projection.lead_time_eff_days

    t50_cmp = t50 if t50 is not None else float(horizon_days + 100)
    t90_cmp = t90 if t90 is not None else float(horizon_days + 100)

    if t50_cmp <= 3.0 or (t50_cmp < e and medicine.ved_class == "V" and t50_cmp <= 7.0):
        risk_class = "CRITICAL"
    elif t50_cmp <= 7.0 or t50_cmp < e or t90_cmp <= 5.0:
        risk_class = "HIGH"
    elif t50_cmp <= 14.0 or t90_cmp <= 10.0:
        risk_class = "MEDIUM"
    else:
        risk_class = "LOW"

    if not forecast.sufficient_data and RISK_RANK[risk_class] > RISK_RANK["MEDIUM"]:
        risk_class = "MEDIUM"

    approx_cover: Optional[float] = None
    if t50 is not None:
        approx_cover = t50
    elif forecast.mean_demand > 1e-6:
        approx_cover = projection.usable_stock_now / forecast.mean_demand
    elif projection.usable_stock_now > 0:
        approx_cover = 999.0
    else:
        approx_cover = 0.0

    is_overstock = (approx_cover is not None and approx_cover > 90.0) or (total_wastage_qty > 0.0)

    urgency = clamp(1.0 - (t50 / 21.0), 0.0, 1.0) if t50 is not None else 0.0
    prob = clamp(projection.stockout_prob_in_lead, 0.0, 1.0)
    crit_map: Dict[str, float] = {"V": 1.0, "E": 0.6, "D": 0.3}
    criticality = crit_map.get(medicine.ved_class, 0.3)
    trend = clamp(forecast.trend_pct / 0.5, 0.0, 1.0)
    risk_score = round(100.0 * clamp(0.45 * urgency + 0.25 * prob + 0.20 * criticality + 0.10 * trend, 0.0, 1.0), 1)

    drivers: List[RiskDriver] = []
    if t50 is not None and t50 < e:
        drivers.append(
            RiskDriver(
                code="LOW_COVER",
                label="Runway shorter than replenishment lead time",
                measured_value=f"{t50:.1f} d",
                threshold=f"< {e:.1f} d",
                severity="critical" if t50 <= 3.0 else "warning",
            )
        )
    if forecast.trend_pct > 0.10:
        drivers.append(
            RiskDriver(
                code="DEMAND_RISING",
                label="14-day demand trend accelerating",
                measured_value=f"+{forecast.trend_pct * 100:.1f}%",
                threshold="> +10.0%",
                severity="warning",
            )
        )
    if e >= 7.0 and (t50 is not None and t50 <= 21.0):
        drivers.append(
            RiskDriver(
                code="LONG_LEAD_TIME",
                label="Supplier lead time exposes short runway",
                measured_value=f"{e:.1f} d",
                threshold=">= 7.0 d",
                severity="info",
            )
        )
    if projection.open_po_qty == 0 and (t50 is not None and t50 <= 21.0):
        drivers.append(
            RiskDriver(
                code="NO_OPEN_PO",
                label="No open or approved purchase order in pipeline",
                measured_value="0 units",
                threshold="> 0 units",
                severity="warning",
            )
        )
    if po_delayed:
        drivers.append(
            RiskDriver(
                code="PO_DELAYED",
                label="Scheduled replenishment delayed under scenario",
                measured_value="Delayed",
                threshold="On-time",
                severity="warning",
            )
        )
    if forecast.mean_demand > 1e-6 and (forecast.sigma / forecast.mean_demand) > 0.5:
        drivers.append(
            RiskDriver(
                code="HIGH_VARIABILITY",
                label="Dispensing volatility increases safety buffer need",
                measured_value=f"CV {(forecast.sigma / forecast.mean_demand):.2f}",
                threshold="> 0.50",
                severity="info",
            )
        )
    if projection.expired_quarantine_qty > 0 or total_wastage_qty > 0:
        drivers.append(
            RiskDriver(
                code="EXPIRY_ERODING_USABLE_STOCK",
                label="Expired or expiring batches reduce usable runway",
                measured_value=f"{int(projection.expired_quarantine_qty + round(total_wastage_qty))} units",
                threshold="> 0 units",
                severity="warning",
            )
        )
    if not forecast.sufficient_data:
        drivers.append(
            RiskDriver(
                code="LOW_DATA_CONFIDENCE",
                label="Fewer than 28 days of active dispensing history",
                measured_value=f"{len(forecast.history_dates)} d",
                threshold=">= 28 d",
                severity="info",
            )
        )

    return RiskAssessment(
        facility_id=facility_id,
        medicine_id=medicine.id,
        risk_class=risk_class,
        is_overstock=is_overstock,
        risk_score=risk_score,
        p50_stockout_days=t50,
        p90_stockout_days=t90,
        p10_stockout_days=t10,
        lead_time_eff_days=e,
        stockout_prob_in_lead=prob,
        approx_cover_days=approx_cover,
        drivers=drivers,
    )
