"""Cartera de inversión con dinero ficticio."""
import json
import math


class Cartera:
    def __init__(self, nombre, efectivo, comision):
        self.nombre = nombre
        self.efectivo = float(efectivo)
        self.comision = comision
        self.posiciones = {}       # ticker -> número de acciones
        self.comisiones_pagadas = 0.0

    # --- Valuación ---
    def valor(self, precios):
        return self.efectivo + sum(n * float(precios.get(t, 0.0)) for t, n in self.posiciones.items())

    def pesos(self, precios):
        total = self.valor(precios)
        return {t: n * float(precios[t]) / total for t, n in self.posiciones.items() if t in precios}

    # --- Operaciones ---
    def _operar(self, ticker, cantidad, precio, motivo, operaciones):
        monto = abs(cantidad) * precio
        costo = monto * self.comision
        self.efectivo += -cantidad * precio - costo
        self.comisiones_pagadas += costo
        nueva = self.posiciones.get(ticker, 0) + cantidad
        if nueva == 0:
            self.posiciones.pop(ticker, None)
        else:
            self.posiciones[ticker] = nueva
        operaciones.append({
            "cartera": self.nombre, "ticker": ticker,
            "tipo": "COMPRA" if cantidad > 0 else "VENTA",
            "acciones": abs(cantidad), "precio": round(precio, 4),
            "monto": round(monto, 2), "comision": round(costo, 2), "motivo": motivo,
        })

    def rebalancear(self, objetivo, precios, motivos=None, tolerancia=0.02):
        """Lleva la cartera a los pesos objetivo {ticker: peso}. Solo compra acciones enteras.

        `tolerancia` evita operaciones pequeñas que solo generarían comisiones.
        Regresa la lista de operaciones realizadas.
        """
        motivos = motivos or {}
        operaciones = []
        total = self.valor(precios)
        actuales = self.pesos(precios)

        # Primero ventas (liberan efectivo), luego compras.
        tickers = set(actuales) | set(objetivo)
        ventas = [t for t in tickers if objetivo.get(t, 0) < actuales.get(t, 0) - tolerancia
                  or (t not in objetivo and t in self.posiciones)]
        compras = [t for t in tickers if objetivo.get(t, 0) > actuales.get(t, 0) + tolerancia]

        for t in ventas:
            if t not in precios:
                continue
            precio = float(precios[t])
            deseadas = math.floor(objetivo.get(t, 0) * total / precio)
            cantidad = deseadas - self.posiciones.get(t, 0)
            if cantidad < 0:
                self._operar(t, cantidad, precio, motivos.get(t, "rebalanceo"), operaciones)

        for t in compras:
            if t not in precios:
                continue
            precio = float(precios[t])
            deseadas = math.floor(objetivo[t] * total / precio)
            cantidad = deseadas - self.posiciones.get(t, 0)
            # No gastar más efectivo del disponible (incluyendo comisión).
            alcanza = math.floor(self.efectivo / (precio * (1 + self.comision)))
            cantidad = min(cantidad, alcanza)
            if cantidad > 0:
                self._operar(t, cantidad, precio, motivos.get(t, "rebalanceo"), operaciones)
        return operaciones

    # --- Guardar / cargar ---
    def a_dict(self):
        return {"nombre": self.nombre, "efectivo": self.efectivo, "comision": self.comision,
                "posiciones": self.posiciones, "comisiones_pagadas": self.comisiones_pagadas}

    @classmethod
    def de_dict(cls, d):
        c = cls(d["nombre"], d["efectivo"], d["comision"])
        c.posiciones = {t: int(n) for t, n in d["posiciones"].items()}
        c.comisiones_pagadas = d.get("comisiones_pagadas", 0.0)
        return c

    def guardar(self, ruta):
        ruta.write_text(json.dumps(self.a_dict(), indent=2, ensure_ascii=False))

    @classmethod
    def cargar(cls, ruta):
        return cls.de_dict(json.loads(ruta.read_text()))
