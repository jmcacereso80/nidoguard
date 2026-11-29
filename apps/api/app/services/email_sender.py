"""Envio de correo detras de una interfaz: EmailSender. 'fake' guarda en memoria y no envia nada (pruebas y desarrollo);
'smtp' usa el SMTP autenticado de Cloudflare Email Service (smtp.mx.cloudflare.net:465, usuario api_token, contrasena = token de Cloudflare)."""
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage as MimeMessage
from email.utils import formataddr, parseaddr
from typing import Protocol

from ..config import get_settings


@dataclass
class Attachment:
    filename: str
    content: bytes
    mime: str = "application/octet-stream"


@dataclass
class OutMessage:
    to: str
    subject: str
    html: str
    text: str
    headers: dict[str, str] = field(default_factory=dict)
    attachments: list[Attachment] = field(default_factory=list)


class EmailSender(Protocol):
    name: str

    def send(self, msg: OutMessage) -> str | None:
        """Envia y devuelve un id del proveedor si lo hay. Lanza una excepcion si no se pudo."""


class FakeSender:
    """No envia nada. `SENT` queda en memoria para que las pruebas lo revisen."""
    name = "fake"
    SENT: list[OutMessage] = []

    def send(self, msg: OutMessage) -> str | None:
        FakeSender.SENT.append(msg)
        return None


def to_mime(msg: OutMessage) -> MimeMessage:
    s = get_settings()
    m = MimeMessage()
    m["From"] = s.email_from
    m["To"] = msg.to
    m["Subject"] = msg.subject
    if s.email_reply_to:
        m["Reply-To"] = s.email_reply_to
    for k, v in msg.headers.items():
        m[k] = v
    m.set_content(msg.text)
    m.add_alternative(msg.html, subtype="html")
    for a in msg.attachments:
        main, _, sub = a.mime.partition("/")
        m.add_attachment(a.content, maintype=main or "application", subtype=sub or "octet-stream", filename=a.filename)
    return m


class SmtpSender:
    """Cloudflare Email Service por SMTP autenticado. El remitente debe estar en un dominio verificado de Cloudflare (SPF y DKIM)."""
    name = "smtp"

    def send(self, msg: OutMessage) -> str | None:
        s = get_settings()
        if not s.cloudflare_api_token:
            raise RuntimeError("Falta CLOUDFLARE_API_TOKEN para enviar correo")
        mime = to_mime(msg)
        sender = parseaddr(s.email_from)[1]
        with smtplib.SMTP_SSL(s.email_smtp_host, s.email_smtp_port, context=ssl.create_default_context(), timeout=20) as smtp:
            smtp.login(s.email_smtp_user, s.cloudflare_api_token)
            smtp.send_message(mime, from_addr=sender, to_addrs=[msg.to])
        return mime["Message-ID"]


def get_sender() -> EmailSender:
    return SmtpSender() if get_settings().email_provider == "smtp" else FakeSender()


def from_display() -> str:
    name, addr = parseaddr(get_settings().email_from)
    return formataddr((name, addr))
