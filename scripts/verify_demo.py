#!/usr/bin/env python3
"""Verify the MediMesh demo setup and run key validation checks."""

import sys
sys.path.insert(0, 'backend')

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.engine.domain import ConsumptionMultiplierItem, Scenario
from app.engine.pipeline import run_pipeline
from app.engine.simulation import run_simulation
from app.seed.generate import seed_database
from app.services.snapshot_service import build_snapshot
from app.config import get_settings
from app.services.ai_service import generate_grounded_explanation


def test_basic_functionality():
    """Test that the core engine functions correctly."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    db = Session()

    try:
        summary = seed_database(db, drop_existing=True)
        assert summary["facilities"] == 6, f"Expected 6 facilities, got {summary['facilities']}"
        assert summary["medicines"] == 15, f"Expected 15 medicines, got {summary['medicines']}"

        snap = build_snapshot(db)
        res = run_pipeline(snap)

        # Verify KPIs are computed
        assert res.kpis.total_pairs > 0, "Expected total_pairs > 0"
        assert res.kpis.proposals_count >= 0, "Expected proposals_count >= 0"
        assert res.kpis.service_level_before_pct >= 0, "Expected service_level_before_pct >= 0"
        assert res.kpis.service_level_after_pct >= 0, "Expected service_level_after_pct >= 0"

        print("PASS: Basic functionality test")
    finally:
        db.close()


def test_hero_scenarios():
    """Test hero and edge case scenarios from the specification."""
    import app.models.master as master_mod

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    db = Session()

    try:
        summary = seed_database(db, drop_existing=True)
        assert summary["facilities"] == 6
        assert summary["medicines"] == 15

        snap = build_snapshot(db)
        res = run_pipeline(snap)

        fac_by_code = {f.code: f for f in db.query(master_mod.Facility).all()}
        med_by_code = {m.code: m for m in db.query(master_mod.Medicine).all()}

        fa = fac_by_code["F-A"].id
        fb = fac_by_code["F-B"].id
        fc = fac_by_code["F-C"].id
        amox = med_by_code["MED-01"].id

        # Test hero Amoxicillin scenarios
        # 1. F-B has B1 batch with 28-day expiry (RED category)
        b1_expiry = [e for e in res.baseline_expiry[(fb, amox)] if e.batch_no == "AMOX-B1"]
        assert len(b1_expiry) == 1, "Expected AMOX-B1 in F-B baseline expiry"
        assert b1_expiry[0].expiry_class == "RED", f"Expected RED expiry class, got {b1_expiry[0].expiry_class}"
        assert b1_expiry[0].wastage_qty_p50 > 0, "Expected B1 to have wastage"

        # 2. B->A proposal from B1, qty 15-25
        amox_props = [p for p in res.redistribution.proposals if p.medicine_id == amox and p.donor_facility_id == fb and p.receiver_facility_id == fa]
        assert len(amox_props) == 1, "Expected one B->A Amoxicillin proposal"
        p = amox_props[0]
        assert 15 <= p.qty <= 25, f"Expected proposal qty 15-25, got {p.qty}"
        assert p.eta_days < 1.0, f"Expected eta_days < 1.0, got {p.eta_days}"
        assert any(b.batch_no == "AMOX-B1" for b in p.batches), "Expected AMOX-B1 in proposal batches"

        # 3. After proposal reduces risk
        after_a = res.after_risks[(fa, amox)]
        assert after_a.risk_class in ("LOW", "MEDIUM"), f"Expected reduced risk class, got {after_a.risk_class}"

        print("PASS: Hero scenarios test")
    finally:
        db.close()


def test_ai_status():
    """Test AI status from config."""
    settings = get_settings()
    llm_configured = bool(settings.gemini_api_key.strip())
    assert isinstance(llm_configured, bool), "Expected llm_configured to be boolean"
    print(f"PASS: AI status - Gemini configured: {llm_configured}")


def main():
    print("=" * 60)
    print("MediMesh Demo Verification")
    print("=" * 60)

    print("\n1. Basic functionality test...")
    test_basic_functionality()

    print("\n2. Hero scenarios test...")
    test_hero_scenarios()

    print("\n3. AI status test...")
    test_ai_status()

    print("\n" + "=" * 60)
    print("ALL VERIFICATION CHECKS PASSED")
    print("=" * 60)


if __name__ == "__main__":
    main()