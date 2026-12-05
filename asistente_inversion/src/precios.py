"""Descarga de precios desde Yahoo Finance."""
import pandas as pd
import yfinance as yf


def descargar(tickers, inicio="2024-01-01", calendario="^MXX"):
    """Regresa (cierres, aperturas): dos DataFrames (fechas x tickers) con precios ajustados.

    Solo se conservan los días en que operó la Bolsa Mexicana (cuando `calendario` tiene precio).
    Los datos de EE.UU. (S&P 500, VIX) se alinean a esos días con el último valor disponible,
    para no "operar" en días festivos de México con precios viejos.
    """
    datos = yf.download(list(tickers), start=inicio, progress=False, auto_adjust=True)

    def campo(nombre):
        df = datos[nombre] if isinstance(datos.columns, pd.MultiIndex) else datos[[nombre]]
        return df.dropna(how="all")

    cierres, aperturas = campo("Close"), campo("Open")
    # Rellenar huecos aislados (días sin operación de una emisora) con el último cierre.
    cierres = cierres.ffill(limit=5)
    if calendario in cierres.columns:
        dias_mx = datos["Close"][calendario].dropna().index if isinstance(datos.columns, pd.MultiIndex) \
            else cierres.index
        cierres = cierres.loc[cierres.index.isin(dias_mx)]
        aperturas = aperturas.loc[aperturas.index.isin(dias_mx)]
    return cierres, aperturas


def descargar_precios(tickers, inicio="2024-01-01"):
    """Solo los precios de cierre."""
    return descargar(tickers, inicio)[0]


def futuros_noche(ticker="ES=F"):
    """Cambio de los futuros del S&P 500 desde el cierre anterior hasta ahora (antes de la apertura).

    Regresa None si no se pudo obtener.
    """
    try:
        d = yf.download(ticker, period="5d", interval="1d", progress=False, auto_adjust=True)["Close"]
        d = d.squeeze().dropna()
        return float(d.iloc[-1] / d.iloc[-2] - 1) if len(d) >= 2 else None
    except Exception:
        return None


def ultimo_precio(cierres):
    """Precios del último día con datos, ignorando emisoras sin precio."""
    return cierres.iloc[-1].dropna()


def precios_intradia(tickers, zona="America/Mexico_City"):
    """Último precio de HOY (barras de 15 minutos, con ~15 min de retraso en Yahoo).

    Regresa (precios {ticker: precio}, hora de la última barra) o ({}, None) si hoy no hay datos
    (Bolsa cerrada, día festivo).
    """
    d = yf.download(list(tickers), period="2d", interval="15m", progress=False, auto_adjust=True)
    if d.empty:
        return {}, None
    cierres = d["Close"] if isinstance(d.columns, pd.MultiIndex) else d[["Close"]]
    cierres.index = cierres.index.tz_convert(zona)
    hoy = pd.Timestamp.now(tz=zona).date()
    cierres = cierres[cierres.index.date == hoy]
    if cierres.dropna(how="all").empty:
        return {}, None
    ultimos = cierres.ffill().iloc[-1].dropna()
    return {t: float(p) for t, p in ultimos.items()}, cierres.dropna(how="all").index[-1]
