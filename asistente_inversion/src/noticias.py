"""Lectura de noticias desde Google Noticias (RSS, en español de México)."""
import hashlib
import html
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

URL_RSS = "https://news.google.com/rss/search?q={q}&hl=es-419&gl=MX&ceid=MX:es-419"


def _limpiar(texto):
    texto = html.unescape(texto or "")
    return re.sub(r"<[^>]+>", " ", texto).strip()


def buscar_noticias(consulta, dias=2, maximo=10):
    """Busca noticias recientes. Regresa una lista de diccionarios."""
    q = urllib.parse.quote(f"{consulta} when:{dias}d")
    req = urllib.request.Request(URL_RSS.format(q=q), headers={"User-Agent": "Mozilla/5.0 (asistente-inversion)"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raiz = ET.fromstring(resp.read())

    noticias = []
    for item in raiz.iter("item"):
        titulo = _limpiar(item.findtext("title"))
        fuente = _limpiar(item.findtext("source"))
        # Google agrega " - Fuente" al final del título; lo quitamos.
        if fuente and titulo.endswith(" - " + fuente):
            titulo = titulo[: -len(fuente) - 3]
        try:
            fecha = parsedate_to_datetime(item.findtext("pubDate")).astimezone(timezone.utc)
        except (TypeError, ValueError):
            fecha = datetime.now(timezone.utc)
        enlace = item.findtext("link") or ""
        noticias.append({
            "id": hashlib.sha1((titulo + fuente).encode()).hexdigest()[:16],
            "fecha": fecha.isoformat(timespec="minutes"),
            "titulo": titulo,
            "fuente": fuente,
            "resumen": _limpiar(item.findtext("description"))[:400],
            "enlace": enlace,
        })
        if len(noticias) >= maximo:
            break
    return noticias
