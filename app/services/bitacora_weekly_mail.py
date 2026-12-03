"""Correo del sábado con el PDF de bitácora de la semana, uno por obra."""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import List, Optional, Sequence

from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.core.db_timezone import get_colombia_now
from app.core.permissions import is_super_user
from app.models import Obra, User
from app.services.informe_obra_pdf import InformeError, build_informe_pdf
from app.services.mail_service import MailNotConfiguredError, MailSendError, send_email, smtp_configured

logger = logging.getLogger(__name__)

MESES = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)
CLOSED = ("completed", "cancelled")


@dataclass
class WeeklyMailResult:
    start: date
    end: date
    recipients: List[str] = field(default_factory=list)
    attachments: List[str] = field(default_factory=list)
    failed: List[str] = field(default_factory=list)
    sent: bool = False
    reason: str = ""


def week_bounds(today: date) -> tuple[date, date]:
    """Lunes a sábado de la semana que contiene el día. Si aún no es sábado, corta hoy."""
    monday = today - timedelta(days=today.weekday())
    saturday = monday + timedelta(days=5)
    return monday, saturday if today >= saturday else today


def _span(start: date, end: date) -> str:
    if start.year == end.year and start.month == end.month:
        return f"{start.day} al {end.day} de {MESES[end.month - 1]} de {end.year}"
    if start.year == end.year:
        return (
            f"{start.day} de {MESES[start.month - 1]} al "
            f"{end.day} de {MESES[end.month - 1]} de {end.year}"
        )
    return (
        f"{start.day} de {MESES[start.month - 1]} de {start.year} al "
        f"{end.day} de {MESES[end.month - 1]} de {end.year}"
    )


def _recipients(db: Session) -> List[str]:
    users = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(User.is_active == 1)
        .all()
    )
    seen = set()
    emails: List[str] = []
    for user in users:
        if not is_super_user(user):
            continue
        email = (user.email or "").strip()
        key = email.lower()
        if "@" not in key or key in seen:
            continue
        seen.add(key)
        emails.append(email)
    return emails


def _obras(db: Session) -> List[Obra]:
    return (
        db.query(Obra)
        .filter(Obra.is_active == 1, Obra.status.notin_(CLOSED))
        .order_by(Obra.name.asc(), Obra.id.asc())
        .all()
    )


async def _pdfs(db: Session, obras: Sequence[Obra], start: date, end: date):
    files: List[tuple[str, bytes]] = []
    failed: List[str] = []
    for obra in obras:
        try:
            payload, filename = await build_informe_pdf(
                db,
                obra_id=obra.id,
                date_from=start,
                date_to=end,
                prepared_by="Quasar",
                public_origin="",
            )
        except InformeError as exc:
            logger.warning("Sin PDF de %s: %s", obra.name, exc)
            failed.append(f"{obra.name}: {exc}")
            continue
        except Exception:
            logger.exception("Falló el PDF de %s", obra.name)
            failed.append(f"{obra.name}: no se pudo armar el PDF")
            continue
        files.append((f"{obra.id}-{filename}", payload))
    return files, failed


def _body(start: date, end: date, obras: Sequence[Obra], files: Sequence[tuple[str, bytes]], failed: Sequence[str]) -> str:
    lines = [
        "Hola,",
        "",
        f"Este es el resumen de bitácora de la semana del {_span(start, end)}.",
        "Va un PDF por cada obra activa.",
        "",
    ]
    if files:
        lines.append("Adjuntos:")
        names = {obra.id: obra.name for obra in obras}
        for filename, payload in files:
            obra_id = filename.split("-", 1)[0]
            label = names.get(int(obra_id), filename) if obra_id.isdigit() else filename
            lines.append(f"- {label} ({filename}, {max(1, len(payload) // 1024)} KB)")
        lines.append("")
    else:
        lines.append("No hay PDF para adjuntar.")
        lines.append("")
    if failed:
        lines.append("Estas obras no pudieron incluirse:")
        lines.extend(f"- {item}" for item in failed)
        lines.append("")
    lines.append("Quasar")
    return "\n".join(lines)


def run_weekly_bitacora_mail(
    db: Session,
    *,
    today: Optional[date] = None,
    scheduled: bool = False,
    deliver: bool = True,
) -> WeeklyMailResult:
    day = today or get_colombia_now().date()
    start, end = week_bounds(day)
    result = WeeklyMailResult(start=start, end=end)
    if scheduled and not settings.bitacora_weekly_mail_enabled:
        result.reason = "desactivado"
        logger.info("Resumen semanal de bitácoras desactivado")
        return result

    result.recipients = _recipients(db)
    obras = _obras(db)
    files, result.failed = asyncio.run(_pdfs(db, obras, start, end))
    result.attachments = [name for name, _payload in files]
    if not deliver:
        result.reason = "sin-enviar"
        return result
    if not result.recipients:
        result.reason = "sin-destinatarios"
        logger.error("Ningún super admin activo tiene correo")
        return result
    if not smtp_configured():
        result.reason = "sin-smtp"
        logger.error("SMTP no configurado; no salió el resumen de bitácoras")
        return result

    subject = f"Bitácoras de la semana · {_span(start, end)}"
    try:
        send_email(
            to=result.recipients,
            subject=subject,
            body=_body(start, end, obras, files, result.failed),
            attachments=files,
        )
    except (MailNotConfiguredError, MailSendError) as exc:
        result.reason = "envio-fallido"
        logger.error("No salió el resumen de bitácoras: %s", exc)
        return result
    result.sent = True
    result.reason = "enviado"
    logger.info(
        "Resumen de bitácoras enviado a %s con %s PDF",
        ", ".join(result.recipients),
        len(files),
    )
    return result
