"""Descarga de precios de cierre desde Yahoo Finance."""
import pandas as pd
import yfinance as yf


def descargar_precios(tickers, inicio="2024-01-01"):
    """Regresa un DataFrame (fechas x tickers) con precios de cierre ajustados."""
    datos = yf.download(list(tickers), start=inicio, progress=False, auto_adjust=True)
    cierres = datos["Close"] if isinstance(datos.columns, pd.MultiIndex) else datos[["Close"]]
    cierres = cierres.dropna(how="all")
    # Rellenar huecos aislados (días sin operación de una emisora) con el último precio.
    return cierres.ffill(limit=5)


def ultimo_precio(cierres):
    """Precios del último día con datos, ignorando emisoras sin precio."""
    return cierres.iloc[-1].dropna()
