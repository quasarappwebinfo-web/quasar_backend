from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_permission
from app.core.permissions import PERMISSION_OBRAS, PERMISSION_TAREAS
from app.models import User
from app.schemas.operacion.obra_checklist_schema import (
    ChecklistResponse,
    ChecklistUpdate,
)
from app.services.obra_checklist_service import (
    ChecklistNotFoundError,
    ChecklistValidationError,
    list_checklist,
    update_item,
)

router = APIRouter(prefix="/api/v1/obras", tags=["checklist"])


def _err(exc: Exception) -> None:
    if isinstance(exc, ChecklistNotFoundError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, ChecklistValidationError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    raise exc


@router.get("/{obra_id}/checklist", response_model=ChecklistResponse)
def checklist_get(
    obra_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PERMISSION_OBRAS, PERMISSION_TAREAS)),
):
    _ = current_user
    try:
        return list_checklist(db, obra_id)
    except Exception as exc:
        _err(exc)


@router.post("/{obra_id}/checklist/{item_id}", response_model=ChecklistResponse)
def checklist_update(
    obra_id: int,
    item_id: int,
    payload: ChecklistUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PERMISSION_OBRAS, PERMISSION_TAREAS)),
):
    try:
        return update_item(
            db,
            obra_id=obra_id,
            item_id=item_id,
            user=current_user,
            status=payload.status,
            note=payload.note,
        )
    except Exception as exc:
        _err(exc)
