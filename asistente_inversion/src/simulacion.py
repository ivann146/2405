"""Repite la simulación día por día con noticias y precios ya guardados.

Sirve para dos cosas:
- generar los datos de ejemplo de la interfaz (generar_demo.py), y
- el "laboratorio" de la interfaz: ¿qué habría pasado con otros parámetros?

Usa exactamente las mismas estrategias y la misma cartera que la corrida diaria real.
"""
from datetime import timedelta, timezone

import pandas as pd

import config as C
from cartera import Cartera
from estrategias import (Parametros, _a_fecha, estrategia_indice, estrategia_momentum,
                         estrategia_noticias, puntuacion_noticias)

NOMBRES_CARTERAS = ("noticias_ia", "momentum", "indice")
HORA_CIERRE_UTC = 21  # la BMV cierra a las 15:00 de la Ciudad de México (UTC-6)


def simular(evaluaciones, cierres, tickers, inicio=None, p=None,
            capital=C.CAPITAL_INICIAL, comision=C.COMISION, indice=C.INDICE):
    """Simula las 3 carteras desde `inicio` hasta la última fecha de `cierres`.

    Cada día solo se usan las noticias publicadas ANTES del cierre de ese día y los
    precios hasta ese día: no se mira el futuro.
    Regresa (historial, operaciones, carteras).
    """
    p = p or Parametros()
    evs = sorted(evaluaciones, key=lambda e: _a_fecha(e["fecha"]))
    for e in evs:
        e["_fecha"] = _a_fecha(e["fecha"])
    validos_todos = [t for t in tickers if t in cierres.columns]
    carteras = {n: Cartera(n, capital, comision) for n in NOMBRES_CARTERAS}
    historial, operaciones = [], []

    fechas = cierres.index if inicio is None else cierres.index[cierres.index >= pd.Timestamp(inicio)]
    i = 0
    for fecha in fechas:
        corte = pd.Timestamp(fecha).to_pydatetime().replace(tzinfo=timezone.utc) + timedelta(hours=HORA_CIERRE_UTC)
        while i < len(evs) and evs[i]["_fecha"] <= corte:
            i += 1
        precios = cierres.loc[fecha].dropna()
        validos = [t for t in validos_todos if t in precios.index]
        hasta_hoy = cierres.loc[:fecha, validos]

        puntos = puntuacion_noticias(evs[:i], ahora=corte, p=p)
        objetivos = {
            "noticias_ia": estrategia_noticias(puntos, list(carteras["noticias_ia"].posiciones), validos, p),
            "momentum": estrategia_momentum(hasta_hoy, validos, p),
            "indice": estrategia_indice(validos),
        }
        f = pd.Timestamp(fecha).date().isoformat()
        for nombre, cartera in carteras.items():
            objetivo, motivos = objetivos[nombre]
            operaciones += [{**o, "fecha": f} for o in cartera.rebalancear(objetivo, precios, motivos)]
            historial.append({"fecha": f, "cartera": nombre, "valor": round(cartera.valor(precios), 2),
                              "efectivo": round(cartera.efectivo, 2), "posiciones": len(cartera.posiciones),
                              "ipc": round(float(precios.get(indice, float("nan"))), 2)})

    for e in evs:
        e.pop("_fecha", None)
    return pd.DataFrame(historial), pd.DataFrame(operaciones), carteras
