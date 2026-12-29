import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.snapshot import Snapshot
from app.schemas.runs import SnapshotResponse

router = APIRouter(prefix="/api/snapshots", tags=["snapshots"])


@router.get("/{snapshot_id}", response_model=SnapshotResponse)
def get_snapshot(
    snapshot_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> SnapshotResponse:
    """Retrieve a saved competitor intelligence snapshot by ID."""
    snapshot = db.get(Snapshot, snapshot_id)
    if snapshot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Snapshot not found."
        )
    return SnapshotResponse.model_validate(snapshot)
