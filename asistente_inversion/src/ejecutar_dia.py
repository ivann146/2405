"""Corrida diaria del asistente de inversión.

1. Lee noticias nuevas de cada emisora y del mercado en general.
2. La IA juzga cada noticia (positiva / negativa, con su razón).
3. Descarga los precios de cierre más recientes.
4. Cada cartera ficticia decide y opera.
5. Guarda el historial y escribe un reporte en español.

Uso:
    python src/ejecutar_dia.py                  # corrida normal
    python src/ejecutar_dia.py --analizador reglas --limite 5   # prueba rápida
"""
import argparse
import csv
import sys
import time
from datetime import date, datetime, timedelta, timezone

import pandas as pd

import config as C
from analizador import AnalizadorOllama, AnalizadorReglas, crear_analizador
from cartera import Cartera
from estrategias import (estrategia_indice, estrategia_momentum, estrategia_noticias,
                         puntuacion_noticias)
from noticias import buscar_noticias
from precios import descargar_precios

ARCH_EVAL = C.DIR_DATOS / "evaluaciones.csv"
ARCH_OPS = C.DIR_DATOS / "operaciones.csv"
ARCH_HIST = C.DIR_DATOS / "historial.csv"
CAMPOS_EVAL = ["id", "ticker", "fecha", "titulo", "fuente", "enlace",
               "impacto", "confianza", "horizonte", "razon", "analizador"]

CARTERAS = {
    "noticias_ia": "IA con noticias (estrategia principal)",
    "momentum": "Control: solo precios, sin noticias",
    "indice": "Control: todas las emisoras por igual (como el IPC)",
}


# ---------------------------------------------------------------- utilidades CSV
def leer_csv(ruta):
    if not ruta.exists():
        return []
    with ruta.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def anexar_csv(ruta, filas, campos):
    if not filas:
        return
    nuevo = not ruta.exists()
    with ruta.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
        if nuevo:
            w.writeheader()
        w.writerows(filas)


# ---------------------------------------------------------------- 1 y 2: noticias
def actualizar_noticias(emisoras, analizador):
    previas = leer_csv(ARCH_EVAL)
    vistas = {(e["id"], e["ticker"]) for e in previas}
    nuevas = []

    busquedas = [(t, nombre, consulta) for t, (nombre, consulta) in emisoras.items()]
    busquedas += [("MERCADO", "la Bolsa Mexicana de Valores en general", q) for q in C.BUSQUEDAS_MERCADO]

    for ticker, nombre, consulta in busquedas:
        try:
            encontradas = buscar_noticias(consulta, dias=C.DIAS_NOTICIAS, maximo=C.MAX_NOTICIAS_POR_EMISORA)
        except Exception as e:  # una falla de red no debe detener toda la corrida
            print(f"  ! No se pudieron leer noticias de {nombre}: {e}", file=sys.stderr)
            continue
        for n in encontradas:
            if (n["id"], ticker) in vistas:
                continue
            vistas.add((n["id"], ticker))
            try:
                ev = analizador.evaluar(n, nombre)
            except Exception as e:
                print(f"  ! Error analizando '{n['titulo'][:60]}': {e}", file=sys.stderr)
                continue
            fila = {**n, **ev, "ticker": ticker}
            nuevas.append(fila)
            print(f"  [{ev['impacto']:+d}] {ticker:14s} {n['titulo'][:80]}")
        time.sleep(0.5)  # no saturar a Google Noticias

    anexar_csv(ARCH_EVAL, nuevas, CAMPOS_EVAL)
    todas = previas + nuevas
    for e in todas:
        e["impacto"] = int(e["impacto"])
        e["confianza"] = float(e["confianza"])
    return todas, nuevas


# ---------------------------------------------------------------- 3: precios
def guardar_precios(cierres):
    """Agrega los precios nuevos a datos/precios.csv (lo usa la interfaz gráfica)."""
    ruta = C.DIR_DATOS / "precios.csv"
    if ruta.exists():
        previos = pd.read_csv(ruta, index_col=0, parse_dates=True)
        cierres = cierres.combine_first(previos)
    cierres.sort_index().round(4).to_csv(ruta)


