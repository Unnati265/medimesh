import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db import Base, SessionLocal, engine
from app.seed.generate import seed_database


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        summary = seed_database(db, drop_existing=True)
        print("Seeded MediMesh database:", summary)
    finally:
        db.close()


if __name__ == "__main__":
    main()
