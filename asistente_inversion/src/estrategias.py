"""Estrategias que deciden la cartera objetivo.

- noticias_ia: la estrategia principal. Combina las noticias analizadas por la IA.
- momentum:    control SIN noticias (solo precios), para saber si las noticias aportan algo.
- indice:      control pasivo: replica al IPC comprando todas las emisoras por igual.
"""
import math
from datetime import datetime, timezone

import pandas as pd

from config import (DIAS_VIDA_NOTICIA, MAX_POSICIONES, PESO_MAXIMO,
                    UMBRAL_COMPRA, UMBRAL_VENTA)


def puntuacion_noticias(evaluaciones, ahora=None):
    """Calcula el "tono" de las noticias recientes de cada emisora, de -2 a +2.

    Es un promedio ponderado del impacto de cada noticia. El peso de una noticia es
    su confianza × decaimiento (el decaimiento reduce el peso a la mitad cada
    DIAS_VIDA_NOTICIA días). Las noticias neutras (impacto 0) también cuentan y
    "diluyen" a las demás. Se usa promedio, y no suma, para que una empresa con
    muchas noticias no gane puntos solo por volumen.
    Las noticias del mercado en general ("MERCADO") se suman a todas las emisoras con la mitad de peso.
    Regresa {ticker: (puntuación, [noticias que más influyeron])}.
    """
    ahora = ahora or datetime.now(timezone.utc)
    suma, pesos, detalle = {}, {}, {}
    for ev in evaluaciones:
        edad = (ahora - datetime.fromisoformat(ev["fecha"])).total_seconds() / 86400
        if edad < 0 or edad > 6 * DIAS_VIDA_NOTICIA:
            continue
        # Peso mínimo de 0.05 para que noticias de baja confianza cuenten un poco.
        peso = max(ev["confianza"], 0.05) * math.pow(0.5, edad / DIAS_VIDA_NOTICIA)
        t = ev["ticker"]
        suma[t] = suma.get(t, 0.0) + ev["impacto"] * peso
        pesos[t] = pesos.get(t, 0.0) + peso
        detalle.setdefault(t, []).append((ev["impacto"] * peso, ev))
    puntos = {t: suma[t] / pesos[t] for t in suma}

    mercado = puntos.pop("MERCADO", 0.0)
    detalle_mercado = detalle.pop("MERCADO", [])
    resultado = {}
    for t in set(puntos) | set(detalle):
        notas = sorted(detalle.get(t, []), key=lambda x: -abs(x[0]))[:3]
        resultado[t] = (puntos.get(t, 0.0) + 0.5 * mercado, [ev for _, ev in notas])
    resultado["_MERCADO"] = (mercado, [ev for _, ev in sorted(detalle_mercado, key=lambda x: -abs(x[0]))[:3]])
    return resultado


def estrategia_noticias(puntos, posiciones_actuales, tickers_validos):
    """Compra las emisoras con mejores noticias; vende las que tienen noticias malas.

    - Se mantiene una posición mientras su puntuación no baje de UMBRAL_VENTA.
    - Se compran nuevas emisoras con puntuación >= UMBRAL_COMPRA, de mayor a menor.
    - Máximo MAX_POSICIONES emisoras, pesos iguales con tope PESO_MAXIMO. Lo demás queda en efectivo.
    """
    mercado = puntos.get("_MERCADO", (0.0, []))[0]
    def pts(t):
        return puntos.get(t, (0.5 * mercado, []))[0]

    motivos = {}
    conservar = []
    for t in posiciones_actuales:
        if pts(t) <= UMBRAL_VENTA:
            motivos[t] = f"Noticias negativas (puntuación {pts(t):+.2f})"
        else:
            conservar.append(t)

    candidatos = sorted((t for t in tickers_validos if t not in conservar and pts(t) >= UMBRAL_COMPRA),
                        key=pts, reverse=True)
    nuevas = candidatos[: max(0, MAX_POSICIONES - len(conservar))]
    for t in nuevas:
        motivos[t] = f"Noticias positivas (puntuación {pts(t):+.2f})"

    elegidas = conservar + nuevas
    if not elegidas:
        return {}, motivos
    peso = min(PESO_MAXIMO, 1.0 / len(elegidas))
    return {t: peso for t in elegidas}, motivos


def estrategia_momentum(cierres, tickers_validos, dias=60):
    """Control sin noticias: compra las emisoras que más subieron en los últimos `dias` días hábiles."""
    if len(cierres) <= dias:
        return {}, {}
    rend = (cierres.iloc[-1] / cierres.iloc[-1 - dias] - 1).dropna()
    rend = rend[[t for t in rend.index if t in tickers_validos]]
    mejores = rend[rend > 0].sort_values(ascending=False).head(MAX_POSICIONES)
    if mejores.empty:
        return {}, {}
    peso = min(PESO_MAXIMO, 1.0 / len(mejores))
    return ({t: peso for t in mejores.index},
            {t: f"Subió {r:+.1%} en {dias} días" for t, r in mejores.items()})


def estrategia_indice(tickers_validos):
    """Control pasivo: todas las emisoras con el mismo peso."""
    tickers = list(tickers_validos)
    return {t: 1.0 / len(tickers) for t in tickers}, {}
