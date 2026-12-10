from dataclasses import dataclass
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from app.engine.domain import Snapshot
from app.engine.pipeline import PipelineResult
from app.engine.simulation import SimulationResult


@dataclass
class FactItem:
    id: str
    category: str
    label: str
    value: str
    numeric_values: List[float]
    dates: List[str]


@dataclass
class FactPack:
    subject_type: str  # alert | proposal | expiry | procurement | scenario | chat
    subject_key: str
    as_of_date: date
    facts: List[FactItem]
    affected_facilities: List[str]
    affected_medicines: List[str]
    driver_codes: List[str]
    raw_summary: Dict[str, Any]

    def to_dict_list(self) -> List[Dict[str, Any]]:
        return [
            {
                "id": f.id,
                "category": f.category,
                "label": f.label,
                "value": f.value,
            }
            for f in self.facts
        ]


def _fmt_days(val: Optional[float]) -> str:
    return ">60 days" if val is None else f"{val:.1f} days"


def build_alert_fact_pack(
    snap: Snapshot,
    res: PipelineResult,
    facility_id: int,
    medicine_id: int,
) -> FactPack:
    pair = (facility_id, medicine_id)
    fac = snap.facilities[facility_id]
    med = snap.medicines[medicine_id]
    rk = res.baseline_risks[pair]
    proj = res.baseline_projections[pair]
    fc = res.forecasts[pair]

    facts: List[FactItem] = [
        FactItem(
            id="F1",
            category="risk",
            label="Risk classification & score",
            value=f"{rk.risk_class} (score {rk.risk_score:.1f}/100) for {fac.name} - {med.name}",
            numeric_values=[rk.risk_score],
            dates=[],
        ),
        FactItem(
            id="F2",
            category="stock",
            label="Usable stock & on-hand",
            value=f"{proj.usable_stock_now} usable {med.unit_label}s ({proj.on_hand_total} on-hand, {proj.expired_quarantine_qty} expired/quarantined)",
            numeric_values=[float(proj.usable_stock_now), float(proj.on_hand_total), float(proj.expired_quarantine_qty)],
            dates=[],
        ),
        FactItem(
            id="F3",
            category="forecast",
            label="Predicted daily demand & trend",
            value=f"{fc.mean_demand:.2f} {med.unit_label}s/day, 14-day trend {fc.trend_pct * 100:+.1f}%, sigma {fc.sigma:.2f}",
            numeric_values=[round(fc.mean_demand, 2), round(fc.trend_pct * 100, 1), round(fc.sigma, 2)],
            dates=[],
        ),
        FactItem(
            id="F4",
            category="runway",
            label="Predicted stockout & lead time",
            value=(
                f"P50 stockout {_fmt_days(rk.p50_stockout_days)}, P90 stockout {_fmt_days(rk.p90_stockout_days)}, "
                f"effective resupply lead time {rk.lead_time_eff_days:.1f} days, "
                f"stockout probability {rk.stockout_prob_in_lead * 100:.1f}%"
            ),
            numeric_values=[
                v
                for v in [
                    round(rk.p50_stockout_days, 1) if rk.p50_stockout_days is not None else None,
                    round(rk.p90_stockout_days, 1) if rk.p90_stockout_days is not None else None,
                    round(rk.lead_time_eff_days, 1),
                    round(rk.stockout_prob_in_lead * 100, 1),
                ]
                if v is not None
            ],
            dates=[],
        ),
    ]

    idx = 5
    for d in rk.drivers:
        facts.append(
            FactItem(
                id=f"F{idx}",
                category="driver",
                label=d.code,
                value=f"{d.label}: measured {d.measured_value} (threshold {d.threshold})",
                numeric_values=[],
                dates=[],
            )
        )
        idx += 1

    matching_props = [
        p for p in res.redistribution.proposals if p.receiver_facility_id == facility_id and p.medicine_id == medicine_id
    ]
    for p in matching_props:
        don = snap.facilities[p.donor_facility_id]
        facts.append(
            FactItem(
                id=f"F{idx}",
                category="redistribution",
                label="Recommended transfer",
                value=(
                    f"Transfer {p.qty} {med.unit_label}s from {don.name} ({don.code}) via {p.vehicle_name} "
                    f"(ETA {p.eta_days:.2f} days, cost INR {p.transport_cost:.2f}); "
                    f"post-transfer risk drops from {p.receiver_before_risk} to {p.receiver_after_risk} "
                    f"and runway extends to {_fmt_days(p.receiver_after_p50)}"
                ),
                numeric_values=[
                    float(p.qty),
                    round(p.eta_days, 2),
                    round(p.transport_cost, 2),
                    round(p.receiver_after_p50, 1) if p.receiver_after_p50 is not None else 60.0,
                ],
                dates=[],
            )
        )
        idx += 1

    matching_unmatched = [
        u for u in res.redistribution.unmatched_shortages if u.facility_id == facility_id and u.medicine_id == medicine_id
    ]
    for u in matching_unmatched:
        reasons = "; ".join(f"{r.donor_code}: {r.reason}" for r in u.candidate_rejections[:3])
        facts.append(
            FactItem(
                id=f"F{idx}",
                category="unmatched",
                label="Unmatched shortage reason",
                value=f"Remaining uncovered need {u.remaining_need_qty} units. Blocking checks: {reasons or 'No donor stock'}",
                numeric_values=[float(u.remaining_need_qty)],
                dates=[],
            )
        )
        idx += 1

    matching_po = [p for p in res.procurement if p.facility_id == facility_id and p.medicine_id == medicine_id]
    for po in matching_po:
        facts.append(
            FactItem(
                id=f"F{idx}",
                category="procurement",
                label="Procurement recommendation",
                value=(
                    f"Order {po.recommended_qty} {med.unit_label}s from {po.supplier_name} "
                    f"(INR {po.total_cost:.2f}, urgency {po.urgency}, order by {po.order_by_date.isoformat()}, "
                    f"baseline was {po.baseline_qty} units)"
                ),
                numeric_values=[float(po.recommended_qty), round(po.total_cost, 2), float(po.baseline_qty)],
                dates=[po.order_by_date.isoformat()],
            )
        )
        idx += 1

    return FactPack(
        subject_type="alert",
        subject_key=f"{facility_id}:{medicine_id}",
        as_of_date=snap.as_of_date,
        facts=facts,
        affected_facilities=[fac.name],
        affected_medicines=[med.name],
        driver_codes=[d.code for d in rk.drivers],
        raw_summary={
            "facility": fac.name,
            "medicine": med.name,
            "risk_class": rk.risk_class,
            "p50_days": rk.p50_stockout_days,
            "p90_days": rk.p90_stockout_days,
            "lead_days": rk.lead_time_eff_days,
            "trend_pct": round(fc.trend_pct * 100, 1),
            "prob_pct": round(rk.stockout_prob_in_lead * 100, 1),
            "usable_stock": proj.usable_stock_now,
            "has_proposal": len(matching_props) > 0,
            "proposal_qty": matching_props[0].qty if matching_props else 0,
            "after_risk": matching_props[0].receiver_after_risk if matching_props else None,
        },
    )


