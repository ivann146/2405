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


# Para decir "difícil que sea suerte" se pide 99% (no 95%): como compiten 5 estrategias, con 95%
# habría ~23% de probabilidad de que al menos una lo pareciera por puro azar; con 99%, ~5%.
CONFIANZA_EXIGIDA = 0.99
Z_EXIGIDA = 2.33  # valor de la normal para 99% de una cola


def suerte_o_habilidad(valores, referencia, n_remuestreos=5000, bloque=5, semilla=7):
    """¿La diferencia entre una cartera y su referencia puede ser pura suerte?

    Usa un *bootstrap por bloques*: toma los rendimientos diarios de la diferencia
    (cartera menos referencia), arma miles de "historias alternativas" juntando al azar
    bloques de `bloque` días seguidos (para respetar rachas), y cuenta en cuántas la
    cartera le sigue ganando a la referencia. Ese porcentaje es la "confianza".

    También estima cuántos días de datos harían falta para que la ventaja observada,
    si se mantiene igual, sea estadísticamente clara (con CONFIANZA_EXIGIDA).
    """
    df = pd.concat([valores, referencia], axis=1).dropna()
    r = df.pct_change().dropna()
    d = (r.iloc[:, 0] - r.iloc[:, 1]).to_numpy()
    n = len(d)
    res = {"dias": n}
    if n < 2:
        return res
    res["exceso_total"] = (df.iloc[-1, 0] / df.iloc[0, 0]) / (df.iloc[-1, 1] / df.iloc[0, 1]) - 1
    media, desv = d.mean(), d.std(ddof=1)
    res["exceso_anual"] = media * DIAS_HABILES_ANIO

    rng = np.random.default_rng(semilla)
    b = bloque if n >= 2 * bloque else 1
    n_bloques = int(np.ceil(n / b))
    inicios = rng.integers(0, n - b + 1, size=(n_remuestreos, n_bloques))
    idx = (inicios[:, :, None] + np.arange(b)).reshape(n_remuestreos, -1)[:, :n]
    medias = d[idx].mean(axis=1)
    res["confianza"] = float((medias > 0).mean())
    res["ic_bajo"], res["ic_alto"] = (np.percentile(medias, [5, 95]) * DIAS_HABILES_ANIO).tolist()

    if media > 0 and desv > 0:
        necesarios = int(np.ceil((Z_EXIGIDA * desv / media) ** 2))
        res["dias_necesarios"] = necesarios
        res["dias_faltan"] = max(0, necesarios - n)
    return res


def veredicto(res, minimo_dias=20, dias_firmes=60):
    """Traduce el resultado a (ícono, título, explicación) en lenguaje simple."""
    n = res.get("dias", 0)
    if n < minimo_dias:
        return ("⏳", "Muy pocos días",
                f"Solo hay {n} días de datos. Con tan poco, cualquier diferencia es ruido: hacen falta al menos "
                f"{minimo_dias} para empezar a opinar.")
    conf = res["confianza"]
    if res["exceso_anual"] <= 0:
        return ("📉", "Va perdiendo",
                f"Le va peor que la referencia ({res['exceso_total']:+.1%}). Con estos datos no hay señal de "
                f"habilidad.")
    faltan = res.get("dias_faltan")
    extra = ""
    if faltan:
        extra = (f" Si la ventaja se mantuviera igual, harían falta unos **{faltan:,} días hábiles más** "
                 f"(≈ {faltan / 21:.0f} meses) para que fuera clara.")
    if conf < 0.80:
        return ("🎲", "Probablemente suerte",
                f"Va ganando ({res['exceso_total']:+.1%}), pero solo en {conf:.0%} de las historias "
                f"alternativas sigue ganando. Eso pasa seguido por puro azar.{extra}")
    if conf < CONFIANZA_EXIGIDA or n < dias_firmes:
        return ("🤔", "Hay indicios, pero aún no es concluyente",
                f"Va ganando ({res['exceso_total']:+.1%}) y en {conf:.0%} de las historias alternativas sigue "
                f"ganando. Es prometedor, pero todavía podría ser suerte.{extra}")
    return ("✅", "Difícil que sea solo suerte",
            f"Va ganando ({res['exceso_total']:+.1%}) y en {conf:.0%} de las historias alternativas sigue "
            f"ganando, con {n} días de datos.")
