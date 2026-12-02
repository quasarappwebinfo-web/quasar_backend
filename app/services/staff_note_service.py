"""Notas internas del super administrador."""
from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Set

from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.db_timezone import get_colombia_now
from app.core.permissions import is_super_user
from app.models import Obra, User
from app.models.operacion.staff_note_model import StaffNote, StaffNoteTarget, StaffNoteView


class NoteNotFoundError(Exception):
    pass


class NoteValidationError(Exception):
    pass


class NoteForbiddenError(Exception):
    pass


def _display_name(user: Optional[User]) -> str:
    if user is None:
        return "Usuario"
    person = getattr(user, "person", None)
    name = getattr(person, "name", None) if person is not None else None
    if name and str(name).strip():
        return str(name).strip()
    return user.username or f"Usuario #{user.id}"


def _active_names(db: Session) -> Dict[int, str]:
    users = (
        db.query(User)
        .options(joinedload(User.person))
        .filter(User.is_active == 1)
        .all()
    )
    return {user.id: _display_name(user) for user in users}


def _required_ids(note: StaffNote, active_ids: Set[int]) -> List[int]:
    targeted = [target.user_id for target in note.targets]
    if targeted:
        return targeted
    return sorted(active_ids)


def _can_acknowledge(note: StaffNote, user_id: int) -> bool:
    if not note.targets:
        return True
    return any(target.user_id == user_id for target in note.targets)


def _viewed_ids(note: StaffNote) -> Set[int]:
    return {view.user_id for view in note.views}


def _load_notes(db: Session) -> List[StaffNote]:
    return (
        db.query(StaffNote)
        .options(
            selectinload(StaffNote.targets).joinedload(StaffNoteTarget.user).joinedload(User.person),
            selectinload(StaffNote.views).joinedload(StaffNoteView.user).joinedload(User.person),
            joinedload(StaffNote.obra),
            joinedload(StaffNote.author).joinedload(User.person),
        )
        .order_by(StaffNote.created_at.desc(), StaffNote.id.desc())
        .all()
    )


def _to_history(note: StaffNote, active_names: Dict[int, str]) -> dict:
    required = _required_ids(note, set(active_names))
    viewed = {view.user_id: view for view in note.views}
    name_by_id = dict(active_names)
    for target in note.targets:
        name_by_id[target.user_id] = _display_name(target.user)
    for view in note.views:
        name_by_id[view.user_id] = _display_name(view.user)
    pending = [name_by_id.get(user_id, f"Usuario #{user_id}") for user_id in required if user_id not in viewed]
    return {
        "id": note.id,
        "body": note.body,
        "obra_id": note.obra_id,
        "obra_name": note.obra.name if note.obra is not None else None,
        "created_by_name": _display_name(note.author),
        "created_at": note.created_at,
        "targets": [
            {"user_id": target.user_id, "user_name": _display_name(target.user)}
            for target in note.targets
        ],
        "views": [
            {
                "user_id": view.user_id,
                "user_name": _display_name(view.user),
                "viewed_at": view.viewed_at,
            }
            for view in sorted(note.views, key=lambda item: item.viewed_at)
        ],
        "pending_names": pending,
    }


def _audience_label(note: StaffNote) -> str:
    if not note.targets:
        return "Todos pueden marcarla como vista"
    names = [_display_name(target.user) for target in note.targets]
    return "Dirigida a " + ", ".join(names)


def composer_options(db: Session) -> dict:
    users = (
        db.query(User)
        .options(joinedload(User.person))
        .filter(User.is_active == 1)
        .order_by(User.username.asc())
        .all()
    )
    obras = (
        db.query(Obra)
        .filter(Obra.is_active == 1)
        .order_by(Obra.name.asc())
        .all()
    )
    return {
        "users": [
            {"id": user.id, "name": _display_name(user), "username": user.username}
            for user in users
        ],
        "obras": [{"id": obra.id, "name": obra.name} for obra in obras],
    }


def create_note(
    db: Session,
    *,
    author: User,
    body: str,
    obra_id: Optional[int],
    target_user_ids: Iterable[int],
) -> dict:
    text = body.strip()
    if not text:
        raise NoteValidationError("Escribe la nota.")
    if len(text) > 4000:
        raise NoteValidationError("La nota es demasiado larga.")

    if obra_id is not None:
        obra = db.query(Obra).filter(Obra.id == obra_id).first()
        if obra is None:
            raise NoteValidationError("La obra no existe.")

    unique_ids: List[int] = []
    seen: Set[int] = set()
    for raw in target_user_ids:
        user_id = int(raw)
        if user_id in seen:
            continue
        seen.add(user_id)
        unique_ids.append(user_id)

    if unique_ids:
        found = {
            row[0]
            for row in db.query(User.id)
            .filter(User.id.in_(unique_ids), User.is_active == 1)
            .all()
        }
        missing = [user_id for user_id in unique_ids if user_id not in found]
        if missing:
            raise NoteValidationError("Hay usuarios que no existen o están inactivos.")

    note = StaffNote(
        body=text,
        obra_id=obra_id,
        created_by_user_id=author.id,
    )
    db.add(note)
    db.flush()
    for user_id in unique_ids:
        db.add(StaffNoteTarget(note_id=note.id, user_id=user_id))
    db.commit()
    saved = next((item for item in _load_notes(db) if item.id == note.id), None)
    if saved is None:
        raise NoteNotFoundError("No se pudo leer la nota creada.")
    return _to_history(saved, _active_names(db))


def list_history(db: Session) -> List[dict]:
    active_names = _active_names(db)
    return [_to_history(note, active_names) for note in _load_notes(db)[:80]]


def list_pending(db: Session, user: User) -> List[dict]:
    pending: List[dict] = []
    for note in _load_notes(db):
        if not _can_acknowledge(note, user.id):
            continue
        if user.id in _viewed_ids(note):
            continue
        directed = bool(note.targets) and any(target.user_id == user.id for target in note.targets)
        pending.append(
            {
                "id": note.id,
                "body": note.body,
                "obra_id": note.obra_id,
                "obra_name": note.obra.name if note.obra is not None else None,
                "created_by_name": _display_name(note.author),
                "created_at": note.created_at,
                "audience": _audience_label(note),
                "directed_to_you": directed or not note.targets,
            }
        )
    return pending


def acknowledge(db: Session, user: User, note_id: int) -> dict:
    note = next((item for item in _load_notes(db) if item.id == note_id), None)
    if note is None:
        raise NoteNotFoundError("La nota no existe.")
    if not _can_acknowledge(note, user.id):
        raise NoteForbiddenError("Esta nota la marca como vista la persona indicada.")
    if user.id not in _viewed_ids(note):
        db.add(
            StaffNoteView(
                note_id=note.id,
                user_id=user.id,
                viewed_at=get_colombia_now(),
            )
        )
        db.commit()
    return {"ok": True}


def counts_by_obra(db: Session, user: User) -> List[dict]:
    """Notas de cada obra que todavía alguien debe marcar como vista."""
    active_ids = set(_active_names(db))
    super_user = is_super_user(user)
    counts: Dict[int, int] = {}
    for note in _load_notes(db):
        if note.obra_id is None:
            continue
        required = _required_ids(note, active_ids)
        viewed = _viewed_ids(note)
        if super_user:
            if any(user_id not in viewed for user_id in required):
                counts[note.obra_id] = counts.get(note.obra_id, 0) + 1
        elif user.id in required and user.id not in viewed:
            counts[note.obra_id] = counts.get(note.obra_id, 0) + 1
    return [{"obra_id": obra_id, "count": count} for obra_id, count in counts.items()]