def build_proposal_fact_pack(
    snap: Snapshot,
    res: PipelineResult,
    proposal_key: str,
) -> Optional[FactPack]:
    prop = next((p for p in res.redistribution.proposals if p.proposal_key == proposal_key), None)
    if prop is None:
        return None
    don = snap.facilities[prop.donor_facility_id]
    rec = snap.facilities[prop.receiver_facility_id]
    med = snap.medicines[prop.medicine_id]
    batch_list = ", ".join(f"{b.batch_no} ({b.qty} units exp {b.expiry_date.isoformat()})" for b in prop.batches)
    facts = [
        FactItem(
            id="F1",
            category="proposal",
            label="Transfer route & quantity",
            value=f"{don.name} ({don.code}) -> {rec.name} ({rec.code}): {prop.qty} {med.unit_label}s of {med.name}",
            numeric_values=[float(prop.qty)],
            dates=[],
        ),
        FactItem(
            id="F2",
            category="batches",
            label="Selected FEFO batches",
            value=f"Batches: {batch_list}",
            numeric_values=[float(b.qty) for b in prop.batches],
            dates=[b.expiry_date.isoformat() for b in prop.batches],
        ),
        FactItem(
            id="F3",
            category="transport",
            label="Logistics & cost",
            value=(
                f"Vehicle {prop.vehicle_name}, road distance {prop.distance_km:.1f} km, "
                f"transit {prop.transit_hours:.1f} h, ETA {prop.eta_days:.2f} days, transport cost INR {prop.transport_cost:.2f}"
            ),
            numeric_values=[round(prop.distance_km, 1), round(prop.transit_hours, 1), round(prop.eta_days, 2), round(prop.transport_cost, 2)],
            dates=[],
        ),
        FactItem(
            id="F4",
            category="impact",
            label="Verified before/after impact",
            value=(
                f"Receiver risk {prop.receiver_before_risk} -> {prop.receiver_after_risk}, "
                f"P50 runway {_fmt_days(prop.receiver_before_p50)} -> {_fmt_days(prop.receiver_after_p50)}, "
                f"donor stays {prop.donor_after_risk} (P={prop.donor_after_prob * 100:.1f}%), "
                f"expiry wastage avoided {prop.wastage_avoided_units:.1f} units (INR {prop.wastage_avoided_value:.2f})"
            ),
            numeric_values=[
                round(prop.donor_after_prob * 100, 1),
                round(prop.wastage_avoided_units, 1),
                round(prop.wastage_avoided_value, 2),
            ],
            dates=[],
        ),
    ]
    return FactPack(
        subject_type="proposal",
        subject_key=proposal_key,
        as_of_date=snap.as_of_date,
        facts=facts,
        affected_facilities=[don.name, rec.name],
        affected_medicines=[med.name],
        driver_codes=[],
        raw_summary={
            "donor": don.name,
            "receiver": rec.name,
            "medicine": med.name,
            "qty": prop.qty,
            "eta_days": prop.eta_days,
            "cost": prop.transport_cost,
            "before_risk": prop.receiver_before_risk,
            "after_risk": prop.receiver_after_risk,
            "wastage_avoided_value": prop.wastage_avoided_value,
        },
    )


