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
from macro import estrategia_macro, senales_macro

NOMBRES_CARTERAS = ("noticias_ia", "momentum", "indice", "macro", "ml", "ml_noticias")
HORA_CIERRE_UTC = 21  # la BMV cierra a las 15:00 de la Ciudad de México (UTC-6)


def simular(evaluaciones, cierres, tickers, inicio=None, p=None,
            capital=C.CAPITAL_INICIAL, comision=C.COMISION, indice=C.INDICE, carteras=NOMBRES_CARTERAS,
            registro_probs=None):
    """Simula las carteras indicadas desde `inicio` hasta la última fecha de `cierres`.

    "macro" usa el S&P 500 del día en lugar de los futuros de la noche (aproximación).
    "ml" se reentrena cada ML_DIAS_REBALANCEO días con la historia hasta ese día (es lento).

    Cada día solo se usan las noticias publicadas ANTES del cierre de ese día y los
    precios hasta ese día: no se mira el futuro.
    Regresa (historial, operaciones, carteras).
    """
    p = p or Parametros()
    evs = sorted(evaluaciones, key=lambda e: _a_fecha(e["fecha"]))
    for e in evs:
        e["_fecha"] = _a_fecha(e["fecha"])
    validos_todos = [t for t in tickers if t in cierres.columns]
    nombres = carteras
    carteras = {n: Cartera(n, capital, comision) for n in nombres}
    dia_ml, probs = 0, {}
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
        objetivos = {}
        if "noticias_ia" in carteras:
            objetivos["noticias_ia"] = estrategia_noticias(puntos, list(carteras["noticias_ia"].posiciones),
                                                           validos, p)
        if "momentum" in carteras:
            objetivos["momentum"] = estrategia_momentum(hasta_hoy, validos, p)
        if "indice" in carteras:
            objetivos["indice"] = estrategia_indice(validos)
        if "macro" in carteras:
            todo = cierres.loc[:fecha]
            obj, mot, _ = estrategia_macro(todo, validos, senales_macro(todo), p.max_posiciones)
            objetivos["macro"] = (obj, mot)
        if "ml" in carteras or "ml_noticias" in carteras:
            from ml import entrenar_y_predecir, estrategia_ml, estrategia_ml_noticias  # scikit-learn solo si se usa
            if dia_ml % C.ML_DIAS_REBALANCEO == 0:
                probs, _ = entrenar_y_predecir(cierres.loc[:fecha], validos, evaluar=False)
                if probs and "ml" in carteras:
                    objetivos["ml"] = estrategia_ml(probs, validos, p.max_posiciones)
                if probs and registro_probs is not None:
                    registro_probs += [{"fecha": pd.Timestamp(fecha).date().isoformat(), "ticker": t, "prob": v}
                                       for t, v in probs.items()]
            if probs and "ml_noticias" in carteras:  # el bono de noticias se actualiza todos los días
                obj, mot, _ = estrategia_ml_noticias(probs, puntos, validos, p.max_posiciones)
                objetivos["ml_noticias"] = (obj, mot)
            dia_ml += 1
        f = pd.Timestamp(fecha).date().isoformat()
        for nombre, cartera in carteras.items():
            if nombre in objetivos:  # si el modelo no decide hoy, conserva sus posiciones
                objetivo, motivos = objetivos[nombre]
                operaciones += [{**o, "fecha": f} for o in cartera.rebalancear(objetivo, precios, motivos)]
            historial.append({"fecha": f, "cartera": nombre, "valor": round(cartera.valor(precios), 2),
                              "efectivo": round(cartera.efectivo, 2), "posiciones": len(cartera.posiciones),
                              "ipc": round(float(precios.get(indice, float("nan"))), 2)})

    for e in evs:
        e.pop("_fecha", None)
    return pd.DataFrame(historial), pd.DataFrame(operaciones), carteras
