"""Cartera de machine learning.

Un modelo (Gradient Boosting de scikit-learn) aprende de ~3 años de historia a estimar la
PROBABILIDAD de que cada acción le gane al IPC en los próximos ML_HORIZONTE días hábiles.

Variables que usa (todas calculadas solo con datos hasta el día de la decisión):
- De la acción: rendimiento de 1, 5, 20 y 60 días, volatilidad, RSI, distancia a sus promedios
  de 50 y 200 días, y si es exportadora.
- Del mercado: rendimiento del IPC y del S&P 500, cambio del dólar y nivel del VIX.

Para no engañarse, el modelo se evalúa con los últimos ~6 meses que NO vio al entrenar
("prueba fuera de muestra"), y esas métricas se guardan junto con cada decisión.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import accuracy_score, roc_auc_score

import config as C

DIAS_PRUEBA = 126   # ~6 meses de bolsa para la prueba fuera de muestra
VARIABLES = ["r1", "r5", "r20", "r60", "vol20", "rsi14", "dist_ma50", "dist_ma200", "fuerza20",
             "exportadora", "ipc_r5", "ipc_r20", "sp_r1", "sp_r5", "dolar_r5", "dolar_r20", "vix"]


def _apilar(df, nombre):
    s = df.stack(future_stack=True).rename(nombre)
    s.index.names = ["fecha", "ticker"]
    return s


def construir_datos(cierres, tickers, horizonte=C.ML_HORIZONTE):
    """Tabla con una fila por (fecha, emisora): variables y objetivo (1 si le ganó al IPC)."""
    P = cierres[[t for t in tickers if t in cierres]]
    ret = P.pct_change(fill_method=None)
    ganancia = ret.clip(lower=0).rolling(14).mean()
    perdida = (-ret.clip(upper=0)).rolling(14).mean()
    ipc = cierres[C.INDICE]

    def mercado(t, dias):
        return cierres[t].pct_change(dias, fill_method=None) if t in cierres else pd.Series(np.nan, cierres.index)

    por_emisora = {
        "r1": P.pct_change(1, fill_method=None), "r5": P.pct_change(5, fill_method=None),
        "r20": P.pct_change(20, fill_method=None), "r60": P.pct_change(60, fill_method=None),
        "vol20": ret.rolling(20).std(),
        "rsi14": 100 - 100 / (1 + ganancia / perdida.replace(0, np.nan)),
        "dist_ma50": P / P.rolling(50).mean() - 1,
        "dist_ma200": P / P.rolling(200).mean() - 1,
        "fuerza20": P.pct_change(20, fill_method=None).sub(ipc.pct_change(20, fill_method=None), axis=0),
    }
    datos = pd.concat([_apilar(df, n) for n, df in por_emisora.items()], axis=1)
    datos.index.names = ["fecha", "ticker"]
    datos["exportadora"] = datos.index.get_level_values("ticker").isin(C.EXPORTADORAS).astype(float)

    del_mercado = pd.DataFrame({
        "ipc_r5": mercado(C.INDICE, 5), "ipc_r20": mercado(C.INDICE, 20),
        "sp_r1": mercado(C.SP500, 1), "sp_r5": mercado(C.SP500, 5),
        "dolar_r5": mercado(C.USDMXN, 5), "dolar_r20": mercado(C.USDMXN, 20),
        "vix": cierres[C.VIX] if C.VIX in cierres else np.nan,
    })
    datos = datos.join(del_mercado, on="fecha")

    # Objetivo: ¿le ganó al IPC en los siguientes `horizonte` días? (NaN si todavía no se sabe)
    futuro = P.shift(-horizonte) / P - 1
    futuro_ipc = ipc.shift(-horizonte) / ipc - 1
    exceso = _apilar(futuro.sub(futuro_ipc, axis=0), "exceso")
    datos = datos.join(exceso)
    datos["objetivo"] = np.where(datos["exceso"].isna(), np.nan, (datos["exceso"] > 0).astype(float))
    return datos


def _modelo():
    return HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_depth=3,
                                          l2_regularization=1.0, min_samples_leaf=100, random_state=7)


def entrenar_y_predecir(cierres, tickers, horizonte=C.ML_HORIZONTE, evaluar=True):
    """Entrena con la historia disponible y predice para el último día de `cierres`.

    Regresa (probabilidades {ticker: prob}, métricas de la prueba fuera de muestra).
    """
    datos = construir_datos(cierres, tickers, horizonte)
    fechas = datos.index.get_level_values("fecha")
    hoy = cierres.index[-1]
    conocidos = datos[datos["objetivo"].notna()]
    if len(conocidos) < 2000:
        return {}, {"error": "No hay suficiente historia para entrenar el modelo."}

    # Prueba fuera de muestra: entrenar sin los últimos ~6 meses y evaluar en ellos.
    # Se deja un hueco de `horizonte` días para que el objetivo de entrenamiento no "vea" la prueba.
    f_conocidas = conocidos.index.get_level_values("fecha").unique().sort_values()
    corte = f_conocidas[-DIAS_PRUEBA] if evaluar and len(f_conocidas) > DIAS_PRUEBA + 250 else None
    metricas = {"fecha": str(hoy.date()), "n_entrenamiento": int(len(conocidos))}
    if corte is not None:
        f_c = conocidos.index.get_level_values("fecha")
        entrenamiento = conocidos[f_c < corte - pd.Timedelta(days=horizonte * 2)]
        prueba = conocidos[f_c >= corte]
        m = _modelo().fit(entrenamiento[VARIABLES], entrenamiento["objetivo"])
        prob = m.predict_proba(prueba[VARIABLES])[:, 1]
        seguras = prob >= C.ML_PROB_MINIMA
        metricas.update({
            "prueba_desde": str(corte.date()),
            "auc": float(roc_auc_score(prueba["objetivo"], prob)),
            "exactitud": float(accuracy_score(prueba["objetivo"], prob >= 0.5)),
            "aciertos_seguras": float(prueba["objetivo"][seguras].mean()) if seguras.any() else None,
            "n_seguras": int(seguras.sum()),
            "base": float(prueba["objetivo"].mean()),
        })

    modelo = _modelo().fit(conocidos[VARIABLES], conocidos["objetivo"])
    de_hoy = datos[fechas == hoy]
    if de_hoy.empty:
        return {}, metricas
    probs = modelo.predict_proba(de_hoy[VARIABLES])[:, 1]
    return dict(zip(de_hoy.index.get_level_values("ticker"), probs.round(4))), metricas


def estrategia_ml(probs, tickers_validos, max_posiciones=C.MAX_POSICIONES):
    """Compra las emisoras con mayor probabilidad (al menos ML_PROB_MINIMA), con pesos iguales."""
    candidatas = sorted(((t, p) for t, p in probs.items() if t in tickers_validos and p >= C.ML_PROB_MINIMA),
                        key=lambda x: -x[1])[:max_posiciones]
    if not candidatas:
        return {}, {}
    peso = min(C.PESO_MAXIMO, 1.0 / len(candidatas))
    return ({t: peso for t, _ in candidatas},
            {t: f"Prob. de ganarle al IPC en {C.ML_HORIZONTE} días: {p:.0%}" for t, p in candidatas})


def estrategia_ml_noticias(probs, puntos, tickers_validos, max_posiciones=C.MAX_POSICIONES):
    """Probabilidad del modelo + bono de noticias, con veto a las noticias muy negativas.

    probabilidad final = probabilidad del modelo + ML_BONO_NOTICIAS x puntuación de noticias
    Regresa (objetivo, motivos, tabla) donde tabla tiene el detalle de cada emisora.
    """
    tabla = []
    for t, p in probs.items():
        if t not in tickers_validos:
            continue
        noticias = puntos.get(t, (0.0, []))[0]
        final = p + C.ML_BONO_NOTICIAS * noticias
        veto = noticias <= C.ML_VETO_NOTICIAS
        tabla.append({"ticker": t, "prob_modelo": p, "noticias": noticias, "prob_final": final,
                      "veto": veto, "compra": (final >= C.ML_PROB_MINIMA) and not veto})
    candidatas = sorted((f for f in tabla if f["compra"]), key=lambda f: -f["prob_final"])[:max_posiciones]
    if not candidatas:
        return {}, {}, tabla
    peso = min(C.PESO_MAXIMO, 1.0 / len(candidatas))
    motivos = {f["ticker"]: f"Modelo {f['prob_modelo']:.1%} {'+' if f['noticias'] >= 0 else '−'} noticias "
                            f"{abs(f['noticias']):.2f} × 3 pts = {f['prob_final']:.1%}" for f in candidatas}
    return {f["ticker"]: peso for f in candidatas}, motivos, tabla
