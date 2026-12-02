"""Checklist de rubros del arquitecto, uno por obra."""
from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Optional

from sqlalchemy.orm import Session, joinedload

from app.core.db_timezone import get_colombia_now
from app.models import Obra, User
from app.models.operacion.obra_checklist_model import (
    ObraChecklistItem,
    ObraChecklistMark,
    ObraChecklistNote,
)

STATUSES = {"pending", "progress", "done"}


class ChecklistNotFoundError(Exception):
    pass


class ChecklistValidationError(Exception):
    pass


def _display_name(user: Optional[User]) -> str:
    if user is None:
        return "Usuario"
    person = getattr(user, "person", None)
    name = getattr(person, "name", None) if person is not None else None
    if name and str(name).strip():
        return str(name).strip()
    return user.username or f"Usuario #{user.id}"


def _items(db: Session) -> List[ObraChecklistItem]:
    return (
        db.query(ObraChecklistItem)
        .order_by(ObraChecklistItem.display_order.asc(), ObraChecklistItem.id.asc())
        .all()
    )


def _require_obra(db: Session, obra_id: int) -> Obra:
    obra = db.query(Obra).filter(Obra.id == obra_id).first()
    if obra is None:
        raise ChecklistNotFoundError("La obra no existe.")
    return obra


def list_checklist(db: Session, obra_id: int) -> dict:
    _require_obra(db, obra_id)
    items = _items(db)
    marks = {
        mark.item_id: mark
        for mark in db.query(ObraChecklistMark)
        .filter(ObraChecklistMark.obra_id == obra_id)
        .all()
    }
    notes = (
        db.query(ObraChecklistNote)
        .options(joinedload(ObraChecklistNote.author).joinedload(User.person))
        .filter(ObraChecklistNote.obra_id == obra_id)
        .order_by(ObraChecklistNote.created_at.desc(), ObraChecklistNote.id.desc())
        .all()
    )
    notes_by_item: Dict[int, List[ObraChecklistNote]] = defaultdict(list)
    for note in notes:
        notes_by_item[note.item_id].append(note)

    return {
        "items": [
            {
                "id": item.id,
                "code": item.code,
                "label": item.label,
                "name": item.name,
                "status": marks[item.id].status if item.id in marks else "pending",
                "notes": [
                    {
                        "id": note.id,
                        "body": note.body,
                        "status": note.status,
                        "created_by_name": _display_name(note.author),
                        "created_at": note.created_at,
                    }
                    for note in notes_by_item.get(item.id, [])
                ],
            }
            for item in items
        ]
    }


def update_item(
    db: Session,
    *,
    obra_id: int,
    item_id: int,
    user: User,
    status: str,
    note: Optional[str],
) -> dict:
    _require_obra(db, obra_id)
    if status not in STATUSES:
        raise ChecklistValidationError("El estado no es válido.")
    item = db.query(ObraChecklistItem).filter(ObraChecklistItem.id == item_id).first()
    if item is None:
        raise ChecklistNotFoundError("Ese rubro no existe.")

    text = (note or "").strip()
    if len(text) > 2000:
        raise ChecklistValidationError("La nota es demasiado larga.")

    mark = (
        db.query(ObraChecklistMark)
        .filter(
            ObraChecklistMark.obra_id == obra_id,
            ObraChecklistMark.item_id == item_id,
        )
        .first()
    )
    previous = mark.status if mark is not None else "pending"
    if text == "" and status == previous:
        raise ChecklistValidationError("Escribe qué se hizo o cambia el estado.")

    now = get_colombia_now()
    if mark is None:
        mark = ObraChecklistMark(
            obra_id=obra_id,
            item_id=item_id,
            status=status,
            updated_by_user_id=user.id,
            updated_at=now,
        )
        db.add(mark)
    else:
        mark.status = status
        mark.updated_by_user_id = user.id
        mark.updated_at = now

    if text:
        db.add(
            ObraChecklistNote(
                obra_id=obra_id,
                item_id=item_id,
                body=text,
                status=status,
                created_by_user_id=user.id,
                created_at=now,
            )
        )
    db.commit()
    return list_checklist(db, obra_id)
