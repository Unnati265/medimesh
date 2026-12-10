from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user
from app.engine.risk import RISK_RANK
from app.models.user import User
from app.models.workflow import TransferOrder
from app.schemas.intel import (
    ActionFeedItem,
    BacktestSeriesOut,
    ConsolidatedSupplierOut,
    ExpiryBatchRowOut,
    ExpiryBucketSummary,
    ExpiryResponse,
    HeatmapCellOut,
    HeatmapFacilityOut,
    HeatmapMedicineOut,
    HeatmapResponse,
    ModelQualityResponse,
    NetworkEdgeOut,
    NetworkNodeOut,
    NetworkResponse,
    PairDetailResponse,
    ProcurementResponse,
    RedistributionResponse,
    RisksResponse,
    SummaryResponse,
    SurplusResponse,
    SurplusRowOut,
)
from app.services.cache import engine_cache
from app.services.intel_serializer import (
    serialize_expiry_item,
    serialize_kpis,
    serialize_procurement_rec,
    serialize_proposal,
    serialize_risk_row,
    serialize_unmatched,
)

router = APIRouter(prefix="/api/intel", tags=["intelligence"])


@router.get("/summary", response_model=SummaryResponse)
def get_intel_summary(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    snap, res = engine_cache.get_or_compute(db)
    sorted_pairs = sorted(
        res.baseline_risks.values(),
        key=lambda r: (-RISK_RANK[r.risk_class], -r.risk_score, r.facility_id, r.medicine_id),
    )
    top_risks = [serialize_risk_row(snap, res, r.facility_id, r.medicine_id) for r in sorted_pairs[:8]]

    actions: List[ActionFeedItem] = []
    for p in res.redistribution.proposals[:4]:
        don = snap.facilities[p.donor_facility_id]
        rec = snap.facilities[p.receiver_facility_id]
        med = snap.medicines[p.medicine_id]
        actions.append(
            ActionFeedItem(
                action_type="transfer",
                priority="HIGH" if p.receiver_before_risk in ("CRITICAL", "HIGH") else "MEDIUM",
                title=f"Transfer {p.qty} {med.unit_label}s {med.name.replace(' (simulated)', '')}",
                subtitle=f"{don.code} -> {rec.code} | ETA {p.eta_days:.2f}d | {p.receiver_before_risk} -> {p.receiver_after_risk}",
                facility_id=p.receiver_facility_id,
                medicine_id=p.medicine_id,
                ref_key=p.proposal_key,
                link="/redistribution",
            )
        )
    for po in res.procurement[:4]:
        if po.urgency in ("ORDER_NOW", "EMERGENCY_BRIDGE"):
            fac = snap.facilities[po.facility_id]
            med = snap.medicines[po.medicine_id]
            actions.append(
                ActionFeedItem(
                    action_type="order",
                    priority="CRITICAL" if po.urgency == "EMERGENCY_BRIDGE" else "HIGH",
                    title=f"Procure {po.recommended_qty} {med.unit_label}s at {fac.code}",
                    subtitle=f"{med.name.replace(' (simulated)', '')} via {po.supplier_name.replace(' (simulated)', '')}",
                    facility_id=po.facility_id,
                    medicine_id=po.medicine_id,
                    ref_key=po.recommendation_key,
                    link="/procurement",
                )
            )
    for items in res.baseline_expiry.values():
        for e in items:
            if e.expiry_class == "EXPIRED":
                fac = snap.facilities[e.facility_id]
                med = snap.medicines[e.medicine_id]
                actions.append(
                    ActionFeedItem(
                        action_type="expiry",
                        priority="HIGH",
                        title=f"Write off expired {e.batch_no} at {fac.code}",
                        subtitle=f"{e.qty_on_hand} {med.unit_label}s of {med.name.replace(' (simulated)', '')}",
                        facility_id=e.facility_id,
                        medicine_id=e.medicine_id,
                        ref_key=str(e.batch_id),
                        link="/expiry",
                    )
                )

    return SummaryResponse(
        as_of_date=snap.as_of_date,
        data_version=snap.data_version,
        kpis=serialize_kpis(res.kpis),
        top_risks=top_risks,
        actions_today=actions[:10],
    )


@router.get("/risks", response_model=RisksResponse)
def get_risks(
    risk_class: Optional[str] = Query(default=None, pattern="^(CRITICAL|HIGH|MEDIUM|LOW)$"),
    facility_id: Optional[int] = Query(default=None, ge=1),
    medicine_id: Optional[int] = Query(default=None, ge=1),
    ved: Optional[str] = Query(default=None, pattern="^(V|E|D)$"),
    sort_by: str = Query(default="risk_score", pattern="^(risk_score|p50_stockout_days|stockout_prob)$"),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    snap, res = engine_cache.get_or_compute(db)
    items = []
    for (fid, mid), rk in res.baseline_risks.items():
        if risk_class and rk.risk_class != risk_class:
            continue
        if facility_id and fid != facility_id:
            continue
        if medicine_id and mid != medicine_id:
            continue
        if ved and snap.medicines[mid].ved_class != ved:
            continue
        items.append(serialize_risk_row(snap, res, fid, mid))

    if sort_by == "risk_score":
        items.sort(key=lambda x: (-RISK_RANK[x.risk_class], -x.risk_score, x.facility_id, x.medicine_id))
    elif sort_by == "p50_stockout_days":
        items.sort(key=lambda x: (x.p50_stockout_days if x.p50_stockout_days is not None else 999.0, -x.risk_score))
    elif sort_by == "stockout_prob":
        items.sort(key=lambda x: (-x.stockout_prob_in_lead, -x.risk_score))

    return RisksResponse(as_of_date=snap.as_of_date, data_version=snap.data_version, items=items)


@router.get("/risks/{facility_id}/{medicine_id}", response_model=PairDetailResponse)
def get_risk_detail(
    facility_id: int,
    medicine_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.routers.inventory import get_inventory_detail

    return get_inventory_detail(facility_id, medicine_id, user, db)


@router.get("/heatmap", response_model=HeatmapResponse)
def get_heatmap(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    snap, res = engine_cache.get_or_compute(db)
    facs = [
        HeatmapFacilityOut(id=f.id, code=f.code, name=f.name, tier=f.tier)
        for f in sorted(snap.facilities.values(), key=lambda x: x.id)
        if f.is_active
    ]
    meds = [
        HeatmapMedicineOut(id=m.id, code=m.code, name=m.name, ved_class=m.ved_class)
        for m in sorted(snap.medicines.values(), key=lambda x: x.id)
    ]
    cells = [
        HeatmapCellOut(
            facility_id=fid,
            medicine_id=mid,
            risk_class=rk.risk_class,
            risk_score=rk.risk_score,
            is_overstock=rk.is_overstock,
            p50_stockout_days=round(rk.p50_stockout_days, 1) if rk.p50_stockout_days is not None else None,
            usable_stock=res.baseline_projections[(fid, mid)].usable_stock_now,
        )
        for (fid, mid), rk in sorted(res.baseline_risks.items())
    ]
    return HeatmapResponse(
        as_of_date=snap.as_of_date,
        data_version=snap.data_version,
        facilities=facs,
        medicines=meds,
        cells=cells,
    )


@router.get("/expiry", response_model=ExpiryResponse)
def get_expiry_intel(
    facility_id: Optional[int] = Query(default=None, ge=1),
    expiry_class: Optional[str] = Query(default=None, pattern="^(EXPIRED|RED|AMBER|WATCH|GREEN)$"),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    snap, res = engine_cache.get_or_compute(db)
    all_rows: List[ExpiryBatchRowOut] = []
    for (fid, _mid), items in res.baseline_expiry.items():
        if facility_id and fid != facility_id:
            continue
        for e in items:
            if expiry_class and e.expiry_class != expiry_class:
                continue
            all_rows.append(serialize_expiry_item(snap, e))

    order_map = {"EXPIRED": 0, "RED": 1, "AMBER": 2, "WATCH": 3, "GREEN": 4}
    all_rows.sort(key=lambda x: (order_map.get(x.expiry_class, 9), x.days_to_expiry, -x.wastage_value_p50))

    # Build timeline buckets from unfiltered baseline_expiry (or facility-filtered)
    scoped_items = [
        e
        for (fid, _mid), items in res.baseline_expiry.items()
        if not facility_id or fid == facility_id
        for e in items
    ]
    buckets_def = [
        ("expired", "Expired (< 1 day)", lambda e: e.days_to_expiry < 1),
        ("le_30", "1 – 30 days", lambda e: 1 <= e.days_to_expiry <= 30),
        ("le_60", "31 – 60 days", lambda e: 31 <= e.days_to_expiry <= 60),
        ("le_90", "61 – 90 days", lambda e: 61 <= e.days_to_expiry <= 90),
    ]
    buckets: List[ExpiryBucketSummary] = []
    for b_key, label, pred in buckets_def:
        matches = [e for e in scoped_items if pred(e)]
        buckets.append(
            ExpiryBucketSummary(
                bucket=b_key,
                label=label,
                batch_count=len(matches),
                total_units=sum(e.qty_on_hand for e in matches),
                wastage_units_p50=round(sum(e.wastage_qty_p50 for e in matches), 1),
                wastage_value_p50=round(sum(e.wastage_value_p50 for e in matches), 2),
            )
        )

    return ExpiryResponse(
        as_of_date=snap.as_of_date,
        data_version=snap.data_version,
        total_wastage_value_before=res.kpis.wastage_at_risk_value_before,
        total_wastage_value_after=res.kpis.wastage_at_risk_value_after,
        expired_quarantine_value=res.kpis.expired_quarantine_value,
        buckets=buckets,
        items=all_rows,
    )


@router.get("/surplus", response_model=SurplusResponse)
def get_surplus(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    snap, res = engine_cache.get_or_compute(db)
    items = []
    for (fid, mid), sr in res.surpluses.items():
        if sr.transferable_surplus_qty <= 0:
            continue
        fac = snap.facilities[fid]
        med = snap.medicines[mid]
        items.append(
            SurplusRowOut(
                facility_id=fid,
                facility_code=fac.code,
                facility_name=fac.name,
                medicine_id=mid,
                medicine_code=med.code,
                medicine_name=med.name,
                usable_stock_now=sr.usable_stock_now,
                retention_target=round(sr.retention_target, 1),
                safety_stock=round(sr.safety_stock, 1),
                transferable_surplus_qty=sr.transferable_surplus_qty,
                transferable_value=round(sr.transferable_value, 2),
            )
        )
    items.sort(key=lambda x: -x.transferable_value)
    return SurplusResponse(as_of_date=snap.as_of_date, data_version=snap.data_version, items=items)


@router.get("/redistribution", response_model=RedistributionResponse)
def get_redistribution(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    snap, res = engine_cache.get_or_compute(db)
    return RedistributionResponse(
        as_of_date=snap.as_of_date,
        data_version=snap.data_version,
        proposals=[serialize_proposal(snap, p) for p in res.redistribution.proposals],
        unmatched_shortages=[serialize_unmatched(snap, u) for u in res.redistribution.unmatched_shortages],
    )


@router.get("/procurement", response_model=ProcurementResponse)
def get_procurement(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    snap, res = engine_cache.get_or_compute(db)
    recs = [serialize_procurement_rec(snap, r) for r in res.procurement]

    by_sup_map: Dict[int, ConsolidatedSupplierOut] = {}
    for r in recs:
        if r.supplier_id not in by_sup_map:
            by_sup_map[r.supplier_id] = ConsolidatedSupplierOut(
                supplier_id=r.supplier_id,
                supplier_name=r.supplier_name,
                line_count=0,
                total_units=0,
                total_cost=0.0,
                total_cost_avoided=0.0,
                emergency_lines=0,
            )
        entry = by_sup_map[r.supplier_id]
        entry.line_count += 1
        entry.total_units += r.recommended_qty
        entry.total_cost = round(entry.total_cost + r.total_cost, 2)
        entry.total_cost_avoided = round(entry.total_cost_avoided + r.cost_avoided_by_redistribution, 2)
        if r.is_emergency:
            entry.emergency_lines += 1

    return ProcurementResponse(
        as_of_date=snap.as_of_date,
        data_version=snap.data_version,
        total_cost_avoided=res.kpis.procurement_cost_avoided,
        recommendations=recs,
        by_supplier=sorted(by_sup_map.values(), key=lambda s: -s.total_cost),
    )


@router.get("/network", response_model=NetworkResponse)
def get_network(
    medicine_id: Optional[int] = Query(default=None, ge=1),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    snap, res = engine_cache.get_or_compute(db)
    rank_to_name = {v: k for k, v in RISK_RANK.items()}

    nodes: List[NetworkNodeOut] = []
    for fid, fac in sorted(snap.facilities.items()):
        if not fac.is_active:
            continue
        fac_risks = [
            rk
            for (f_id, m_id), rk in res.baseline_risks.items()
            if f_id == fid and (medicine_id is None or m_id == medicine_id)
        ]
        worst_rank = max((RISK_RANK[r.risk_class] for r in fac_risks), default=1)
        crit_cnt = sum(1 for r in fac_risks if r.risk_class == "CRITICAL")
        high_cnt = sum(1 for r in fac_risks if r.risk_class == "HIGH")
        wastage_val = sum(
            e.wastage_value_p50
            for (f_id, m_id), items in res.baseline_expiry.items()
            if f_id == fid and (medicine_id is None or m_id == medicine_id)
            for e in items
            if e.expiry_class != "EXPIRED"
        )
        nodes.append(
            NetworkNodeOut(
                id=fac.id,
                code=fac.code,
                name=fac.name,
                tier=fac.tier,
                latitude=fac.latitude,
                longitude=fac.longitude,
                cold_chain_capable=fac.cold_chain_capable,
                worst_risk=rank_to_name[worst_rank],
                critical_count=crit_cnt,
                high_count=high_cnt,
                wastage_value=round(wastage_val, 2),
            )
        )

    edges: List[NetworkEdgeOut] = []
    for p in res.redistribution.proposals:
        if medicine_id and p.medicine_id != medicine_id:
            continue
        med = snap.medicines[p.medicine_id]
        edges.append(
            NetworkEdgeOut(
                id=f"prop-{p.proposal_key}",
                edge_type="proposed",
                status="proposed",
                donor_facility_id=p.donor_facility_id,
                receiver_facility_id=p.receiver_facility_id,
                medicine_id=p.medicine_id,
                medicine_name=med.name,
                qty=p.qty,
                eta_days=p.eta_days,
                cold_chain=med.cold_chain_required,
            )
        )

    committed = (
        db.query(TransferOrder)
        .filter(TransferOrder.status.in_(["requested", "approved", "in_transit"]))
        .all()
    )
    for tr in committed:
        for line in tr.lines:
            if medicine_id and line.medicine_id != medicine_id:
                continue
            med = snap.medicines[line.medicine_id]
            edges.append(
                NetworkEdgeOut(
                    id=f"tr-{tr.id}-{line.id}",
                    edge_type="committed",
                    status=tr.status,
                    donor_facility_id=tr.donor_facility_id,
                    receiver_facility_id=tr.receiver_facility_id,
                    medicine_id=line.medicine_id,
                    medicine_name=med.name,
                    qty=line.qty,
                    eta_days=tr.eta_days,
                    cold_chain=med.cold_chain_required,
                )
            )

    return NetworkResponse(as_of_date=snap.as_of_date, data_version=snap.data_version, nodes=nodes, edges=edges)


@router.get("/model-quality", response_model=ModelQualityResponse)
def get_model_quality(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    snap, res = engine_cache.get_or_compute(db)
    series: List[BacktestSeriesOut] = []
    wins = 0
    for (fid, mid), fc in sorted(res.forecasts.items()):
        if not fc.backtest.eligible or fc.backtest.model_wape is None or fc.backtest.naive_wape is None:
            continue
        fac = snap.facilities[fid]
        med = snap.medicines[mid]
        beats = fc.backtest.model_wape <= fc.backtest.naive_wape
        if beats:
            wins += 1
        series.append(
            BacktestSeriesOut(
                facility_id=fid,
                facility_code=fac.code,
                facility_name=fac.name,
                medicine_id=mid,
                medicine_code=med.code,
                medicine_name=med.name,
                mean_demand=round(fc.mean_demand, 2),
                confidence=fc.confidence,
                model_wape=round(fc.backtest.model_wape, 4),
                naive_wape=round(fc.backtest.naive_wape, 4),
                beats_naive=beats,
            )
        )
    series.sort(key=lambda s: s.model_wape)
    return ModelQualityResponse(
        as_of_date=snap.as_of_date,
        data_version=snap.data_version,
        aggregate_model_wape=res.kpis.aggregate_model_wape,
        aggregate_naive_wape=res.kpis.aggregate_naive_wape,
        eligible_series_count=len(series),
        model_wins_count=wins,
        series=series,
    )
