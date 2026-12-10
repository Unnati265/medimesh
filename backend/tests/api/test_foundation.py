from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import create_app
from app.models.master import Facility
from app.models.user import User
from app.security import hash_password, login_rate_limiter
from app.services.settings_service import ensure_default_settings


def _make_test_client():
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
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    db = TestingSession()
    ensure_default_settings(db)
    fac = Facility(
        code="F-A",
        name="Hunsur CHC (simulated)",
        tier="CHC",
        district="Mysuru",
        latitude=12.30,
        longitude=76.29,
        storage_capacity_units=5000,
        cold_chain_capable=True,
        operating_days_per_week=6,
        is_active=True,
    )
    db.add(fac)
    db.flush()
    db.add(
        User(
            username="admin",
            password_hash=hash_password("admin123"),
            full_name="Dr. Admin",
            role="network_admin",
            facility_id=None,
        )
    )
    db.add(
        User(
            username="pharmacist_a",
            password_hash=hash_password("pharma123"),
            full_name="Pharmacist A",
            role="pharmacist",
            facility_id=fac.id,
        )
    )
    db.commit()
    db.close()

    app = create_app()

    def override_get_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def test_health_and_meta():
    login_rate_limiter.reset()
    client = _make_test_client()
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    m = client.get("/api/meta")
    assert m.status_code == 200
    assert m.json()["data_version"] == 1
    assert m.json()["ai_mode"] == "template"


def test_login_and_rbac():
    login_rate_limiter.reset()
    client = _make_test_client()

    bad = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "INVALID_CREDENTIALS"

    ok = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert ok.status_code == 200
    token = ok.json()["access_token"]
    assert ok.json()["user"]["role"] == "network_admin"

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == "admin"

    ph = client.post("/api/auth/login", json={"username": "pharmacist_a", "password": "pharma123"})
    ph_token = ph.json()["access_token"]
    audit_denied = client.get("/api/admin/audit", headers={"Authorization": f"Bearer {ph_token}"})
    assert audit_denied.status_code == 403
    assert audit_denied.json()["error"]["code"] == "FORBIDDEN"
