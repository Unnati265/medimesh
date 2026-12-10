import hashlib
import io
from datetime import date, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.ai.provider import AIExplanation
from app.ai.validator import validate_explanation
from app.db import Base, get_db
from app.engine.facts import FactItem, FactPack
from app.main import create_app
from app.models.inventory import Batch, InventoryTransaction
from app.models.master import Facility, Medicine
from app.security import login_rate_limiter
from app.seed.generate import seed_database
from app.services.cache import engine_cache


def _build_seeded_client():
    engine_cache.invalidate()
    login_rate_limiter.reset()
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
    seed_database(db, drop_existing=True)
    db.close()

    app = create_app()

    def override_get_db():
        s = Session()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app), Session


def _auth_header(client: TestClient, username: str, password: str) -> dict:
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _db_digest(Session) -> str:
    db = Session()
    try:
        batches = [(b.id, b.qty_on_hand, b.status) for b in db.query(Batch).order_by(Batch.id).all()]
        txs = [(t.id, t.type, t.qty_delta) for t in db.query(InventoryTransaction).order_by(InventoryTransaction.id).all()]
        return hashlib.sha256(repr((batches, txs)).encode("utf-8")).hexdigest()
    finally:
        db.close()


def test_rbac_validation_and_transfer_workflow():
    client, Session = _build_seeded_client()
    admin_h = _auth_header(client, "admin", "admin123")
    ph_a_h = _auth_header(client, "pharmacist_a", "pharma123")

    facs = {f["code"]: f["id"] for f in client.get("/api/facilities", headers=admin_h).json()}
    meds = {m["code"]: m["id"] for m in client.get("/api/medicines", headers=admin_h).json()}
    fa, fb = facs["F-A"], facs["F-B"]
    amox = meds["MED-01"]

    # Validation error shape
    bad_rec = client.post(
        "/api/inventory/receive",
        headers=admin_h,
        json={
            "facility_id": fa,
            "medicine_id": amox,
            "batch_no": "BAD-1",
            "manufacture_date": "2026-12-01",
            "expiry_date": "2026-11-01",
            "qty": 10,
        },
    )
    assert bad_rec.status_code == 422
    assert "error" in bad_rec.json() and bad_rec.json()["error"]["code"] == "VALIDATION_ERROR"

    # Pharmacist A cannot write to Facility B
    forbidden_write = client.post(
        "/api/inventory/receive",
        headers=ph_a_h,
        json={
            "facility_id": fb,
            "medicine_id": amox,
            "batch_no": "TEST-B",
            "manufacture_date": "2026-01-01",
            "expiry_date": "2027-06-01",
            "qty": 10,
        },
    )
    assert forbidden_write.status_code == 403
    assert forbidden_write.json()["error"]["code"] == "FORBIDDEN"

    # Get redistribution proposals
    redist = client.get("/api/intel/redistribution", headers=admin_h).json()
    v1 = redist["data_version"]
    amox_prop = next(
        p for p in redist["proposals"] if p["medicine_id"] == amox and p["donor_facility_id"] == fb and p["receiver_facility_id"] == fa
    )
    pkey = amox_prop["proposal_key"]

    # Pharmacist creates -> status 'requested'
    tr_req = client.post("/api/transfers", headers=ph_a_h, json={"proposal_key": pkey})
    assert tr_req.status_code == 200
    tr_id = tr_req.json()["transfer"]["id"]
    assert tr_req.json()["transfer"]["status"] == "requested"
    assert tr_req.json()["data_version"] > v1

    # Stale proposal_key returns 409
    stale = client.post("/api/transfers", headers=admin_h, json={"proposal_key": pkey})
    assert stale.status_code == 409

    # Pharmacist cannot approve
    assert client.post(f"/api/transfers/{tr_id}/approve", headers=ph_a_h).status_code == 403

    # Cannot dispatch before approve
    assert client.post(f"/api/transfers/{tr_id}/dispatch", headers=admin_h).status_code == 409

    # Approve -> Dispatch -> Receive
    app_r = client.post(f"/api/transfers/{tr_id}/approve", headers=admin_h)
    assert app_r.status_code == 200 and app_r.json()["transfer"]["status"] == "approved"

    disp_r = client.post(f"/api/transfers/{tr_id}/dispatch", headers=admin_h)
    assert disp_r.status_code == 200 and disp_r.json()["transfer"]["status"] == "in_transit"

    rec_r = client.post(f"/api/transfers/{tr_id}/receive", headers=admin_h)
    assert rec_r.status_code == 200 and rec_r.json()["transfer"]["status"] == "received"

    # After receive, F-A Amoxicillin risk has dropped
    fa_detail = client.get(f"/api/inventory/{fa}/{amox}", headers=admin_h).json()
    assert fa_detail["risk"]["risk_class"] in ("LOW", "MEDIUM")


