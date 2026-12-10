from app.ai.provider import AIExplanation
from app.engine.facts import FactPack


def render_template_explanation(fact_pack: FactPack, question: str = "") -> AIExplanation:
    fact_ids = [f.id for f in fact_pack.facts]
    s = fact_pack.raw_summary

    if fact_pack.subject_type == "alert":
        p50 = s.get("p50_days")
        p90 = s.get("p90_days")
        p50_str = ">60 days" if p50 is None else f"{p50:.1f} days"
        p90_str = ">60 days" if p90 is None else f"{p90:.1f} days"
        summary = (
            f"{s['facility']} is rated {s['risk_class']} risk for {s['medicine']} with {s['usable_stock']} usable units "
            f"and predicted P50 stockout in {p50_str} (P90: {p90_str}) against a {s['lead_days']:.1f}-day resupply lead time."
        )
        why = [f"{f.label}: {f.value}" for f in fact_pack.facts if f.category in ("driver", "forecast", "unmatched")]
        if not why:
            why = [f.value for f in fact_pack.facts[:3]]
        actions = [f.value for f in fact_pack.facts if f.category in ("redistribution", "procurement")]
        if not actions:
            actions = ["Monitor daily dispensing and review replenishment schedule."]
        return AIExplanation(
            summary=summary,
            why=why,
            affected_facilities=fact_pack.affected_facilities,
            recommended_actions=actions,
            caveats=["Computed deterministically from simulated facility batch and consumption records."],
            cited_fact_ids=fact_ids,
            mode="template",
            validation_passed=True,
        )

    if fact_pack.subject_type == "proposal":
        summary = (
            f"Proposed transfer of {s['qty']} units of {s['medicine']} from {s['donor']} to {s['receiver']} "
            f"(ETA {s['eta_days']:.2f} days, transport INR {s['cost']:.2f}) reduces receiver risk from "
            f"{s['before_risk']} to {s['after_risk']}."
        )
        return AIExplanation(
            summary=summary,
            why=[f.value for f in fact_pack.facts],
            affected_facilities=fact_pack.affected_facilities,
            recommended_actions=["Approve and dispatch this verified transfer proposal to extend runway and prevent wastage."],
            caveats=["All transport, cold-chain, shelf-life, donor-safety, and receiver-impact checks passed."],
            cited_fact_ids=fact_ids,
            mode="template",
            validation_passed=True,
        )

    if fact_pack.subject_type == "expiry":
        summary = f"Expiry analysis for {s['medicine']} at {s['facility']} across {s['batch_count']} active or quarantined batch(es)."
        return AIExplanation(
            summary=summary,
            why=[f.value for f in fact_pack.facts],
            affected_facilities=fact_pack.affected_facilities,
            recommended_actions=[f.value for f in fact_pack.facts[:3]],
            caveats=["Wastage projections use FEFO consumption under P50 and P10 demand scenarios."],
            cited_fact_ids=fact_ids,
            mode="template",
            validation_passed=True,
        )

    if fact_pack.subject_type == "procurement":
        summary = (
            f"Recommended order of {s['qty']} units of {s['medicine']} at {s['facility']} ({s['urgency']}); "
            f"network redistribution avoided INR {s['avoided_cost']:.2f} vs baseline ({s['baseline_qty']} units)."
        )
        return AIExplanation(
            summary=summary,
            why=[f.value for f in fact_pack.facts],
            affected_facilities=fact_pack.affected_facilities,
            recommended_actions=[fact_pack.facts[0].value] if fact_pack.facts else [],
            caveats=["Quantities are rounded to supplier pack multiples and MOQ."],
            cited_fact_ids=fact_ids,
            mode="template",
            validation_passed=True,
        )

    if fact_pack.subject_type == "scenario":
        summary = (
            f"What-if simulation changed {s['changed_count']} facility-medicine pair(s): "
            f"pairs at risk shifted from {s['pairs_before']} to {s['pairs_after']}."
        )
        return AIExplanation(
            summary=summary,
            why=[f.value for f in fact_pack.facts],
            affected_facilities=fact_pack.affected_facilities,
            recommended_actions=["Review changed pairs and unmatched shortages before committing operational changes."],
            caveats=["Simulation runs on an isolated snapshot copy and never alters stored records."],
            cited_fact_ids=fact_ids,
            mode="template",
            validation_passed=True,
        )

    # Chat mode
    q = question.lower()
    supply_keywords = (
        "stock", "risk", "expir", "transfer", "order", "procure", "shortage", "surplus",
        "amox", "insulin", "metformin", "ceftriaxone", "facility", "hunsur", "mysuru",
        "nanjangud", "periyapatna", "narasipura", "kote", "network", "cold", "vehicle", "why", "what", "how",
    )
    if question and not any(k in q for k in supply_keywords) and not fact_pack.affected_facilities and not fact_pack.affected_medicines:
        return AIExplanation(
            summary="I don't have that in the verified data.",
            why=[],
            affected_facilities=[],
            recommended_actions=[],
            caveats=["Ask about MediMesh facilities, medicines, stockout risks, expiry wastage, transfers, or procurement."],
            cited_fact_ids=[],
            mode="template",
            validation_passed=True,
        )

    return AIExplanation(
        summary=fact_pack.facts[0].value if fact_pack.facts else "I don't have that in the verified data.",
        why=[f.value for f in fact_pack.facts[1:6]],
        affected_facilities=fact_pack.affected_facilities,
        recommended_actions=["Inspect the cited alerts or redistribution proposals for step-by-step action details."],
        caveats=["Grounded strictly in computed FactPack outputs from the deterministic engine."],
        cited_fact_ids=fact_ids,
        mode="template",
        validation_passed=True,
    )
