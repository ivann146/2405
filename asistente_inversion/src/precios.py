"""Descarga de precios desde Yahoo Finance."""
import pandas as pd
import yfinance as yf


def descargar(tickers, inicio="2024-01-01"):
    """Regresa (cierres, aperturas): dos DataFrames (fechas x tickers) con precios ajustados."""
    datos = yf.download(list(tickers), start=inicio, progress=False, auto_adjust=True)

    def campo(nombre):
        df = datos[nombre] if isinstance(datos.columns, pd.MultiIndex) else datos[[nombre]]
        return df.dropna(how="all")

    # Rellenar huecos aislados (días sin operación de una emisora) con el último cierre.
    return campo("Close").ffill(limit=5), campo("Open")


def descargar_precios(tickers, inicio="2024-01-01"):
    """Solo los precios de cierre."""
    return descargar(tickers, inicio)[0]


def ultimo_precio(cierres):
    """Precios del último día con datos, ignorando emisoras sin precio."""
    return cierres.iloc[-1].dropna()