def build_expiry_fact_pack(
    snap: Snapshot,
    res: PipelineResult,
    facility_id: int,
    medicine_id: int,
) -> FactPack:
    pair = (facility_id, medicine_id)
    fac = snap.facilities[facility_id]
    med = snap.medicines[medicine_id]
    items = res.baseline_expiry.get(pair, [])
    facts: List[FactItem] = []
    for idx, e in enumerate(items, start=1):
        facts.append(
            FactItem(
                id=f"F{idx}",
                category="expiry",
                label=f"Batch {e.batch_no} ({e.expiry_class})",
                value=(
                    f"{e.qty_on_hand} {med.unit_label}s, expires {e.expiry_date.isoformat()} ({e.days_to_expiry} days), "
                    f"P50 wastage {e.wastage_qty_p50:.1f} units (INR {e.wastage_value_p50:.2f}), "
                    f"action {e.recommended_action}: {e.action_detail}"
                ),
                numeric_values=[float(e.qty_on_hand), float(e.days_to_expiry), round(e.wastage_qty_p50, 1), round(e.wastage_value_p50, 2)],
                dates=[e.expiry_date.isoformat()],
            )
        )
    if not facts:
        facts.append(
            FactItem(
                id="F1",
                category="expiry",
                label="No active batches",
                value=f"No active stock batches found for {med.name} at {fac.name}.",
                numeric_values=[],
                dates=[],
            )
        )
    return FactPack(
        subject_type="expiry",
        subject_key=f"{facility_id}:{medicine_id}",
        as_of_date=snap.as_of_date,
        facts=facts,
        affected_facilities=[fac.name],
        affected_medicines=[med.name],
        driver_codes=[],
        raw_summary={"facility": fac.name, "medicine": med.name, "batch_count": len(items)},
    )