# ---------------------------------------------------------------- 4: carteras
def cargar_carteras():
    C.DIR_ESTADO.mkdir(exist_ok=True)
    carteras = {}
    for nombre in CARTERAS:
        ruta = C.DIR_ESTADO / f"{nombre}.json"
        carteras[nombre] = Cartera.cargar(ruta) if ruta.exists() else Cartera(nombre, C.CAPITAL_INICIAL, C.COMISION)
    return carteras


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--analizador", choices=["auto", "ollama", "reglas"], default="auto")
    p.add_argument("--limite", type=int, default=0, help="usar solo las primeras N emisoras (pruebas)")
    args = p.parse_args()

    for d in (C.DIR_DATOS, C.DIR_ESTADO, C.DIR_REPORTES):
        d.mkdir(exist_ok=True)

    emisoras = dict(list(C.EMISORAS.items())[: args.limite]) if args.limite else C.EMISORAS
    analizador = {"auto": crear_analizador, "ollama": AnalizadorOllama,
                  "reglas": AnalizadorReglas}[args.analizador]()
    if args.analizador == "ollama" and not analizador.disponible():
        sys.exit(f"Ollama no está disponible o falta el modelo {C.OLLAMA_MODELO}. Ejecuta: ollama pull {C.OLLAMA_MODELO}")
    print(f"Analizador: {analizador.nombre}")

    print("1-2) Leyendo y analizando noticias...")
    evaluaciones, nuevas = actualizar_noticias(emisoras, analizador)
    print(f"   {len(nuevas)} noticias nuevas analizadas")

    print("3) Descargando precios...")
    inicio = (date.today() - timedelta(days=200)).isoformat()
    cierres = descargar_precios(list(emisoras) + [C.INDICE], inicio=inicio)
    guardar_precios(cierres)
    fecha_precio = cierres.index[-1].date().isoformat()
    precios = cierres.iloc[-1].dropna()
    validos = [t for t in emisoras if t in precios.index]

    # Evitar operar dos veces con el mismo precio de cierre.
    ya_operado = any(h["fecha"] == fecha_precio for h in leer_csv(ARCH_HIST))

    print("4) Decidiendo y operando...")
    puntos = puntuacion_noticias(evaluaciones)
    carteras = cargar_carteras()
    operaciones, resumen = [], []

    if ya_operado:
        print(f"   Ya se operó con los precios del {fecha_precio}; no se repiten operaciones.")
    else:
        objetivos = {
            "noticias_ia": estrategia_noticias(puntos, list(carteras["noticias_ia"].posiciones), validos),
            "momentum": estrategia_momentum(cierres[validos], validos),
            "indice": estrategia_indice(validos),
        }
        for nombre, cartera in carteras.items():
            objetivo, motivos = objetivos[nombre]
            operaciones += [{**o, "fecha": fecha_precio} for o in cartera.rebalancear(objetivo, precios, motivos)]
            cartera.guardar(C.DIR_ESTADO / f"{nombre}.json")

        for nombre, cartera in carteras.items():
            resumen.append({"fecha": fecha_precio, "cartera": nombre,
                            "valor": round(cartera.valor(precios), 2),
                            "efectivo": round(cartera.efectivo, 2),
                            "posiciones": len(cartera.posiciones),
                            "ipc": round(float(precios.get(C.INDICE, float("nan"))), 2)})
        anexar_csv(ARCH_OPS, operaciones, ["fecha", "cartera", "ticker", "tipo", "acciones",
                                           "precio", "monto", "comision", "motivo"])
        anexar_csv(ARCH_HIST, resumen, ["fecha", "cartera", "valor", "efectivo", "posiciones", "ipc"])

    print("5) Escribiendo reporte...")
    texto = escribir_reporte(fecha_precio, analizador, nuevas, puntos, carteras, precios, operaciones, emisoras)
    (C.DIR_REPORTES / f"{fecha_precio}.md").write_text(texto, encoding="utf-8")
    (C.DIR_REPORTES / "ULTIMO.md").write_text(texto, encoding="utf-8")
    print(f"   Listo: reportes/{fecha_precio}.md")


