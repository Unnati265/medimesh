from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import require_roles
from app.engine.domain import (
    ConsumptionMultiplierItem,
    Scenario,
    StockAdjustmentItem,
    SupplierDelayItem,
    TransferOverrideItem,
)
from app.engine.simulation import run_simulation
from app.models.user import User
from app.schemas.simulate import ChangedItemOut, ScenarioRequest, SimulationResponse
from app.services.cache import engine_cache
from app.services.intel_serializer import (
    serialize_kpis,
    serialize_projection_points,
    serialize_proposal,
    serialize_unmatched,
)

router = APIRouter(prefix="/api/simulate", tags=["simulation"])


def to_domain_scenario(req: ScenarioRequest) -> Scenario:
    return Scenario(
        stock_adjustments=[
            StockAdjustmentItem(
                facility_id=x.facility_id,
                medicine_id=x.medicine_id,
                batch_id=x.batch_id,
                delta_qty=x.delta_qty,
                set_qty=x.set_qty,
            )
            for x in req.stock_adjustments
        ],
        consumption_multipliers=[
            ConsumptionMultiplierItem(
                multiplier=x.multiplier,
                facility_id=x.facility_id,
                medicine_id=x.medicine_id,
                start_day=x.start_day,
                duration_days=x.duration_days,
            )
            for x in req.consumption_multipliers
        ],
        supplier_delays=[
            SupplierDelayItem(
                extra_days=x.extra_days,
                supplier_id=x.supplier_id,
                medicine_id=x.medicine_id,
            )
            for x in req.supplier_delays
        ],
        transfer_overrides=[
            TransferOverrideItem(
                qty=x.qty,
                proposal_key=x.proposal_key,
                donor_facility_id=x.donor_facility_id,
                receiver_facility_id=x.receiver_facility_id,
                medicine_id=x.medicine_id,
            )
            for x in req.transfer_overrides
        ],
        vehicle_unavailable=list(req.vehicle_unavailable),
        disable_auto_redistribution=req.disable_auto_redistribution,
    )


@router.post("", response_model=SimulationResponse)
def simulate_scenario(
    body: ScenarioRequest,
    _user: User = Depends(require_roles("network_admin", "approver", "pharmacist")),
    db: Session = Depends(get_db),
):
    snap, base_res = engine_cache.get_or_compute(db)
    sim = run_simulation(snap, to_domain_scenario(body), baseline_result=base_res)

    changed_out = [
        ChangedItemOut(
            facility_id=c.facility_id,
            facility_code=snap.facilities[c.facility_id].code,
            facility_name=snap.facilities[c.facility_id].name,
            medicine_id=c.medicine_id,
            medicine_code=snap.medicines[c.medicine_id].code,
            medicine_name=snap.medicines[c.medicine_id].name,
            baseline_risk=c.baseline_risk,
            scenario_risk=c.scenario_risk,
            baseline_p50_days=round(c.baseline_p50_days, 2) if c.baseline_p50_days is not None else None,
            scenario_p50_days=round(c.scenario_p50_days, 2) if c.scenario_p50_days is not None else None,
            baseline_prob=round(c.baseline_prob, 4),
            scenario_prob=round(c.scenario_prob, 4),
            baseline_wastage_value=c.baseline_wastage_value,
            scenario_wastage_value=c.scenario_wastage_value,
        )
        for c in sim.changed_items
    ]

    focus_base = []
    focus_scen = []
    if body.focus_facility_id and body.focus_medicine_id:
        pair = (body.focus_facility_id, body.focus_medicine_id)
        if pair in sim.baseline.baseline_projections:
            focus_base = serialize_projection_points(sim.baseline.baseline_projections[pair])
            focus_scen = serialize_projection_points(sim.scenario_run.baseline_projections[pair])
    elif sim.changed_items:
        first = sim.changed_items[0]
        pair = (first.facility_id, first.medicine_id)
        focus_base = serialize_projection_points(sim.baseline.baseline_projections[pair])
        focus_scen = serialize_projection_points(sim.scenario_run.baseline_projections[pair])

    return SimulationResponse(
        simulation_only=True,
        baseline_kpis=serialize_kpis(sim.baseline.kpis),
        scenario_kpis=serialize_kpis(sim.scenario_run.kpis),
        changed_items=changed_out,
        scenario_proposals=[serialize_proposal(snap, p) for p in sim.scenario_run.redistribution.proposals],
        scenario_unmatched=[serialize_unmatched(snap, u) for u in sim.scenario_run.redistribution.unmatched_shortages],
        override_violations=sim.override_violations,
        focus_baseline_projection=focus_base,
        focus_scenario_projection=focus_scen,
    )
