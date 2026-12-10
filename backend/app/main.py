from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.db import Base, SessionLocal, engine
from app.errors import register_exception_handlers
from app.routers import (
    admin,
    ai,
    auth,
    consumption,
    importer,
    intel,
    inventory,
    purchase_orders,
    reference,
    simulate,
    transfers,
)
from app.seed.generate import seed_if_empty
from app.services.settings_service import ensure_default_settings

logging.basicConfig(
    level=getattr(logging, get_settings().log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("medimesh")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_default_settings(db)
        db.commit()
        seed_if_empty(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    cfg = get_settings()
    app = FastAPI(
        title="MediMesh Supply Intelligence API",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    app.include_router(admin.router)
    app.include_router(auth.router)
    app.include_router(reference.router)
    app.include_router(inventory.router)
    app.include_router(consumption.router)
    app.include_router(intel.router)
    app.include_router(transfers.router)
    app.include_router(purchase_orders.router)
    app.include_router(simulate.router)
    app.include_router(ai.router)
    app.include_router(importer.router)

    static_dir = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if static_dir.exists() and (static_dir / "index.html").exists():
        assets_dir = static_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            if full_path.startswith("api/"):
                from app.errors import AppError

                raise AppError("NOT_FOUND", "API endpoint not found", status_code=404)
            candidate = static_dir / full_path
            if full_path and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(static_dir / "index.html")

    return app


app = create_app()
