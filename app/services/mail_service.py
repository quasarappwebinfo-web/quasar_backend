"""Envío de correo por SMTP."""
import logging
import smtplib
from email.message import EmailMessage
from typing import Sequence

from app.config import settings

logger = logging.getLogger(__name__)


class MailNotConfiguredError(Exception):
    pass


class MailSendError(Exception):
    pass


def _transport() -> tuple[str, str, int, str, str, bool, bool]:
    """Remitente, host, puerto, usuario, clave, STARTTLS, SSL."""
    address = (settings.gmail_address or "").strip()
    password = (settings.gmail_application_password or "").replace(" ", "").strip()
    if address and password:
        return address, "smtp.gmail.com", 587, address, password, True, False
    return (
        (settings.smtp_from or "").strip(),
        (settings.smtp_host or "").strip(),
        settings.smtp_port,
        (settings.smtp_username or "").strip(),
        settings.smtp_password or "",
        settings.smtp_starttls,
        settings.smtp_use_ssl,
    )


def smtp_configured() -> bool:
    sender, host, *_rest = _transport()
    return bool(sender and host)


def send_email(
    *,
    to: str | Sequence[str],
    subject: str,
    body: str,
    html: str | None = None,
    attachments: Sequence[tuple[str, bytes]] | None = None,
) -> None:
    if not smtp_configured():
        raise MailNotConfiguredError("SMTP no configurado")
    sender, host, port, username, password, starttls, use_ssl = _transport()
    recipients = [to] if isinstance(to, str) else [item.strip() for item in to if item and item.strip()]
    if not recipients:
        raise MailSendError("El correo no tiene destinatarios")
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = ", ".join(recipients)
    message.set_content(body)
    if html:
        message.add_alternative(html, subtype="html")
    for filename, payload in attachments or ():
        message.add_attachment(
            payload,
            maintype="application",
            subtype="pdf",
            filename=filename,
        )
    try:
        if use_ssl:
            server = smtplib.SMTP_SSL(host, port, timeout=60)
        else:
            server = smtplib.SMTP(host, port, timeout=60)
        with server:
            server.ehlo()
            if starttls and not use_ssl:
                server.starttls()
                server.ehlo()
            if username:
                server.login(username, password)
            server.send_message(message)
    except MailNotConfiguredError:
        raise
    except Exception as exc:
        logger.warning("No se pudo enviar el correo: %s", exc)
        raise MailSendError("No se pudo enviar el correo") from exc
