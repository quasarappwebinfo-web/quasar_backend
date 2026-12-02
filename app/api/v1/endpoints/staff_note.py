from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.permissions import is_super_user
from app.models import User
from app.schemas.operacion.staff_note_schema import (
    NoteCountItem,
    NoteCreate,
    NoteOptionsResponse,
    NoteResponse,
    PendingNoteResponse,
)
from app.services.staff_note_service import (
    NoteForbiddenError,
    NoteNotFoundError,
    NoteValidationError,
    acknowledge,
    composer_options,
    counts_by_obra,
    create_note,
    list_history,
    list_pending,
)

router = APIRouter(prefix="/api/v1/notas", tags=["notas"])


def _super_admin(current_user: User = Depends(get_current_user)) -> User:
    if not is_super_user(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo el super administrador puede enviar notas",
        )
    return current_user


def _note_err(exc: Exception) -> None:
    if isinstance(exc, NoteNotFoundError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, NoteForbiddenError):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, NoteValidationError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    raise exc


@router.get("/opciones", response_model=NoteOptionsResponse)
def note_options(
    db: Session = Depends(get_db),
    current_user: User = Depends(_super_admin),
):
    _ = current_user
    return composer_options(db)


@router.get("", response_model=list[NoteResponse])
def note_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(_super_admin),
):
    _ = current_user
    return list_history(db)


@router.post("", response_model=NoteResponse, status_code=status.HTTP_201_CREATED)
def note_create(
    payload: NoteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(_super_admin),
):
    try:
        return create_note(
            db,
            author=current_user,
            body=payload.body,
            obra_id=payload.obra_id,
            target_user_ids=payload.target_user_ids,
        )
    except Exception as exc:
        _note_err(exc)


@router.get("/pendientes", response_model=list[PendingNoteResponse])
def note_pending(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_pending(db, current_user)


@router.get("/conteo", response_model=list[NoteCountItem])
def note_counts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return counts_by_obra(db, current_user)


@router.post("/{note_id}/vista")
def note_view(
    note_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return acknowledge(db, current_user, note_id)
    except Exception as exc:
        _note_err(exc)
