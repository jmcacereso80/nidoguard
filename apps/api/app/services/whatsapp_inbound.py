"""Lectura de los mensajes de WhatsApp que llegan por webhook (WasenderAPI). Solo lee: no guarda ni contesta nada todavia.
La forma exacta del aviso de WasenderAPI no esta verificada contra la cuenta real, asi que el lector acepta varias formas
(anidada, plana o con 'messageBody'). Si una forma real no se lee, se ve en el log y se captura con WHATSAPP_CAPTURE_FILE."""
import re
from dataclasses import dataclass

from .providers import to_e164_mx


@dataclass
class Incoming:
    number: str  # E.164 de Mexico: +52 y 10 digitos
    text: str
    id: str | None


def _jid_number(jid) -> str | None:
    if not jid:
        return None
    jid = str(jid)
    if any(x in jid for x in ("@g.us", "@broadcast", "@newsletter")):
        return None  # grupos, difusiones y canales
    return to_e164_mx(jid.split("@")[0].split(":")[0])


def parse_incoming(payload) -> Incoming | None:
    """Devuelve el mensaje personal recibido, o None si es otra cosa: salientes, grupos, reacciones, estados de entrega."""
    if not isinstance(payload, dict):
        return None
    event = str(payload.get("event") or payload.get("type") or "")
    if event and "received" not in event and event != "messages.upsert":
        return None
    data = payload.get("data", payload)
    if not isinstance(data, dict):
        return None
    msg = data.get("messages")
    if msg is None:
        inner = data.get("message")
        msg = inner if isinstance(inner, dict) and ("key" in inner or "messageBody" in inner) else data
    if isinstance(msg, list):
        msg = msg[0] if msg else None
    if not isinstance(msg, dict):
        return None
    key = msg.get("key") if isinstance(msg.get("key"), dict) else {}
    if key.get("fromMe") is True or msg.get("fromMe") is True:
        return None
    number = None
    for cand in (key.get("cleanedSenderPn"), key.get("senderPn"), key.get("cleanedParticipantPn"), key.get("remoteJid"), msg.get("from"), msg.get("sender")):
        number = _jid_number(cand)
        if number:
            break
    body = msg.get("message") if isinstance(msg.get("message"), dict) else {}
    text = msg.get("messageBody") or msg.get("body") or msg.get("text") or body.get("conversation") or (body.get("extendedTextMessage") or {}).get("text")
    if not number or not isinstance(text, str) or not text.strip():
        return None
    return Incoming(number=number, text=text.strip()[:2000], id=str(key.get("id") or msg.get("id") or "") or None)


def mask(number: str) -> str:
    """Para el log: nunca el numero completo."""
    return re.sub(r"\d(?=\d{4})", "*", number)
