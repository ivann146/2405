"""Corrida diaria del asistente de inversión.

Hay dos corridas por día hábil:

MAÑANA (antes de que abra la Bolsa, --modo manana):
  1. Lee y califica las noticias de la noche.
  2. La cartera de la IA deja ÓRDENES PENDIENTES (todavía no hay precio del día).

CIERRE (después de que cierra la Bolsa, --modo cierre, el modo por defecto):
  1. Ejecuta las órdenes de la mañana con el PRECIO DE APERTURA real del día.
  2. Lee y califica las noticias nuevas.
  3. Cada cartera ficticia decide y opera con el precio de cierre.
  4. Guarda el historial y escribe un reporte en español.

Uso:
    python src/ejecutar_dia.py                       # corrida de cierre
    python src/ejecutar_dia.py --modo manana         # corrida de la mañana
    python src/ejecutar_dia.py --analizador reglas --limite 5   # prueba rápida
"""
import argparse
import csv
import json
import sys
import time
from datetime import date, datetime, timedelta, timezone
from datetime import time as dtime
from zoneinfo import ZoneInfo

import pandas as pd

import config as C
from analizador import AnalizadorOllama, AnalizadorReglas, crear_analizador
from cartera import Cartera
from estrategias import (estrategia_indice, estrategia_momentum, estrategia_noticias,
                         puntuacion_noticias)
from noticias import buscar_noticias
from precios import descargar

ARCH_EVAL = C.DIR_DATOS / "evaluaciones.csv"
ARCH_OPS = C.DIR_DATOS / "operaciones.csv"
ARCH_HIST = C.DIR_DATOS / "historial.csv"
ARCH_ORDENES = C.DIR_ESTADO / "ordenes_manana.json"
CAMPOS_OPS = ["fecha", "cartera", "ticker", "tipo", "acciones", "precio", "monto", "comision", "motivo"]
ZONA_MX = ZoneInfo("America/Mexico_City")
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


def corrida_manana(emisoras, analizador, evaluaciones, nuevas):
    """Deja órdenes pendientes para la cartera de la IA; se ejecutan al precio de apertura."""
    hoy_fecha = datetime.now(ZONA_MX).date()
    hoy = hoy_fecha.isoformat()
    # Solo cuentan noticias publicadas ANTES de la apertura (8:30), aunque la corrida se retrase:
    # así las órdenes que se ejecutan al precio de apertura nunca usan información posterior.
    apertura = datetime.combine(hoy_fecha, dtime(8, 30), tzinfo=ZONA_MX).astimezone(timezone.utc)
    puntos = puntuacion_noticias(evaluaciones, ahora=apertura)
    ia = cargar_carteras()["noticias_ia"]
    objetivo, motivos = estrategia_noticias(puntos, list(ia.posiciones), list(emisoras))
    actuales = set(ia.posiciones)
    cambios = set(objetivo) ^ actuales
    ARCH_ORDENES.write_text(json.dumps({"fecha": hoy, "objetivo": objetivo, "motivos": motivos},
                                       indent=2, ensure_ascii=False))

    L = [f"# 🌅 Revisión de la mañana: {hoy}", "",
         "> ⚠️ Simulación con **dinero ficticio**. No es una recomendación de inversión.", "",
         f"Analizador: `{analizador.nombre}` · Noticias nuevas desde ayer: {len(nuevas)}", "",
         "## Órdenes para la apertura", ""]
    if not cambios:
        L.append("Sin cambios: la IA mantiene su cartera.")
    for t in sorted(cambios, key=lambda t: emisoras.get(t, (t,))[0]):
        accion = "COMPRAR" if t in objetivo else "VENDER"
        L.append(f"- **{accion}** {emisoras.get(t, (t,))[0]}: {motivos.get(t, '')}")
    L += ["", "Las órdenes se ejecutan con el **precio de apertura** del día y se registran en la corrida de la tarde.",
          "", "## Noticias nuevas más importantes", ""]
    for ev in sorted(nuevas, key=lambda e: -abs(int(e["impacto"])) * float(e["confianza"]))[:10]:
        if int(ev["impacto"]) != 0:
            L.append(f"- **[{int(ev['impacto']):+d}]** {emisoras.get(ev['ticker'], ('Mercado',))[0]}: "
                     f"{ev['titulo']}: {ev.get('razon', '')}")
    (C.DIR_REPORTES / f"manana_{hoy}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"   {len(cambios)} órdenes pendientes guardadas para la apertura del {hoy}")


def ejecutar_ordenes_manana(cartera, aperturas, fecha_precio):
    """Ejecuta las órdenes de la mañana al precio de apertura del día, si son de ese día."""
    if not ARCH_ORDENES.exists():
        return []
    ordenes = json.loads(ARCH_ORDENES.read_text())
    ARCH_ORDENES.unlink()  # se usan una sola vez
    if ordenes["fecha"] != fecha_precio or pd.Timestamp(fecha_precio) not in aperturas.index:
        print(f"   Órdenes de la mañana del {ordenes['fecha']} descartadas (no hubo apertura ese día).")
        return []
    precios_ap = aperturas.loc[pd.Timestamp(fecha_precio)].dropna()
    motivos = {t: "🌅 " + m + " (apertura)" for t, m in ordenes["motivos"].items()}
    ops = cartera.rebalancear(ordenes["objetivo"], precios_ap, motivos)
    print(f"   {len(ops)} operaciones de la mañana ejecutadas al precio de apertura")
    return [{**o, "fecha": fecha_precio} for o in ops]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--modo", choices=["cierre", "manana"], default="cierre")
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

    if args.modo == "manana":
        print("3) Preparando órdenes para la apertura...")
        corrida_manana(emisoras, analizador, evaluaciones, nuevas)
        return

    print("3) Descargando precios...")
    inicio = (date.today() - timedelta(days=200)).isoformat()
    cierres, aperturas = descargar(list(emisoras) + [C.INDICE], inicio=inicio)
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
        operaciones += ejecutar_ordenes_manana(carteras["noticias_ia"], aperturas, fecha_precio)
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
        anexar_csv(ARCH_OPS, operaciones, CAMPOS_OPS)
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
