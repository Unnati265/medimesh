# MediMesh Implementation Plan

## 1. Architecture Overview
MediMesh is a full-stack healthcare supply-chain intelligence platform built as a single integrated application:
- **Backend**: FastAPI + SQLAlchemy 2.x + SQLite (WAL mode, `DATABASE_URL` configurable) + Pydantic v2.
- **Core Intelligence Engine** (`backend/app/engine/`): Pure, deterministic Python using `numpy` and stdlib `math` only (no DB/HTTP imports, no pandas/scipy in core). Operates on an immutable `Snapshot` (+ optional `Scenario`) and returns structured prediction, risk, expiry, surplus, transport, redistribution, and procurement outputs.
- **AI Decision Assistant** (`backend/app/ai/`): Builds verified `FactPack` payloads from engine outputs. Supports Gemini REST (`httpx`) with strict numeric/date/ID validation + retry, and a complete deterministic template fallback.
- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS + TanStack Query + React Router + Recharts + Lucide icons + custom SVG network map. Served statically by FastAPI in production.

## 2. Folder Structure
- `docs/`: `PLAN.md`, `DECISIONS.md`, `ASSUMPTIONS.md`, `KNOWN_LIMITATIONS.md`, `DEMO_SCRIPT.md`
- `backend/app/`:
  - `main.py`, `config.py`, `db.py`, `security.py`, `errors.py`, `deps.py`
  - `models/`: SQLAlchemy ORM models (`user.py`, `master.py`, `inventory.py`, `workflow.py`, `audit.py`)
  - `schemas/`: Pydantic v2 request/response contracts (single source of truth)
  - `engine/`: `domain.py`, `forecast.py`, `projection.py`, `risk.py`, `expiry.py`, `surplus.py`, `transport.py`, `redistribution.py`, `procurement.py`, `pipeline.py`, `simulation.py`, `facts.py`
  - `ai/`: `provider.py`, `gemini.py`, `template.py`, `validator.py`, `prompts.py`
  - `services/`: `snapshot_service.py`, `cache.py`, `workflow_service.py`, `audit_service.py`, `ai_service.py`, `import_service.py`
  - `routers/`: `auth.py`, `reference.py`, `inventory.py`, `consumption.py`, `intel.py`, `transfers.py`, `purchase_orders.py`, `simulate.py`, `ai.py`, `importer.py`, `admin.py`
  - `seed/`: `reference_data.py`, `hero_scenarios.py`, `generate.py`
- `backend/tests/`: `engine/`, `api/`, `integration/`
- `frontend/src/`: `api/`, `app/`, `components/`, `pages/`, `lib/`, `styles/`
- `scripts/`: `seed.py`, `verify_demo.py`, `gen_types.sh`

## 3. Database Schema & Consistency
- SQLite with `PRAGMA foreign_keys=ON` and `PRAGMA journal_mode=WAL`.
- Tables: `users`, `facilities`, `medicines`, `suppliers`, `supplier_medicines`, `batches`, `consumption_daily`, `inventory_transactions`, `purchase_orders`, `purchase_order_lines`, `vehicles`, `transfer_orders`, `transfer_lines`, `audit_log`, `settings`.
- Inventory on-hand is always derived from `batches.qty_on_hand` (check `>= 0`).
- Every write mutating stock, consumption, or workflow state increments `settings["data_version"]` inside the transaction and invalidates the in-memory engine cache.

## 4. Phased Execution & Verification Gates
1. **Foundation**: Repo, docs, config, DB models, auth (JWT + bcrypt + rate limiting), error handlers, health/meta endpoints. Gate: server boots, login works, foundation tests pass.
2. **Seed Data**: Reproducible Mysuru network (6 facilities, 15 medicines, 3 suppliers, 3 vehicles, 150-day consumption history, hero & edge scenarios). Gate: idempotent seed + hero conditions verified.
3. **P0 Engine**: Forecast, FEFO projection (P10/P50/P90), risk, expiry, surplus, transport, redistribution (+ verification). Gate: engine unit tests green; hero outputs match Section 11 ranges.
4. **P0 API + UI**: Inventory, intel, transfer workflow endpoints + Command Center, Inventory, Detail, Stockout, Expiry, Redistribution pages. Gate: acceptance items 1–4 and 9 verified end-to-end.
5. **P1 Features**: Procurement engine/API/UI, What-If simulator, SVG Network Map, AI Assistant (template + Gemini + validator), CSV import, Data Entry, Model & Assumptions page. Gate: items 5–8, 10, 11 verified.
6. **Polish, P2 & Deployment**: Responsive design, accessibility, light-theme toggle & command palette & saved scenarios & LP cross-check if time permits, Docker multi-stage build, `scripts/verify_demo.py`, docs.