# ---------------------------------------------------------------- 5: reporte
def escribir_reporte(fecha, analizador, nuevas, puntos, carteras, precios, operaciones, emisoras):
    L = [f"# Reporte del asistente de inversión: {fecha}", "",
         "> ⚠️ Simulación con **dinero ficticio** con fines educativos. No es una recomendación de inversión.", "",
         f"Analizador de noticias: `{analizador.nombre}` · Noticias nuevas analizadas: {len(nuevas)}", ""]

    # Rendimiento de cada cartera
    hist = pd.DataFrame(leer_csv(ARCH_HIST))
    L += ["## 💼 Carteras", "", "| Cartera | Valor | Rendimiento total | Efectivo | Emisoras |",
          "|---|---:|---:|---:|---:|"]
    for nombre, cartera in carteras.items():
        v = cartera.valor(precios)
        L.append(f"| {CARTERAS[nombre]} | ${v:,.0f} | {v / C.CAPITAL_INICIAL - 1:+.2%} | "
                 f"${cartera.efectivo:,.0f} | {len(cartera.posiciones)} |")
    if not hist.empty and "ipc" in hist:
        ipc = pd.to_numeric(hist["ipc"], errors="coerce").dropna()
        if len(ipc) > 1:
            L += ["", f"IPC en el mismo periodo: {ipc.iloc[-1] / ipc.iloc[0] - 1:+.2%}"]

    # Operaciones del día
    L += ["", "## 🔁 Operaciones de hoy", ""]
    if operaciones:
        L += ["| Cartera | Operación | Emisora | Acciones | Precio | Motivo |", "|---|---|---|---:|---:|---|"]
        for o in operaciones:
            nombre = emisoras.get(o["ticker"], (o["ticker"],))[0]
            L.append(f"| {o['cartera']} | {o['tipo']} | {nombre} | {o['acciones']:,} | "
                     f"${o['precio']:,.2f} | {o['motivo']} |")
    else:
        L.append("Sin operaciones.")

    # Cartera principal y por qué tiene cada emisora
    L += ["", "## 🧠 Cartera de la IA y sus razones", ""]
    ia = carteras["noticias_ia"]
    if not ia.posiciones:
        L += ["La IA no encontró noticias suficientemente positivas: la cartera está en efectivo.", ""]
    for t, n in ia.posiciones.items():
        pts, notas = puntos.get(t, (0.0, []))
        L.append(f"### {emisoras.get(t, (t,))[0]} ({t}): {n:,} acciones · puntuación {pts:+.2f}")
        for ev in notas:
            L.append(f"- **[{ev['impacto']:+d}]** {ev['titulo']} *({ev.get('fuente', '')})*: {ev.get('razon', '')}")
        L.append("")

    # Ranking de noticias
    L += ["## 📰 Termómetro de noticias por emisora", "",
          "| Emisora | Puntuación | Noticia más importante |", "|---|---:|---|"]
    ranking = sorted(((t, v) for t, v in puntos.items() if not t.startswith("_")), key=lambda x: -x[1][0])
    for t, (pts, notas) in ranking:
        titulo = notas[0]["titulo"][:90] if notas else "-"
        L.append(f"| {emisoras.get(t, (t,))[0]} | {pts:+.2f} | {titulo} |")
    mercado, notas_m = puntos.get("_MERCADO", (0.0, []))
    L += ["", f"**Ánimo general del mercado:** {mercado:+.2f}"]
    for ev in notas_m:
        L.append(f"- **[{ev['impacto']:+d}]** {ev['titulo']}: {ev.get('razon', '')}")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