def build_procurement_fact_pack(
    snap: Snapshot,
    res: PipelineResult,
    facility_id: int,
    medicine_id: int,
) -> Optional[FactPack]:
    rec = next((r for r in res.procurement if r.facility_id == facility_id and r.medicine_id == medicine_id), None)
    if rec is None:
        return None
    fac = snap.facilities[facility_id]
    med = snap.medicines[medicine_id]
    facts = [
        FactItem(
            id="F1",
            category="procurement",
            label="Order recommendation",
            value=(
                f"{fac.name} should order {rec.recommended_qty} {med.unit_label}s of {med.name} "
                f"from {rec.supplier_name} for INR {rec.total_cost:.2f} (urgency {rec.urgency}, "
                f"order by {rec.order_by_date.isoformat()}, effective lead {rec.effective_lead_days:.1f} days)"
            ),
            numeric_values=[float(rec.recommended_qty), round(rec.total_cost, 2), round(rec.effective_lead_days, 1)],
            dates=[rec.order_by_date.isoformat()],
        ),
        FactItem(
            id="F2",
            category="procurement_delta",
            label="Redistribution savings",
            value=(
                f"Baseline recommendation was {rec.baseline_qty} units (INR {rec.baseline_cost:.2f}, {rec.baseline_urgency}); "
                f"redistribution avoided {rec.qty_avoided_by_redistribution} units (INR {rec.cost_avoided_by_redistribution:.2f})"
            ),
            numeric_values=[
                float(rec.baseline_qty),
                round(rec.baseline_cost, 2),
                float(rec.qty_avoided_by_redistribution),
                round(rec.cost_avoided_by_redistribution, 2),
            ],
            dates=[],
        ),
    ]
    return FactPack(
        subject_type="procurement",
        subject_key=f"{facility_id}:{medicine_id}",
        as_of_date=snap.as_of_date,
        facts=facts,
        affected_facilities=[fac.name],
        affected_medicines=[med.name],
        driver_codes=rec.reason_codes,
        raw_summary={
            "facility": fac.name,
            "medicine": med.name,
            "qty": rec.recommended_qty,
            "baseline_qty": rec.baseline_qty,
            "avoided_cost": rec.cost_avoided_by_redistribution,
            "urgency": rec.urgency,
        },
    )


