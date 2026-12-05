"""Genera DATOS DE EJEMPLO para probar la interfaz gráfica.

Usa precios REALES de la Bolsa Mexicana de los últimos meses, pero las noticias son
INVENTADAS. Para que las gráficas de acierto tengan algo que mostrar, la calificación
de cada noticia inventada coincide con el movimiento real de la acción en los días
siguientes con probabilidad PROB_ACIERTO. Es decir: los datos de ejemplo "hacen trampa"
y sus resultados NO dicen nada sobre si la estrategia funciona de verdad.

Uso:
    python src/generar_demo.py
"""
import json
import random
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

import config as C
from precios import descargar
from simulacion import simular

DIR_DEMO = C.RAIZ / "demo"
PROB_ACIERTO = 0.58
DIAS_SIMULADOS = 80
SEMILLA = 7

FUENTES = ["El Economista", "El Financiero", "Expansión", "Reuters", "Bloomberg Línea", "Forbes México"]
TITULOS = {
    2: ["{e} reporta utilidades muy por encima de lo esperado",
        "{e} anuncia adquisición millonaria",
        "Calificadora mejora la nota crediticia de {e}"],
    1: ["Ventas de {e} crecen en el trimestre",
        "{e} anuncia plan de expansión para 2027",
        "Analistas elevan precio objetivo de {e}"],
    0: ["{e} realizará su asamblea de accionistas",
        "{e} presenta nueva imagen corporativa",
        "Directivo de {e} participa en foro empresarial"],
    -1: ["Utilidad de {e} cae por mayores costos",
         "{e} enfrenta mayor competencia en su sector",
         "Analistas recortan precio objetivo de {e}"],
    -2: ["{e} recibe multa millonaria de la autoridad",
         "Calificadora rebaja la nota de {e}",
         "{e} reporta pérdidas inesperadas"],
}
RAZONES = {2: "Hecho muy favorable para las ganancias futuras de la empresa.",
           1: "Señal positiva para el negocio, aunque moderada.",
           0: "Noticia informativa sin efecto claro en el negocio.",
           -1: "Presiona las ganancias de la empresa en el corto plazo.",
           -2: "Hecho grave que puede dañar fuertemente el valor de la empresa."}
MERCADO = {1: ["Bolsa Mexicana avanza impulsada por datos económicos", "Peso mexicano se fortalece frente al dólar"],
           0: ["Bolsa Mexicana opera sin cambios relevantes", "Banxico mantiene su tasa de interés"],
           -1: ["Bolsa Mexicana cae por aversión al riesgo global", "Peso mexicano se debilita ante el dólar"]}


def impacto_inventado(exceso, rng):
    """Calificación inventada que acierta con probabilidad PROB_ACIERTO."""
    signo = np.sign(exceso) if abs(exceso) > 0.01 else 0
    if signo == 0 or rng.random() > PROB_ACIERTO:
        signo = rng.choice([-1, 0, 1])
    fuerte = abs(exceso) > 0.05 and rng.random() < 0.6
    return int(signo * (2 if fuerte else 1))


def main():
    rng = random.Random(SEMILLA)
    tickers = list(C.EMISORAS)
    print("Descargando precios reales...")
    # Varios años de historia: la cartera de machine learning los necesita para entrenar.
    inicio_descarga = (date.today() - timedelta(days=365 * C.ANIOS_HISTORIA)).isoformat()
    cierres, _ = descargar(tickers + [C.INDICE] + C.TICKERS_MACRO, inicio=inicio_descarga)
    fechas = cierres.index
    inicio = fechas[-DIAS_SIMULADOS]

    print("Inventando noticias...")
    evaluaciones = []
    for k in range(len(fechas) - DIAS_SIMULADOS - 5, len(fechas)):
        dia = fechas[k]
        futuro = min(k + 5, len(fechas) - 1)
        exc_ind = cierres[C.INDICE].iloc[futuro] / cierres[C.INDICE].iloc[k - 1] - 1
        for t in tickers:
            if t not in cierres or rng.random() > 0.3:
                continue
            exceso = cierres[t].iloc[futuro] / cierres[t].iloc[k - 1] - 1 - exc_ind
            for _ in range(rng.choice([1, 1, 2])):
                imp = impacto_inventado(exceso if futuro > k else 0, rng)
                evaluaciones.append(noticia(t, C.EMISORAS[t][0], imp, dia, rng))
        for _ in range(2):
            imp = int(np.sign(impacto_inventado(exc_ind if futuro > k else 0, rng)))
            ev = noticia("MERCADO", "", imp, dia, rng)
            ev["titulo"] = rng.choice(MERCADO[imp])
            evaluaciones.append(ev)

    print("Simulando las carteras día por día...")
    probs_historia = []
    historial, operaciones, carteras = simular(evaluaciones, cierres, tickers, inicio=inicio,
                                               registro_probs=probs_historia)

    datos, estado = DIR_DEMO / "datos", DIR_DEMO / "estado"
    datos.mkdir(parents=True, exist_ok=True)
    estado.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(evaluaciones).to_csv(datos / "evaluaciones.csv", index=False)
    historial.to_csv(datos / "historial.csv", index=False)
    operaciones.to_csv(datos / "operaciones.csv", index=False)
    # Para la interfaz basta con los precios desde un poco antes del inicio de la simulación.
    cierres.loc[fechas[-DIAS_SIMULADOS - 70]:].round(4).to_csv(datos / "precios.csv")
    # Métricas del modelo de machine learning (este SÍ usa solo precios reales, sin trampa).
    from ml import entrenar_y_predecir
    probs, metricas = entrenar_y_predecir(cierres, tickers)
    pd.DataFrame([metricas]).to_csv(datos / "ml_metricas.csv", index=False)
    pd.DataFrame(probs_historia + [{"fecha": metricas["fecha"], "ticker": t, "prob": p}
                                   for t, p in probs.items()]).drop_duplicates(["fecha", "ticker"], keep="last") \
        .to_csv(datos / "ml_probabilidades.csv", index=False)
    for nombre, c in carteras.items():
        (estado / f"{nombre}.json").write_text(json.dumps(c.a_dict(), indent=2, ensure_ascii=False))
    print(f"Listo: {len(evaluaciones)} noticias inventadas, {len(operaciones)} operaciones, en {DIR_DEMO}")


def noticia(ticker, empresa, impacto, dia, rng):
    hora = datetime(dia.year, dia.month, dia.day, rng.randint(12, 20), rng.randint(0, 59), tzinfo=timezone.utc)
    titulo = rng.choice(TITULOS[impacto]).format(e=empresa)
    return {"id": f"demo{rng.getrandbits(40):x}", "ticker": ticker, "fecha": hora.isoformat(timespec="minutes"),
            "titulo": titulo, "fuente": rng.choice(FUENTES), "enlace": "",
            "impacto": impacto, "confianza": round(rng.uniform(0.4, 0.95), 2),
            "horizonte": rng.choice(["corto", "medio", "medio", "largo"]),
            "razon": RAZONES[impacto], "analizador": "demo (noticias inventadas)"}


if __name__ == "__main__":
    main()
