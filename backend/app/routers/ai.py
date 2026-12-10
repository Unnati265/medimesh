from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.deps import get_current_user
from app.engine.facts import (
    build_alert_fact_pack,
    build_chat_fact_pack,
    build_expiry_fact_pack,
    build_procurement_fact_pack,
    build_proposal_fact_pack,
    build_scenario_fact_pack,
)
from app.engine.simulation import run_simulation
from app.errors import AppError
from app.models.user import User
from app.routers.simulate import to_domain_scenario
from app.schemas.ai import AIChatRequest, AIExplainRequest, AIResponseOut, AIStatusOut, FactItemOut
from app.services.ai_service import generate_grounded_explanation
from app.services.cache import engine_cache

router = APIRouter(prefix="/api/ai", tags=["ai"])


def _parse_pair_key(key: str | None) -> tuple[int, int]:
    if not key or ":" not in key:
        raise AppError("INVALID_KEY", "Expected key in '<facility_id>:<medicine_id>' format", status_code=422)
    parts = key.split(":", 1)
    if not (parts[0].isdigit() and parts[1].isdigit()):
        raise AppError("INVALID_KEY", "Key parts must be integers", status_code=422)
    return int(parts[0]), int(parts[1])


@router.get("/status", response_model=AIStatusOut)
def get_ai_status(_user: User = Depends(get_current_user)):
    cfg = get_settings()
    configured = bool(cfg.gemini_api_key.strip())
    return AIStatusOut(
        mode="llm" if configured else "template",
        model=cfg.gemini_model if configured else "deterministic-template",
        llm_configured=configured,
    )


@router.post("/explain", response_model=AIResponseOut)
def explain_entity(
    body: AIExplainRequest,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    snap, res = engine_cache.get_or_compute(db)
    fp = None

    if body.type == "alert":
        fid, mid = _parse_pair_key(body.key)
        if (fid, mid) not in res.baseline_risks:
            raise AppError("NOT_FOUND", "Alert pair not found", status_code=404)
        fp = build_alert_fact_pack(snap, res, fid, mid)
    elif body.type == "proposal":
        if not body.key:
            raise AppError("INVALID_KEY", "proposal_key is required", status_code=422)
        fp = build_proposal_fact_pack(snap, res, body.key)
        if fp is None:
            raise AppError("NOT_FOUND", "Proposal not found", status_code=404)
    elif body.type == "expiry":
        fid, mid = _parse_pair_key(body.key)
        if (fid, mid) not in res.baseline_expiry:
            raise AppError("NOT_FOUND", "Expiry pair not found", status_code=404)
        fp = build_expiry_fact_pack(snap, res, fid, mid)
    elif body.type == "procurement":
        fid, mid = _parse_pair_key(body.key)
        fp = build_procurement_fact_pack(snap, res, fid, mid)
        if fp is None:
            raise AppError("NOT_FOUND", "Procurement recommendation not found", status_code=404)
    elif body.type == "scenario":
        if body.scenario is None:
            raise AppError("INVALID_REQUEST", "scenario payload is required for type='scenario'", status_code=422)
        sim = run_simulation(snap, to_domain_scenario(body.scenario), baseline_result=res)
        fp = build_scenario_fact_pack(snap, sim)

    explanation = generate_grounded_explanation(fp)
    return AIResponseOut(
        summary=explanation.summary,
        why=explanation.why,
        affected_facilities=explanation.affected_facilities,
        recommended_actions=explanation.recommended_actions,
        caveats=explanation.caveats,
        cited_fact_ids=explanation.cited_fact_ids,
        mode=explanation.mode,
        validation_passed=explanation.validation_passed,
        fact_pack=[FactItemOut(**f) for f in fp.to_dict_list()],
    )


@router.post("/chat", response_model=AIResponseOut)
def ai_chat(
    body: AIChatRequest,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    snap, res = engine_cache.get_or_compute(db)
    last_user_msg = next((m.content for m in reversed(body.messages) if m.role == "user"), body.messages[-1].content)
    fp = build_chat_fact_pack(snap, res, last_user_msg)
    explanation = generate_grounded_explanation(fp, question=last_user_msg)
    return AIResponseOut(
        summary=explanation.summary,
        why=explanation.why,
        affected_facilities=explanation.affected_facilities,
        recommended_actions=explanation.recommended_actions,
        caveats=explanation.caveats,
        cited_fact_ids=explanation.cited_fact_ids,
        mode=explanation.mode,
        validation_passed=explanation.validation_passed,
        fact_pack=[FactItemOut(**f) for f in fp.to_dict_list()],
    )
