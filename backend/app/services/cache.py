from datetime import datetime, timezone
import threading
from typing import Optional, Tuple
from sqlalchemy.orm import Session

from app.engine.domain import Snapshot
from app.engine.pipeline import PipelineResult, run_pipeline
from app.services.settings_service import get_data_version
from app.services.snapshot_service import build_snapshot


class EngineCache:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._version: Optional[int] = None
        self._snapshot: Optional[Snapshot] = None
        self._result: Optional[PipelineResult] = None
        self._computed_at: Optional[datetime] = None

    def invalidate(self) -> None:
        with self._lock:
            self._version = None
            self._snapshot = None
            self._result = None

    def get_computed_at(self) -> Optional[datetime]:
        with self._lock:
            return self._computed_at

    def get_or_compute(self, db: Session) -> Tuple[Snapshot, PipelineResult]:
        current_version = get_data_version(db)
        with self._lock:
            if (
                self._version == current_version
                and self._snapshot is not None
                and self._result is not None
            ):
                return self._snapshot, self._result

        snap = build_snapshot(db)
        res = run_pipeline(snap)
        now = datetime.now(timezone.utc)

        with self._lock:
            # Store only if still matching current version
            if snap.data_version == current_version:
                self._version = current_version
                self._snapshot = snap
                self._result = res
                self._computed_at = now
        return snap, res


engine_cache = EngineCache()
