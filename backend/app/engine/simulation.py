import copy
from dataclasses import dataclass
from datetime import timedelta
from typing import Dict, List, Optional, Tuple

from app.engine.domain import Scenario, Snapshot
from app.engine.pipeline import PipelineResult, run_pipeline


@dataclass
class PairDiff:
    facility_id: int
    medicine_id: int
    baseline_risk: str
    scenario_risk: str
    baseline_p50_days: Optional[float]
    scenario_p50_days: Optional[float]
    baseline_prob: float
    scenario_prob: float
    baseline_wastage_value: float
    scenario_wastage_value: float


@dataclass
class SimulationResult:
    baseline: PipelineResult
    scenario_run: PipelineResult
    changed_items: List[PairDiff]
    override_violations: List[str]


def run_simulation(
    snapshot: Snapshot,
    scenario: Scenario,
    baseline_result: Optional[PipelineResult] = None,
) -> SimulationResult:
    baseline = baseline_result or run_pipeline(snapshot)
    sim_snap = copy.deepcopy(snapshot)

    # 1. Vehicle unavailable
    for vid in scenario.vehicle_unavailable:
        if vid in sim_snap.vehicles:
            sim_snap.vehicles[vid].is_available = False

    # 2. Stock adjustments
    for adj in scenario.stock_adjustments:
        matching_batches = [
            b
            for b in sim_snap.batches
            if b.facility_id == adj.facility_id
            and b.medicine_id == adj.medicine_id
            and b.status == "active"
            and (adj.batch_id is None or b.id == adj.batch_id)
        ]
        matching_batches.sort(key=lambda b: (b.expiry_date, b.id))
        if not matching_batches:
            continue
        if adj.set_qty is not None:
            target = max(0, int(adj.set_qty))
            if adj.batch_id is not None:
                matching_batches[0].qty_on_hand = target
            else:
                # Set total across batches proportionally/sequentially
                rem = target
                for idx, b in enumerate(matching_batches):
                    if idx == len(matching_batches) - 1:
                        b.qty_on_hand = rem
                    else:
                        keep = min(b.qty_on_hand, rem)
                        b.qty_on_hand = keep
                        rem -= keep
        elif adj.delta_qty is not None:
            delta = int(adj.delta_qty)
            if delta >= 0:
                matching_batches[-1].qty_on_hand += delta
            else:
                to_remove = -delta
                for b in matching_batches:
                    take = min(b.qty_on_hand, to_remove)
                    b.qty_on_hand -= take
                    to_remove -= take
                    if to_remove <= 0:
                        break

    # 3. Supplier delays
    delay_map: Dict[Tuple[Optional[int], Optional[int]], int] = {}
    for sd in scenario.supplier_delays:
        key = (sd.supplier_id, sd.medicine_id)
        delay_map[key] = delay_map.get(key, 0) + int(sd.extra_days)

    # 4. Transfer overrides: validate explicitly against baseline proposals / constraints
    override_violations: List[str] = []
    if scenario.transfer_overrides:
        prop_by_key = {p.proposal_key: p for p in baseline.redistribution.proposals}
        for ov in scenario.transfer_overrides:
            matched_prop = prop_by_key.get(ov.proposal_key) if ov.proposal_key else None
            if matched_prop is None and ov.donor_facility_id and ov.receiver_facility_id and ov.medicine_id:
                for p in baseline.redistribution.proposals:
                    if (
                        p.donor_facility_id == ov.donor_facility_id
                        and p.receiver_facility_id == ov.receiver_facility_id
                        and p.medicine_id == ov.medicine_id
                    ):
                        matched_prop = p
                        break

            don_id = matched_prop.donor_facility_id if matched_prop else ov.donor_facility_id
            rec_id = matched_prop.receiver_facility_id if matched_prop else ov.receiver_facility_id
            med_id = matched_prop.medicine_id if matched_prop else ov.medicine_id
            if not (don_id and rec_id and med_id) or med_id not in sim_snap.medicines:
                override_violations.append("Transfer override references unknown proposal or entities.")
                continue

            med = sim_snap.medicines[med_id]
            if ov.qty <= 0 or ov.qty % med.transfer_multiple != 0:
                override_violations.append(
                    f"Override qty {ov.qty} for {med.name} must be a positive multiple of {med.transfer_multiple}."
                )
                continue

            # Check donor available stock
            don_usable = sum(
                b.qty_on_hand
                for b in sim_snap.batches
                if b.facility_id == don_id
                and b.medicine_id == med_id
                and b.status == "active"
                and b.expiry_date >= sim_snap.as_of_date + timedelta(days=1)
            )
            if ov.qty > don_usable:
                override_violations.append(
                    f"Override qty {ov.qty} exceeds donor usable stock ({don_usable}) for {med.name}."
                )

    scenario_run = run_pipeline(
        sim_snap,
        disable_auto_redistribution=scenario.disable_auto_redistribution,
        consumption_multipliers=scenario.consumption_multipliers,
        supplier_delay_map=delay_map,
        override_violations=override_violations,
    )

    changed: List[PairDiff] = []
    for pair, base_rk in baseline.baseline_risks.items():
        scen_rk = scenario_run.baseline_risks[pair]
        base_wastage = sum(
            e.wastage_value_p50 for e in baseline.baseline_expiry.get(pair, []) if e.expiry_class != "EXPIRED"
        )
        scen_wastage = sum(
            e.wastage_value_p50 for e in scenario_run.baseline_expiry.get(pair, []) if e.expiry_class != "EXPIRED"
        )
        t_changed = (
            (base_rk.p50_stockout_days is None) != (scen_rk.p50_stockout_days is None)
            or (
                base_rk.p50_stockout_days is not None
                and scen_rk.p50_stockout_days is not None
                and abs(base_rk.p50_stockout_days - scen_rk.p50_stockout_days) >= 0.2
            )
        )
        if (
            base_rk.risk_class != scen_rk.risk_class
            or t_changed
            or abs(base_rk.stockout_prob_in_lead - scen_rk.stockout_prob_in_lead) >= 0.01
            or abs(base_wastage - scen_wastage) >= 1.0
        ):
            changed.append(
                PairDiff(
                    facility_id=pair[0],
                    medicine_id=pair[1],
                    baseline_risk=base_rk.risk_class,
                    scenario_risk=scen_rk.risk_class,
                    baseline_p50_days=base_rk.p50_stockout_days,
                    scenario_p50_days=scen_rk.p50_stockout_days,
                    baseline_prob=base_rk.stockout_prob_in_lead,
                    scenario_prob=scen_rk.stockout_prob_in_lead,
                    baseline_wastage_value=round(base_wastage, 2),
                    scenario_wastage_value=round(scen_wastage, 2),
                )
            )

    changed.sort(key=lambda c: (-abs(c.scenario_prob - c.baseline_prob), c.facility_id, c.medicine_id))
    return SimulationResult(
        baseline=baseline,
        scenario_run=scenario_run,
        changed_items=changed,
        override_violations=override_violations,
    )