def build_scenario_fact_pack(
    snap: Snapshot,
    sim: SimulationResult,
) -> FactPack:
    bk = sim.baseline.kpis
    sk = sim.scenario_run.kpis
    facts: List[FactItem] = [
        FactItem(
            id="F1",
            category="scenario_kpis",
            label="Network risk shift",
            value=(
                f"Pairs at risk (CRITICAL+HIGH): {bk.pairs_at_risk} -> {sk.pairs_at_risk}; "
                f"CRITICAL {bk.critical_count} -> {sk.critical_count}, HIGH {bk.high_count} -> {sk.high_count}"
            ),
            numeric_values=[
                float(bk.pairs_at_risk),
                float(sk.pairs_at_risk),
                float(bk.critical_count),
                float(sk.critical_count),
                float(bk.high_count),
                float(sk.high_count),
            ],
            dates=[],
        ),
        FactItem(
            id="F2",
            category="scenario_service",
            label="Service level & wastage shift",
            value=(
                f"14-day baseline service level {bk.service_level_before_pct:.1f}% -> {sk.service_level_before_pct:.1f}%; "
                f"after-redistribution service level {bk.service_level_after_pct:.1f}% -> {sk.service_level_after_pct:.1f}%; "
                f"proposals {bk.proposals_count} -> {sk.proposals_count}, unmatched {bk.unmatched_shortages_count} -> {sk.unmatched_shortages_count}"
            ),
            numeric_values=[
                bk.service_level_before_pct,
                sk.service_level_before_pct,
                bk.service_level_after_pct,
                sk.service_level_after_pct,
                float(bk.proposals_count),
                float(sk.proposals_count),
            ],
            dates=[],
        ),
    ]
    affected_facs: List[str] = []
    affected_meds: List[str] = []
    idx = 3
    for diff in sim.changed_items[:6]:
        fn = snap.facilities[diff.facility_id].name
        mn = snap.medicines[diff.medicine_id].name
        if fn not in affected_facs:
            affected_facs.append(fn)
        if mn not in affected_meds:
            affected_meds.append(mn)
        facts.append(
            FactItem(
                id=f"F{idx}",
                category="scenario_diff",
                label=f"{fn} - {mn}",
                value=(
                    f"Risk {diff.baseline_risk} -> {diff.scenario_risk}; "
                    f"P50 runway {_fmt_days(diff.baseline_p50_days)} -> {_fmt_days(diff.scenario_p50_days)}; "
                    f"stockout prob {diff.baseline_prob * 100:.1f}% -> {diff.scenario_prob * 100:.1f}%"
                ),
                numeric_values=[
                    round(diff.baseline_prob * 100, 1),
                    round(diff.scenario_prob * 100, 1),
                ],
                dates=[],
            )
        )
        idx += 1

    if sim.override_violations:
        facts.append(
            FactItem(
                id=f"F{idx}",
                category="violations",
                label="Transfer override constraint violations",
                value="; ".join(sim.override_violations),
                numeric_values=[],
                dates=[],
            )
        )

    return FactPack(
        subject_type="scenario",
        subject_key="whatif",
        as_of_date=snap.as_of_date,
        facts=facts,
        affected_facilities=affected_facs,
        affected_medicines=affected_meds,
        driver_codes=[],
        raw_summary={
            "pairs_before": bk.pairs_at_risk,
            "pairs_after": sk.pairs_at_risk,
            "changed_count": len(sim.changed_items),
            "unmatched_before": bk.unmatched_shortages_count,
            "unmatched_after": sk.unmatched_shortages_count,
        },
    )


