"""Cálculos para la interfaz: rendimiento, riesgo, acierto de la IA y costo promedio."""
import numpy as np
import pandas as pd

from estrategias import _a_fecha

DIAS_HABILES_ANIO = 252


def curvas(historial):
    """Tabla fechas x carteras con el valor de cada cartera."""
    h = historial.copy()
    h["valor"] = pd.to_numeric(h["valor"])
    return h.pivot_table(index="fecha", columns="cartera", values="valor").sort_index()


def riesgo(curva):
    """Rendimiento, volatilidad, peor caída y Sharpe de cada columna (sin tasa libre de riesgo)."""
    filas = []
    for col in curva.columns:
        v = curva[col].dropna()
        if len(v) < 2:
            continue
        r = v.pct_change().dropna()
        caida = (v / v.cummax() - 1).min()
        vol = r.std() * np.sqrt(DIAS_HABILES_ANIO)
        anual = (v.iloc[-1] / v.iloc[0]) ** (DIAS_HABILES_ANIO / max(len(r), 1)) - 1
        filas.append({"cartera": col, "rendimiento": v.iloc[-1] / v.iloc[0] - 1,
                      "volatilidad_anual": vol, "peor_caida": caida,
                      "sharpe": (r.mean() * DIAS_HABILES_ANIO) / vol if vol > 0 else np.nan,
                      "rendimiento_anualizado": anual})
    return pd.DataFrame(filas).set_index("cartera") if filas else pd.DataFrame()


def acierto(evaluaciones, precios, indice="^MXX", dias=5):
    """¿Las noticias calificadas como positivas (negativas) fueron seguidas de subidas (bajadas)?

    Para cada noticia de una emisora con impacto distinto de 0 se compara el precio del último
    cierre ANTES de la noticia con el de `dias` días hábiles después, descontando lo que hizo el IPC
    (rendimiento en exceso). Acierto = el signo del impacto coincide con el del rendimiento en exceso.
    """
    filas = []
    fechas = precios.index
    for ev in evaluaciones:
        t = ev["ticker"]
        imp = int(ev["impacto"])
        if t not in precios.columns or imp == 0:
            continue
        momento = pd.Timestamp(_a_fecha(ev["fecha"]).date())
        pos = fechas.searchsorted(momento, side="left") - 1   # último cierre antes del día de la noticia
        if pos < 0 or pos + dias >= len(fechas):
            continue
        p0, p1 = precios[t].iloc[pos], precios[t].iloc[pos + dias]
        if pd.isna(p0) or pd.isna(p1):
            continue
        rend = p1 / p0 - 1
        rend_ind = (precios[indice].iloc[pos + dias] / precios[indice].iloc[pos] - 1) if indice in precios else 0.0
        exceso = rend - rend_ind
        filas.append({**{k: ev.get(k) for k in ("fecha", "ticker", "titulo", "fuente", "razon", "enlace",
                                                  "analizador")},
                      "impacto": imp, "confianza": float(ev["confianza"]),
                      "rendimiento": rend, "exceso": exceso, "acierto": bool(np.sign(imp) == np.sign(exceso))})
    return pd.DataFrame(filas)


def costo_promedio(operaciones, cartera):
    """Costo promedio por acción de cada posición abierta (método de costo promedio)."""
    ops = operaciones[operaciones["cartera"] == cartera].sort_values("fecha", kind="stable")
    acciones, costo = {}, {}
    for _, o in ops.iterrows():
        t, n, pr = o["ticker"], int(o["acciones"]), float(o["precio"])
        if o["tipo"] == "COMPRA":
            total = acciones.get(t, 0) * costo.get(t, 0) + n * pr
            acciones[t] = acciones.get(t, 0) + n
            costo[t] = total / acciones[t]
        else:
            acciones[t] = acciones.get(t, 0) - n
            if acciones[t] <= 0:
                acciones.pop(t, None)
                costo.pop(t, None)
    return costo