def test_po_flow_csv_import_simulation_and_ai():
    client, Session = _build_seeded_client()
    admin_h = _auth_header(client, "admin", "admin123")

    # 1. Procurement PO flow lowers risk when approved/received
    proc = client.get("/api/intel/procurement", headers=admin_h).json()
    first_rec = proc["recommendations"][0]
    po_res = client.post("/api/purchase-orders", headers=admin_h, json={"recommendation_key": first_rec["recommendation_key"]})
    assert po_res.status_code == 200
    po_id = po_res.json()["purchase_order"]["id"]
    assert po_res.json()["purchase_order"]["status"] == "approved"
    rcv_po = client.post(f"/api/purchase-orders/{po_id}/receive", headers=admin_h)
    assert rcv_po.status_code == 200 and rcv_po.json()["purchase_order"]["status"] == "received"

    # 2. CSV import validation (all-or-nothing) and valid import
    bad_csv = "facility_code,medicine_code,date,qty_dispensed\nF-A,MED-01,2026-12-10,5\nBAD,MED-01,2026-12-10,3\n"
    r_bad = client.post(
        "/api/import/consumption",
        headers=admin_h,
        files={"file": ("bad.csv", io.BytesIO(bad_csv.encode("utf-8")), "text/csv")},
    )
    assert r_bad.status_code == 200
    assert r_bad.json()["status"] == "rejected"
    assert len(r_bad.json()["errors"]) == 1

    good_csv = "facility_code,medicine_code,date,qty_dispensed\nF-A,MED-05,2026-12-09,4\n"
    r_good = client.post(
        "/api/import/consumption",
        headers=admin_h,
        files={"file": ("good.csv", io.BytesIO(good_csv.encode("utf-8")), "text/csv")},
    )
    assert r_good.status_code == 200 and r_good.json()["status"] == "imported"

    # 3. Simulation leaves DB completely untouched
    before_hash = _db_digest(Session)
    meta_before = client.get("/api/meta").json()["data_version"]

    facs = {f["code"]: f["id"] for f in client.get("/api/facilities", headers=admin_h).json()}
    meds = {m["code"]: m["id"] for m in client.get("/api/medicines", headers=admin_h).json()}
    sim_resp = client.post(
        "/api/simulate",
        headers=admin_h,
        json={
            "consumption_multipliers": [
                {"facility_id": facs["F-A"], "medicine_id": meds["MED-01"], "multiplier": 1.4}
            ],
            "focus_facility_id": facs["F-A"],
            "focus_medicine_id": meds["MED-01"],
        },
    )
    assert sim_resp.status_code == 200
    assert sim_resp.json()["simulation_only"] is True
    assert len(sim_resp.json()["changed_items"]) >= 1
    assert _db_digest(Session) == before_hash
    assert client.get("/api/meta").json()["data_version"] == meta_before

    # 4. AI explain + chat + validator check
    ex = client.post(
        "/api/ai/explain",
        headers=admin_h,
        json={"type": "alert", "key": f"{facs['F-A']}:{meds['MED-01']}"},
    )
    assert ex.status_code == 200
    assert ex.json()["mode"] == "template"
    assert ex.json()["validation_passed"] is True
    assert len(ex.json()["fact_pack"]) >= 4

    ch = client.post(
        "/api/ai/chat",
        headers=admin_h,
        json={"messages": [{"role": "user", "content": "Why is Hunsur F-A at risk for Amoxicillin?"}]},
    )
    assert ch.status_code == 200 and len(ch.json()["fact_pack"]) >= 2

    # 5. Validator rejects hallucinated number
    fp = FactPack("alert", "1:1", date(2026, 12, 10), [FactItem("F1", "risk", "Cover", "4.0 days", [4.0], [])], [], [], [], {})
    bad_ai = AIExplanation("Stockout in 99.5 days", [], [], [], [], ["F1"], "llm", True)
    ok, _ = validate_explanation(bad_ai, fp)
    assert ok is False
