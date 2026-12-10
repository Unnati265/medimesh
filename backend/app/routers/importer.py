from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user
from app.errors import AppError
from app.models.user import User
from app.schemas.inventory import ImportResultOut
from app.services.import_service import import_consumption_csv, import_inventory_csv

router = APIRouter(prefix="/api/import", tags=["importer"])


async def _read_csv_upload(file: UploadFile) -> str:
    raw = await file.read()
    if len(raw) > 2 * 1024 * 1024:
        raise AppError("FILE_TOO_LARGE", "CSV file exceeds 2 MB limit", status_code=400)
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AppError("INVALID_ENCODING", "CSV file must be UTF-8 encoded", status_code=400) from exc


@router.post("/consumption", response_model=ImportResultOut)
async def upload_consumption_csv(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    text = await _read_csv_upload(file)
    return import_consumption_csv(db, text, user)


@router.post("/inventory", response_model=ImportResultOut)
async def upload_inventory_csv(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    text = await _read_csv_upload(file)
    return import_inventory_csv(db, text, user)
