"""Estrategias que deciden la cartera objetivo.

- noticias_ia: la estrategia principal. Combina las noticias analizadas por la IA.
- momentum:    control SIN noticias (solo precios), para saber si las noticias aportan algo.
- indice:      control pasivo: replica al IPC comprando todas las emisoras por igual.

Los parámetros vienen en un objeto `Parametros`; por defecto se toman de config.py.
El laboratorio de la interfaz gráfica crea otros `Parametros` para probar variantes.
"""
import math
from dataclasses import dataclass
from datetime import datetime, timezone

import config as C


@dataclass
class Parametros:
    max_posiciones: int = C.MAX_POSICIONES
    peso_maximo: float = C.PESO_MAXIMO
    umbral_compra: float = C.UMBRAL_COMPRA
    umbral_venta: float = C.UMBRAL_VENTA
    dias_vida_noticia: float = C.DIAS_VIDA_NOTICIA
    peso_mercado: float = 0.5
    dias_momentum: int = 60


def _a_fecha(valor):
    if isinstance(valor, datetime):
        return valor if valor.tzinfo else valor.replace(tzinfo=timezone.utc)
    f = datetime.fromisoformat(str(valor))
    return f if f.tzinfo else f.replace(tzinfo=timezone.utc)


def puntuacion_noticias(evaluaciones, ahora=None, p=None):
    """Calcula el "tono" de las noticias recientes de cada emisora, de -2 a +2.

    Es un promedio ponderado del impacto de cada noticia. El peso de una noticia es
    su confianza × decaimiento (el decaimiento reduce el peso a la mitad cada
    `dias_vida_noticia` días). Las noticias neutras (impacto 0) también cuentan y
    "diluyen" a las demás. Se usa promedio, y no suma, para que una empresa con
    muchas noticias no gane puntos solo por volumen.
    Las noticias del mercado en general ("MERCADO") se suman a todas las emisoras
    multiplicadas por `peso_mercado`.
    Regresa {ticker: (puntuación, [noticias que más influyeron])}.
    """
    p = p or Parametros()
    ahora = ahora or datetime.now(timezone.utc)
    suma, pesos, detalle = {}, {}, {}
    for ev in evaluaciones:
        edad = (ahora - _a_fecha(ev["fecha"])).total_seconds() / 86400
        if edad < 0 or edad > 6 * p.dias_vida_noticia:
            continue
        # Peso mínimo de 0.05 para que noticias de baja confianza cuenten un poco.
        peso = max(float(ev["confianza"]), 0.05) * math.pow(0.5, edad / p.dias_vida_noticia)
        t = ev["ticker"]
        suma[t] = suma.get(t, 0.0) + int(ev["impacto"]) * peso
        pesos[t] = pesos.get(t, 0.0) + peso
        detalle.setdefault(t, []).append((int(ev["impacto"]) * peso, ev))
    puntos = {t: suma[t] / pesos[t] for t in suma}

    mercado = puntos.pop("MERCADO", 0.0)
    detalle_mercado = detalle.pop("MERCADO", [])
    resultado = {}
    for t in set(puntos) | set(detalle):
        notas = sorted(detalle.get(t, []), key=lambda x: -abs(x[0]))[:3]
        resultado[t] = (puntos.get(t, 0.0) + p.peso_mercado * mercado, [ev for _, ev in notas])
    resultado["_MERCADO"] = (mercado, [ev for _, ev in sorted(detalle_mercado, key=lambda x: -abs(x[0]))[:3]])
    return resultado


def estrategia_noticias(puntos, posiciones_actuales, tickers_validos, p=None):
    """Compra las emisoras con mejores noticias; vende las que tienen noticias malas.

    - Se mantiene una posición mientras su puntuación no baje de `umbral_venta`.
    - Se compran nuevas emisoras con puntuación >= `umbral_compra`, de mayor a menor.
    - Máximo `max_posiciones` emisoras, pesos iguales con tope `peso_maximo`. Lo demás queda en efectivo.
    """
    p = p or Parametros()
    mercado = puntos.get("_MERCADO", (0.0, []))[0]

    def pts(t):
        return puntos.get(t, (p.peso_mercado * mercado, []))[0]

    motivos = {}
    conservar = []
    for t in posiciones_actuales:
        if pts(t) <= p.umbral_venta:
            motivos[t] = f"Noticias negativas (puntuación {pts(t):+.2f})"
        else:
            conservar.append(t)

    candidatos = sorted((t for t in tickers_validos if t not in conservar and pts(t) >= p.umbral_compra),
                        key=pts, reverse=True)
    nuevas = candidatos[: max(0, p.max_posiciones - len(conservar))]
    for t in nuevas:
        motivos[t] = f"Noticias positivas (puntuación {pts(t):+.2f})"

    elegidas = conservar + nuevas
    if not elegidas:
        return {}, motivos
    peso = min(p.peso_maximo, 1.0 / len(elegidas))
    return {t: peso for t in elegidas}, motivos


def estrategia_momentum(cierres, tickers_validos, p=None):
    """Control sin noticias: compra las emisoras que más subieron en los últimos `dias_momentum` días hábiles."""
    p = p or Parametros()
    dias = p.dias_momentum
    if len(cierres) <= dias:
        return {}, {}
    rend = (cierres.iloc[-1] / cierres.iloc[-1 - dias] - 1).dropna()
    rend = rend[[t for t in rend.index if t in tickers_validos]]
    mejores = rend[rend > 0].sort_values(ascending=False).head(p.max_posiciones)
    if mejores.empty:
        return {}, {}
    peso = min(p.peso_maximo, 1.0 / len(mejores))
    return ({t: peso for t in mejores.index},
            {t: f"Subió {r:+.1%} en {dias} días" for t, r in mejores.items()})


def estrategia_indice(tickers_validos):
    """Control pasivo: todas las emisoras con el mismo peso."""
    tickers = list(tickers_validos)
    return {t: 1.0 / len(tickers) for t in tickers}, {}
