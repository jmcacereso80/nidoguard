"""Busca el WhatsApp de un tecnico en su propio sitio web. Regla de NidoGuard: solo se le escribe por WhatsApp si SU PAGINA lo dice
explicitamente (un enlace de WhatsApp o un telefono marcado como WhatsApp). Si no, se le llama.
Se guarda el numero, la pagina donde se encontro y cuando, para poder mostrar de donde salio.

Los sitios vienen del mapa (datos de terceros): se leen con cuidado. Solo http/https, no se entra a direcciones internas
(proteccion SSRF), no se siguen mas de 3 redirecciones, se lee como maximo 500 KB y todo tiene tiempo limite."""
import html as htmllib
import ipaddress
import logging
import re
import socket
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout, as_completed
from datetime import datetime, timedelta, timezone
from typing import Callable
from urllib.parse import urljoin, urlparse

import httpx
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import ServiceProvider
from .providers import to_e164_mx

log = logging.getLogger("nidoguard.whatsapp")
Fetcher = Callable[[str], str | None]

MAX_BYTES = 500_000
TIMEOUT_S = 4.0
OVERALL_S = 10.0
WORKERS = 6

_LINK = re.compile(r"(?:wa\.me/|api\.whatsapp\.com/send/?\?(?:[^\"'\s<>]*?&)?phone=|web\.whatsapp\.com/send/?\?(?:[^\"'\s<>]*?&)?phone=|whatsapp://send/?\?(?:[^\"'\s<>]*?&)?phone=)\+?(\d{10,15})", re.I)
_TEXT = re.compile(r"whats\s?app\b[^0-9+<>]{0,25}(\+?\d[\d\s().-]{8,18}\d)", re.I)
_TEXT_AFTER = re.compile(r"(\+?\d[\d\s().-]{8,18}\d)\s{0,3}(?:\(|-|–|:)?\s{0,3}(?:v[ií]a |por )?whats\s?app\b", re.I)
_NEG = re.compile(r"(no\s+(?:tenemos|contamos|atendemos|usamos|manejamos)[^.<>]{0,40}whats\s?app|sin\s+whats\s?app)", re.I)
_CONTACT = re.compile(r"""href=["']([^"']*contact[^"']*)["']""", re.I)


def _public_host(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            return False
    return bool(infos)


def safe_url(url: str) -> bool:
    u = urlparse(url)
    return u.scheme in ("http", "https") and bool(u.hostname) and _public_host(u.hostname)


def default_fetch(url: str) -> str | None:
    """Lee una pagina publica. Devuelve None si no se puede o si no es seguro."""
    cur = url if "://" in url else "http://" + url
    try:
        with httpx.Client(follow_redirects=False, timeout=TIMEOUT_S, headers={"User-Agent": "NidoGuardBot/1.0 (+https://nidoguard.com)"}) as c:
            for _ in range(4):
                if not safe_url(cur):
                    return None
                with c.stream("GET", cur) as r:
                    if r.is_redirect:
                        cur = urljoin(cur, r.headers.get("location", ""))
                        continue
                    if r.status_code != 200 or "html" not in r.headers.get("content-type", "html").lower():
                        return None
                    buf = b""
                    for chunk in r.iter_bytes():
                        buf += chunk
                        if len(buf) >= MAX_BYTES:
                            break
                    return buf[:MAX_BYTES].decode(r.encoding or "utf-8", errors="replace")
    except Exception:
        return None
    return None


def extract(page_html: str) -> tuple[str | None, str]:
    """(numero E.164, como se encontro: 'enlace' | 'texto') de una pagina. Si hay mas de un numero distinto, no se adivina: devuelve None."""
    text = htmllib.unescape(page_html)
    if _NEG.search(text):
        return None, "niega"
    links = {to_e164_mx(m) for m in _LINK.findall(text)} - {None}
    if len(links) == 1:
        return next(iter(links)), "enlace"
    if len(links) > 1:
        return None, "ambiguo"
    plain = re.sub(r"<[^>]+>", " ", text)
    nums = {to_e164_mx(m) for m in _TEXT.findall(plain)} | {to_e164_mx(m) for m in _TEXT_AFTER.findall(plain)}
    nums.discard(None)
    if len(nums) == 1:
        return next(iter(nums)), "texto"
    return None, "ambiguo" if nums else "sin_dato"


def find(website: str, fetch: Fetcher = default_fetch) -> tuple[str | None, str | None]:
    """(numero, pagina donde se encontro) leyendo la pagina principal y, si hay, la de contacto."""
    site = website if "://" in website else "http://" + website
    home = fetch(site)
    if not home:
        return None, None
    num, how = extract(home)
    if num or how in ("niega", "ambiguo"):
        return (num, site) if num else (None, None)
    host = urlparse(site).netloc
    for m in _CONTACT.findall(htmllib.unescape(home)):
        url = urljoin(site, m)
        if urlparse(url).netloc != host or url.rstrip("/") == site.rstrip("/"):
            continue
        page = fetch(url)
        if page:
            num, how = extract(page)
            if num:
                return num, url
        break  # una sola pagina extra
    return None, None


def enrich(db: Session, providers: list[ServiceProvider], fetch: Fetcher = default_fetch, now: datetime | None = None) -> int:
    """Revisa el sitio de los tecnicos que aun no se han revisado (o hace mucho), en paralelo y con tiempo limite.
    No hace commit. Devuelve cuantos tienen WhatsApp publicado."""
    now = now or datetime.now(timezone.utc)
    ttl = timedelta(days=get_settings().whatsapp_site_ttl_days)
    todo = [p for p in providers if p.website and (p.whatsapp_checked_at is None or now - p.whatsapp_checked_at > ttl)]
    if not todo:
        return sum(1 for p in providers if p.whatsapp_e164)
    results: dict = {}
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futures = {ex.submit(find, p.website, fetch): p.id for p in todo}
        try:
            for f in as_completed(futures, timeout=OVERALL_S):
                try:
                    results[futures[f]] = f.result()
                except Exception:
                    results[futures[f]] = (None, None)
        except FutureTimeout:
            log.warning("WhatsApp: se agoto el tiempo revisando sitios (%s de %s)", len(results), len(todo))
        for f in futures:
            f.cancel()
    for p in todo:
        if p.id not in results:
            continue  # no alcanzo a revisarse: se intenta la proxima vez
        num, url = results[p.id]
        p.whatsapp_e164, p.whatsapp_source_url, p.whatsapp_checked_at = num, url if num else None, now
    return sum(1 for p in providers if p.whatsapp_e164)
