"""Cartera "Wall Street + macro".

Reglas sencillas y explicables, basadas en tres datos de la economía:

1. ¿Cuánto invertir?  (miedo en el mercado)
   - Futuros del S&P 500 cayendo más de 1% en la noche  -> se invierte solo la mitad.
   - VIX ("índice del miedo") arriba de 30               -> se invierte solo la mitad.
   - Las dos cosas a la vez                              -> se invierte solo una cuarta parte.

2. ¿En qué tipo de empresas?  (tendencia del peso en 20 días)
   - Peso debilitándose (dólar sube más de 1%)   -> exportadoras: ganan en dólares.
   - Peso fortaleciéndose (dólar baja más de 1%) -> domésticas: sus costos importados bajan.
   - Sin tendencia clara                          -> todas.

3. ¿Cuáles?  Dentro del grupo, las que mejor le han ido contra el IPC en 20 días.
"""
import config as C


def senales_macro(cierres, futuros=None):
    """Calcula las señales con los datos hasta el último día de `cierres`.

    `futuros`: cambio de los futuros del S&P en la noche (corrida de la mañana). Si no se da,
    se usa el cambio del S&P 500 en el último día (aproximación para las simulaciones históricas).
    """
    def cambio(t, dias):
        if t not in cierres or len(cierres[t].dropna()) <= dias:
            return None
        s = cierres[t].dropna()
        return float(s.iloc[-1] / s.iloc[-1 - dias] - 1)

    vix = float(cierres[C.VIX].dropna().iloc[-1]) if C.VIX in cierres and cierres[C.VIX].notna().any() else None
    return {
        "futuros": futuros if futuros is not None else cambio(C.SP500, 1),
        "fuente_futuros": "futuros S&P en la noche" if futuros is not None else "S&P 500 del día",
        "dolar_20d": cambio(C.USDMXN, 20),
        "vix": vix,
    }


def estrategia_macro(cierres, tickers_validos, s, max_posiciones=C.MAX_POSICIONES):
    """Regresa (objetivo {ticker: peso}, motivos {ticker: texto}, explicación general)."""
    alerta_fut = s["futuros"] is not None and s["futuros"] < C.MACRO_FUTUROS_CAIDA
    alerta_vix = s["vix"] is not None and s["vix"] > C.MACRO_VIX_MIEDO
    exposicion = 0.25 if (alerta_fut and alerta_vix) else 0.5 if (alerta_fut or alerta_vix) else 1.0

    dolar = s["dolar_20d"] or 0.0
    if dolar > C.MACRO_PESO_TENDENCIA:
        grupo, tipo = [t for t in tickers_validos if t in C.EXPORTADORAS], "exportadoras (peso débil)"
    elif dolar < -C.MACRO_PESO_TENDENCIA:
        grupo, tipo = [t for t in tickers_validos if t not in C.EXPORTADORAS], "domésticas (peso fuerte)"
    else:
        grupo, tipo = list(tickers_validos), "todas (peso sin tendencia)"

    # Fuerza relativa: rendimiento de 20 días menos el del IPC.
    if len(cierres) <= 20:
        return {}, {}, "No hay suficiente historia de precios."
    r20 = cierres[grupo].iloc[-1] / cierres[grupo].iloc[-21] - 1
    ipc20 = cierres[C.INDICE].iloc[-1] / cierres[C.INDICE].iloc[-21] - 1 if C.INDICE in cierres else 0.0
    fuerza = (r20 - ipc20).dropna().sort_values(ascending=False)
    elegidas = list(fuerza.head(max_posiciones).index)

    partes = [f"Dólar {dolar:+.1%} en 20 días → {tipo}"]
    if s["futuros"] is not None:
        partes.append(f"{s['fuente_futuros']} {s['futuros']:+.1%}")
    if s["vix"] is not None:
        partes.append(f"VIX {s['vix']:.0f}")
    partes.append(f"se invierte {exposicion:.0%}")
    explicacion = " · ".join(partes)

    if not elegidas:
        return {}, {}, explicacion
    peso = min(C.PESO_MAXIMO, exposicion / len(elegidas))
    motivos = {t: f"Macro ({tipo.split(' ')[0]}, se invierte {exposicion:.0%}): le ganó al IPC "
                  f"{fuerza[t]:+.1%} en 20 días" for t in elegidas}
    return {t: peso for t in elegidas}, motivos, explicacion
