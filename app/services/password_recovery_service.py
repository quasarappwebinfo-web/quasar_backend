"""Recuperación de acceso: código de 6 dígitos por correo, de un solo uso."""
import html
import logging
import secrets
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.core.security import hash_password, verify_password
from app.models import PasswordResetCode, RefreshToken, User
from app.services.mail_service import send_email

logger = logging.getLogger(__name__)

CODE_DIGITS = 6
MAX_ATTEMPTS = 5
MAX_REQUESTS_PER_HOUR = 3
_TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "password_reset_code_email.html"

REQUEST_MESSAGE = (
    "Si el usuario y el correo coinciden con un registro activo, "
    "recibirás un código en tu bandeja de entrada en los próximos minutos."
)
INVALID_CODE_MESSAGE = (
    "Código inválido o expirado. Solicita uno nuevo e inténtalo otra vez."
)
RESET_SUCCESS_MESSAGE = "Contraseña actualizada correctamente. Ya puedes iniciar sesión."


class InvalidResetCodeError(Exception):
    pass


def _now() -> datetime:
    return datetime.utcnow()


def _find_active_user(db: Session, username: str, email: str) -> User | None:
    return (
        db.query(User)
        .options(joinedload(User.person))
        .filter(
            func.lower(User.username) == username.strip().lower(),
            func.lower(User.email) == email.strip().lower(),
            User.is_active == 1,
        )
        .first()
    )


def _invalidate_open_codes(db: Session, user_id: int, now: datetime) -> None:
    (
        db.query(PasswordResetCode)
        .filter(
            PasswordResetCode.user_id == user_id,
            PasswordResetCode.used_at.is_(None),
        )
        .update({"used_at": now}, synchronize_session=False)
    )


def _render(name: str, code: str, minutes: int) -> tuple[str, str]:
    plain = (
        f"Hola {name},\n\n"
        "Recibimos una solicitud para restablecer tu contraseña en Quasar.\n\n"
        f"Tu código de verificación es: {code}\n\n"
        f"Vence en {minutes} minutos y solo puede usarse una vez. "
        "Si no lo pediste, ignora este correo."
    )
    raw = _TEMPLATE.read_text(encoding="utf-8")
    rendered = (
        raw.replace("{{ userName }}", html.escape(name))
        .replace("{{ code }}", html.escape(code))
        .replace("{{ expiryMinutes }}", str(minutes))
    )
    return plain, rendered


def request_password_reset(db: Session, username: str, email: str) -> None:
    """Responde siempre igual. El código solo se guarda si el correo salió."""
    user = _find_active_user(db, username, email)
    if user is None:
        return

    now = _now()
    recent = (
        db.query(PasswordResetCode)
        .filter(
            PasswordResetCode.user_id == user.id,
            PasswordResetCode.created_at >= now - timedelta(hours=1),
        )
        .count()
    )
    if recent >= MAX_REQUESTS_PER_HOUR:
        return

    code = f"{secrets.randbelow(10 ** CODE_DIGITS):0{CODE_DIGITS}d}"
    minutes = settings.password_reset_code_minutes
    _invalidate_open_codes(db, user.id, now)
    row = PasswordResetCode(
        user_id=user.id,
        code_hash=hash_password(code),
        expires_at=now + timedelta(minutes=minutes),
        attempts=0,
        created_at=now,
    )
    db.add(row)
    name = user.person.name if user.person and user.person.name else user.username
    plain, rendered = _render(name, code, minutes)
    try:
        send_email(
            to=user.email.strip(),
            subject="Código de recuperación de contraseña - Quasar",
            body=plain,
            html=rendered,
        )
    except Exception:
        db.rollback()
        logger.warning("No se envió el código de recuperación al usuario %s", user.id)
        return
    db.commit()
    logger.info("Código de recuperación enviado al usuario %s", user.id)


def confirm_password_reset(
    db: Session, username: str, email: str, code: str, new_password: str
) -> None:
    user = _find_active_user(db, username, email)
    now = _now()
    row = None
    if user is not None and code.isdigit() and len(code) == CODE_DIGITS:
        row = (
            db.query(PasswordResetCode)
            .filter(
                PasswordResetCode.user_id == user.id,
                PasswordResetCode.used_at.is_(None),
                PasswordResetCode.expires_at >= now,
            )
            .order_by(PasswordResetCode.id.desc())
            .first()
        )
    if row is None or row.attempts >= MAX_ATTEMPTS:
        raise InvalidResetCodeError(INVALID_CODE_MESSAGE)

    try:
        matches = verify_password(code, row.code_hash)
    except Exception:
        matches = False
    if not matches:
        row.attempts += 1
        if row.attempts >= MAX_ATTEMPTS:
            row.used_at = now
        db.commit()
        raise InvalidResetCodeError(INVALID_CODE_MESSAGE)

    user.password = hash_password(new_password)
    row.used_at = now
    _invalidate_open_codes(db, user.id, now)
    (
        db.query(RefreshToken)
        .filter(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .update({"revoked_at": now}, synchronize_session=False)
    )
    db.commit()