def build_chat_fact_pack(
    snap: Snapshot,
    res: PipelineResult,
    question: str,
) -> FactPack:
    q = question.lower()
    matched_facs = [
        f
        for f in snap.facilities.values()
        if f.code.lower() in q or any(tok in q for tok in f.name.lower().replace("(simulated)", "").split() if len(tok) >= 4)
    ]
    matched_meds = [
        m
        for m in snap.medicines.values()
        if m.code.lower() in q or any(tok in q for tok in m.name.lower().replace("(simulated)", "").split() if len(tok) >= 4)
    ]

    k = res.kpis
    facts: List[FactItem] = [
        FactItem(
            id="F1",
            category="network_kpis",
            label="Network overview",
            value=(
                f"As of {snap.as_of_date.isoformat()}: {k.critical_count} CRITICAL and {k.high_count} HIGH risks "
                f"({k.pairs_at_risk} pairs at risk across {k.total_pairs} pairs); "
                f"wastage at risk INR {k.wastage_at_risk_value_before:.2f}, "
                f"redistributable surplus INR {k.surplus_redistributable_value:.2f}, "
                f"{k.proposals_count} transfer proposals, {k.unmatched_shortages_count} unmatched shortages, "
                f"service level {k.service_level_before_pct:.1f}% -> {k.service_level_after_pct:.1f}%, "
                f"procurement avoided INR {k.procurement_cost_avoided:.2f}"
            ),
            numeric_values=[
                float(k.critical_count),
                float(k.high_count),
                float(k.pairs_at_risk),
                round(k.wastage_at_risk_value_before, 2),
                round(k.surplus_redistributable_value, 2),
                float(k.proposals_count),
                float(k.unmatched_shortages_count),
                k.service_level_before_pct,
                k.service_level_after_pct,
                round(k.procurement_cost_avoided, 2),
            ],
            dates=[snap.as_of_date.isoformat()],
        )
    ]

    idx = 2
    # Include top risks
    top_risks = sorted(res.baseline_risks.values(), key=lambda r: (-r.risk_score, r.facility_id, r.medicine_id))[:5]
    for rk in top_risks:
        fn = snap.facilities[rk.facility_id].name
        mn = snap.medicines[rk.medicine_id].name
        facts.append(
            FactItem(
                id=f"F{idx}",
                category="top_risk",
                label=f"{fn} - {mn}",
                value=(
                    f"{rk.risk_class} (score {rk.risk_score:.1f}), P50 runway {_fmt_days(rk.p50_stockout_days)}, "
                    f"lead time {rk.lead_time_eff_days:.1f} days, stockout prob {rk.stockout_prob_in_lead * 100:.1f}%"
                ),
                numeric_values=[
                    rk.risk_score,
                    round(rk.lead_time_eff_days, 1),
                    round(rk.stockout_prob_in_lead * 100, 1),
                ],
                dates=[],
            )
        )
        idx += 1

    # Add entity-specific alert facts if matched
    affected_facs: List[str] = []
    affected_meds: List[str] = []
    if matched_facs and matched_meds:
        for fac in matched_facs[:2]:
            for med in matched_meds[:2]:
                if (fac.id, med.id) in res.baseline_risks:
                    sub_fp = build_alert_fact_pack(snap, res, fac.id, med.id)
                    for sf in sub_fp.facts:
                        facts.append(
                            FactItem(
                                id=f"F{idx}",
                                category=sf.category,
                                label=f"{fac.code}/{med.code}: {sf.label}",
                                value=sf.value,
                                numeric_values=sf.numeric_values,
                                dates=sf.dates,
                            )
                        )
                        idx += 1
                    affected_facs.append(fac.name)
                    affected_meds.append(med.name)
    elif matched_facs:
        for fac in matched_facs[:2]:
            affected_facs.append(fac.name)
            fac_risks = sorted(
                [r for r in res.baseline_risks.values() if r.facility_id == fac.id],
                key=lambda r: -r.risk_score,
            )[:3]
            for rk in fac_risks:
                mn = snap.medicines[rk.medicine_id].name
                facts.append(
                    FactItem(
                        id=f"F{idx}",
                        category="facility_risk",
                        label=f"{fac.code} - {mn}",
                        value=f"{rk.risk_class}, runway {_fmt_days(rk.p50_stockout_days)}, score {rk.risk_score:.1f}",
                        numeric_values=[rk.risk_score],
                        dates=[],
                    )
                )
                idx += 1
    elif matched_meds:
        for med in matched_meds[:2]:
            affected_meds.append(med.name)
            med_props = [p for p in res.redistribution.proposals if p.medicine_id == med.id]
            for p in med_props[:3]:
                don = snap.facilities[p.donor_facility_id]
                rec = snap.facilities[p.receiver_facility_id]
                facts.append(
                    FactItem(
                        id=f"F{idx}",
                        category="proposal",
                        label=f"{med.code} transfer",
                        value=f"{don.code} -> {rec.code}: {p.qty} units, ETA {p.eta_days:.2f}d, cost INR {p.transport_cost:.2f}",
                        numeric_values=[float(p.qty), round(p.eta_days, 2), round(p.transport_cost, 2)],
                        dates=[],
                    )
                )
                idx += 1

    return FactPack(
        subject_type="chat",
        subject_key="network-chat",
        as_of_date=snap.as_of_date,
        facts=facts,
        affected_facilities=affected_facs,
        affected_medicines=affected_meds,
        driver_codes=[],
        raw_summary={"kpis": k.__dict__, "matched_facilities": affected_facs, "matched_medicines": affected_meds},
    )
