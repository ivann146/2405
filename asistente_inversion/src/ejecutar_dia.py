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
from bitacora import ahora_utc, registrar
from cartera import Cartera
from estrategias import (_a_fecha, estrategia_indice, estrategia_momentum, estrategia_noticias,
                         puntuacion_noticias)
from noticias import buscar_noticias
from macro import estrategia_macro, senales_macro
from ml import entrenar_y_predecir, estrategia_ml, estrategia_ml_noticias
from metricas import costo_promedio
from precios import descargar, futuros_noche, precios_intradia

ARCH_EVAL = C.DIR_DATOS / "evaluaciones.csv"
ARCH_OPS = C.DIR_DATOS / "operaciones.csv"
ARCH_HIST = C.DIR_DATOS / "historial.csv"
ARCH_ORDENES = C.DIR_ESTADO / "ordenes_manana.json"
ARCH_ML = C.DIR_ESTADO / "ml_estado.json"
ARCH_BLOQUEOS = C.DIR_ESTADO / "bloqueos.json"
CAMPOS_OPS = ["fecha", "cartera", "ticker", "tipo", "acciones", "precio", "monto", "comision", "motivo"]
ZONA_MX = ZoneInfo("America/Mexico_City")
CAMPOS_EVAL = ["id", "ticker", "fecha", "titulo", "fuente", "enlace",
               "impacto", "confianza", "horizonte", "razon", "analizador"]

CARTERAS = {
    "noticias_ia": "IA con noticias (estrategia principal)",
    "momentum": "Control: solo precios, sin noticias",
    "indice": "Control: todas las emisoras por igual (como el IPC)",
    "macro": "Wall Street + macro (peso, futuros del S&P, VIX)",
    "ml": "Machine learning (probabilidad de ganarle al IPC)",
    "ml_noticias": "Machine learning + noticias (bono de 3 pts y veto)",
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
    nuevas, errores = [], 0

    busquedas = [(t, nombre, consulta) for t, (nombre, consulta) in emisoras.items()]
    busquedas += [("MERCADO", "la Bolsa Mexicana de Valores en general", q) for q in C.BUSQUEDAS_MERCADO]

    for ticker, nombre, consulta in busquedas:
        try:
            encontradas = buscar_noticias(consulta, dias=C.DIAS_NOTICIAS, maximo=C.MAX_NOTICIAS_POR_EMISORA)
        except Exception as e:  # una falla de red no debe detener toda la corrida
            print(f"  ! No se pudieron leer noticias de {nombre}: {e}", file=sys.stderr)
            errores += 1
            continue
        for n in encontradas:
            if (n["id"], ticker) in vistas:
                continue
            vistas.add((n["id"], ticker))
            try:
                ev = analizador.evaluar(n, nombre)
            except Exception as e:
                print(f"  ! Error analizando '{n['titulo'][:60]}': {e}", file=sys.stderr)
                errores += 1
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
    return todas, nuevas, errores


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
    """Deja órdenes pendientes para las carteras de la mañana (IA con noticias y macro).

    Se ejecutan después, en la corrida de la tarde, con el precio de APERTURA del día.
    """
    hoy_fecha = datetime.now(ZONA_MX).date()
    hoy = hoy_fecha.isoformat()
    # Solo cuentan noticias publicadas ANTES de la apertura (8:30), aunque la corrida se retrase:
    # así las órdenes que se ejecutan al precio de apertura nunca usan información posterior.
    apertura = datetime.combine(hoy_fecha, dtime(8, 30), tzinfo=ZONA_MX).astimezone(timezone.utc)
    puntos = puntuacion_noticias(evaluaciones, ahora=apertura)
    carteras = cargar_carteras()
    ordenes = {}

    bloqueos = leer_bloqueos(hoy)
    objetivo, motivos = estrategia_noticias(puntos, list(carteras["noticias_ia"].posiciones),
                                            [t for t in emisoras if t not in bloqueos])
    ordenes["noticias_ia"] = {"objetivo": objetivo, "motivos": motivos}

    # Cartera macro: precios de cierre de ayer + futuros del S&P 500 de la noche.
    inicio = (date.today() - timedelta(days=60)).isoformat()
    cierres, _ = descargar(list(emisoras) + [C.INDICE] + C.TICKERS_MACRO, inicio=inicio)
    senales = senales_macro(cierres, futuros=futuros_noche(C.FUTUROS_SP))
    obj_m, mot_m, explicacion = estrategia_macro(cierres, list(emisoras), senales)
    ordenes["macro"] = {"objetivo": obj_m, "motivos": mot_m}

    ARCH_ORDENES.write_text(json.dumps({"fecha": hoy, "carteras": ordenes}, indent=2, ensure_ascii=False))

    L = [f"# 🌅 Revisión de la mañana: {hoy}", "",
         "> ⚠️ Simulación con **dinero ficticio**. No es una recomendación de inversión.", "",
         f"Analizador: `{analizador.nombre}` · Noticias nuevas desde ayer: {len(nuevas)}", "",
         "## Órdenes para la apertura", "",
         "Se ejecutan con el **precio de apertura** del día y se registran en la corrida de la tarde.", ""]
    for nombre, o in ordenes.items():
        L += [f"### {CARTERAS[nombre]}", ""]
        if nombre == "macro":
            L += [f"*{explicacion}*", ""]
        actuales = set(carteras[nombre].posiciones)
        cambios = set(o["objetivo"]) ^ actuales
        if not cambios:
            L.append("Sin compras ni ventas (puede ajustar cantidades).")
        for t in sorted(cambios, key=lambda t: emisoras.get(t, (t,))[0]):
            accion = "COMPRAR" if t in o["objetivo"] else "VENDER"
            L.append(f"- **{accion}** {emisoras.get(t, (t,))[0]}: {o['motivos'].get(t, 'ya no cumple la regla')}")
        L.append("")
    L += ["## Noticias nuevas más importantes", ""]
    for ev in sorted(nuevas, key=lambda e: -abs(int(e["impacto"])) * float(e["confianza"]))[:10]:
        if int(ev["impacto"]) != 0:
            L.append(f"- **[{int(ev['impacto']):+d}]** {emisoras.get(ev['ticker'], ('Mercado',))[0]}: "
                     f"{ev['titulo']}: {ev.get('razon', '')}")
    (C.DIR_REPORTES / f"manana_{hoy}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"   Órdenes guardadas para la apertura del {hoy}. Macro: {explicacion}")
    return f"Órdenes para la apertura. {explicacion}"


def ejecutar_ordenes_manana(carteras, aperturas, fecha_precio):
    """Ejecuta las órdenes de la mañana al precio de apertura del día, si son de ese día."""
    if not ARCH_ORDENES.exists():
        return []
    ordenes = json.loads(ARCH_ORDENES.read_text())
    ARCH_ORDENES.unlink()  # se usan una sola vez
    if ordenes["fecha"] != fecha_precio or pd.Timestamp(fecha_precio) not in aperturas.index:
        print(f"   Órdenes de la mañana del {ordenes['fecha']} descartadas (no hubo apertura ese día).")
        return []
    if "carteras" not in ordenes:  # formato anterior: solo la cartera de la IA
        ordenes["carteras"] = {"noticias_ia": {"objetivo": ordenes["objetivo"], "motivos": ordenes["motivos"]}}
    precios_ap = aperturas.loc[pd.Timestamp(fecha_precio)].dropna()
    resultado = []
    for nombre, o in ordenes["carteras"].items():
        motivos = {t: "🌅 " + m + " (apertura)" for t, m in o["motivos"].items()}
        ops = carteras[nombre].rebalancear(o["objetivo"], precios_ap, motivos)
        resultado += [{**op, "fecha": fecha_precio} for op in ops]
        print(f"   {nombre}: {len(ops)} operaciones de la mañana al precio de apertura")
    return resultado


def decision_ml(carteras, cierres, validos, fecha_precio):
    """Cada ML_DIAS_REBALANCEO días hábiles, el modelo se reentrena y decide la cartera."""
    estado = json.loads(ARCH_ML.read_text()) if ARCH_ML.exists() else {}
    ultima = estado.get("ultima_fecha")
    if ultima and (cierres.index > pd.Timestamp(ultima)).sum() < C.ML_DIAS_REBALANCEO:
        return None, None, f"El modelo decide cada {C.ML_DIAS_REBALANCEO} días hábiles (última vez: {ultima})."
    probs, metricas = entrenar_y_predecir(cierres, validos)
    if not probs:
        return None, metricas, metricas.get("error", "Sin predicciones.")
    ARCH_ML.write_text(json.dumps({"ultima_fecha": fecha_precio}, indent=2))
    anexar_csv(C.DIR_DATOS / "ml_metricas.csv", [metricas],
               ["fecha", "n_entrenamiento", "prueba_desde", "auc", "exactitud", "aciertos_seguras",
                "n_seguras", "base"])
    anexar_csv(C.DIR_DATOS / "ml_probabilidades.csv",
               [{"fecha": fecha_precio, "ticker": t, "prob": p} for t, p in probs.items()],
               ["fecha", "ticker", "prob"])
    return estrategia_ml(probs, validos), metricas, "El modelo se reentrenó hoy."


def ultimas_probabilidades():
    """Probabilidades del último entrenamiento del modelo ({ticker: prob}, fecha)."""
    filas = leer_csv(C.DIR_DATOS / "ml_probabilidades.csv")
    if not filas:
        return {}, None
    ultima = max(f["fecha"] for f in filas)
    return {f["ticker"]: float(f["prob"]) for f in filas if f["fecha"] == ultima}, ultima


# ---------------------------------------------------------------- revisión cada hora
def leer_bloqueos(hoy):
    """Emisoras que la IA no debe recomprar (vendidas por emergencia hace poco)."""
    if not ARCH_BLOQUEOS.exists():
        return {}
    b = json.loads(ARCH_BLOQUEOS.read_text())
    return {t: hasta for t, hasta in b.items() if hasta >= hoy}


def reglas_emergencia(cartera, precios, cierre_ayer, costos, urgentes, puntos, bloqueos, hora):
    """Decide ventas y compras urgentes de la cartera de la IA.

    Regresa (objetivo {ticker: peso}, motivos, vendidas) o (None, {}, []) si no hay nada que hacer.
    """
    ventas, compras = {}, {}
    for t in cartera.posiciones:
        pr = precios.get(t)
        if pr is None:
            continue
        cambio_dia = pr / cierre_ayer[t] - 1 if t in cierre_ayer else 0.0
        cambio_compra = pr / costos[t] - 1 if t in costos else 0.0
        malas = [e for e in urgentes if e["ticker"] == t and int(e["impacto"]) <= -2]
        if malas:
            ventas[t] = f"⚡ {hora} Noticia urgente muy negativa: {malas[0]['titulo'][:90]}"
        elif cambio_dia <= C.STOP_DIA:
            ventas[t] = f"⚡ {hora} Stop-loss: cayó {cambio_dia:+.1%} hoy"
        elif cambio_compra <= C.STOP_COMPRA:
            ventas[t] = f"⚡ {hora} Stop-loss: {cambio_compra:+.1%} desde la compra"

    lugares = C.MAX_POSICIONES - (len(cartera.posiciones) - len(ventas))
    for e in sorted(urgentes, key=lambda e: -float(e["confianza"])):
        t = e["ticker"]
        if (lugares > 0 and int(e["impacto"]) >= 2 and t in precios and t not in cartera.posiciones
                and t not in bloqueos and t not in compras
                and puntos.get(t, (0.0,))[0] >= C.UMBRAL_COMPRA):
            compras[t] = f"⚡ {hora} Noticia urgente muy positiva: {e['titulo'][:90]}"
            lugares -= 1

    if not ventas and not compras:
        return None, {}, []
    objetivo = {t: w for t, w in cartera.pesos(precios).items() if t not in ventas}
    libre = max(0.0, 1.0 - sum(objetivo.values()))
    for t in compras:
        objetivo[t] = min(C.PESO_MAXIMO, libre / len(compras))
    return objetivo, {**ventas, **compras}, list(ventas)


def corrida_hora(emisoras, evaluaciones, nuevas):
    """Revisión con la Bolsa abierta: órdenes de la mañana y reglas de emergencia de la IA."""
    ahora = datetime.now(ZONA_MX)
    hoy = ahora.date().isoformat()
    precios_ahora, hora_barra = precios_intradia(list(emisoras) + [C.INDICE])
    if not precios_ahora:
        print("   La Bolsa no tiene operaciones hoy (cerrada o día festivo).")
        return 0, "La Bolsa no tuvo operaciones (cerrada o día festivo)."
    hora = f"{hora_barra:%H:%M}"
    inicio = (date.today() - timedelta(days=20)).isoformat()
    cierres, aperturas = descargar(list(emisoras) + [C.INDICE], inicio=inicio)
    ayer = cierres[cierres.index.date < ahora.date()]
    cierre_ayer = ayer.iloc[-1].dropna().to_dict() if not ayer.empty else {}
    # Para valuar emisoras sin precio de hoy se usa su último cierre.
    precios = pd.Series({**cierre_ayer, **precios_ahora})

    carteras = cargar_carteras()
    operaciones = []

    # 1) Órdenes de la mañana: se ejecutan en cuanto exista el precio de apertura de hoy.
    if ARCH_ORDENES.exists():
        fecha_ord = json.loads(ARCH_ORDENES.read_text())["fecha"]
        if fecha_ord != hoy or pd.Timestamp(hoy) in aperturas.index:
            operaciones += ejecutar_ordenes_manana(carteras, aperturas, hoy)

    # 2) Reglas de emergencia de la cartera de la IA.
    limite = datetime.now(timezone.utc) - timedelta(hours=C.URGENTE_HORAS)
    urgentes = [e for e in nuevas if e["ticker"] in emisoras and abs(int(e["impacto"])) >= 2
                and float(e["confianza"]) >= C.URGENTE_CONFIANZA and _a_fecha(e["fecha"]) >= limite]
    ops_previas = pd.DataFrame(leer_csv(ARCH_OPS))
    costos = costo_promedio(ops_previas, "noticias_ia") if not ops_previas.empty else {}
    bloqueos = leer_bloqueos(hoy)
    puntos = puntuacion_noticias(evaluaciones)
    ia = carteras["noticias_ia"]
    objetivo, motivos, vendidas = reglas_emergencia(ia, precios, cierre_ayer, costos, urgentes, puntos,
                                                    bloqueos, hora)
    if objetivo is not None:
        ops = ia.rebalancear(objetivo, precios, motivos)
        operaciones += [{**o, "fecha": hoy} for o in ops]
        hasta = (ahora.date() + timedelta(days=C.DIAS_BLOQUEO)).isoformat()
        bloqueos.update({t: hasta for t in vendidas})
        ARCH_BLOQUEOS.write_text(json.dumps(bloqueos, indent=2))

    for nombre, cartera in carteras.items():
        cartera.guardar(C.DIR_ESTADO / f"{nombre}.json")
    anexar_csv(ARCH_OPS, operaciones, CAMPOS_OPS)

    # 3) Bitácora del día.
    ruta = C.DIR_REPORTES / f"intradia_{hoy}.md"
    L = [] if ruta.exists() else [f"# ⚡ Revisiones con la Bolsa abierta: {hoy}", "",
                                   "> ⚠️ Simulación con **dinero ficticio**. Precios con ~15 min de retraso.", ""]
    L += [f"## {ahora:%H:%M} (precios de las {hora})", "",
          f"Noticias nuevas: {len(nuevas)} · urgentes (±2, confianza ≥ {C.URGENTE_CONFIANZA}): {len(urgentes)}", ""]
    for o in operaciones:
        L.append(f"- **{o['cartera']}** {o['tipo']} {o['acciones']:,} {emisoras.get(o['ticker'], (o['ticker'],))[0]} "
                 f"a ${o['precio']:,.2f}: {o['motivo']}")
    if not operaciones:
        L.append("Sin movimientos.")
    for t in ia.posiciones:
        if t in precios_ahora and t in cierre_ayer:
            L.append(f"- {emisoras[t][0]}: {precios_ahora[t] / cierre_ayer[t] - 1:+.2%} hoy")
    with ruta.open("a", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n\n")
    print(f"   {len(operaciones)} operaciones. Bitácora: reportes/intradia_{hoy}.md")
    return len(operaciones), f"Precios de las {hora}; {len(urgentes)} noticias urgentes."


def main():
    """Ejecuta la corrida y la registra en la bitácora, haya salido bien o mal."""
    inicio = ahora_utc()
    info = {"modo": "?"}
    try:
        _main(info)
    except BaseException as e:
        if isinstance(e, SystemExit) and e.code in (0, None):
            raise
        mensaje = str(e) if isinstance(e, SystemExit) else f"{type(e).__name__}: {e}"
        registrar(inicio, info.pop("modo"), "error", mensaje=mensaje, **info)
        raise
    registrar(inicio, info.pop("modo"), "ok", **info)


def _main(info):
    p = argparse.ArgumentParser()
    p.add_argument("--modo", choices=["cierre", "manana", "hora"], default="cierre")
    p.add_argument("--analizador", choices=["auto", "ollama", "reglas"], default="auto")
    p.add_argument("--limite", type=int, default=0, help="usar solo las primeras N emisoras (pruebas)")
    args = p.parse_args()
    info["modo"] = args.modo

    for d in (C.DIR_DATOS, C.DIR_ESTADO, C.DIR_REPORTES):
        d.mkdir(exist_ok=True)

    emisoras = dict(list(C.EMISORAS.items())[: args.limite]) if args.limite else C.EMISORAS
    analizador = {"auto": crear_analizador, "ollama": AnalizadorOllama,
                  "reglas": AnalizadorReglas}[args.analizador]()
    if args.analizador == "ollama" and not analizador.disponible():
        sys.exit(f"Ollama no está disponible o falta el modelo {C.OLLAMA_MODELO}. Ejecuta: ollama pull {C.OLLAMA_MODELO}")
    print(f"Analizador: {analizador.nombre}")
    info["analizador"] = analizador.nombre

    print("1-2) Leyendo y analizando noticias...")
    evaluaciones, nuevas, errores = actualizar_noticias(emisoras, analizador)
    info.update(noticias_nuevas=len(nuevas), errores_noticias=errores)
    print(f"   {len(nuevas)} noticias nuevas analizadas")

    if args.modo == "manana":
        print("3) Preparando órdenes para la apertura...")
        info["mensaje"] = corrida_manana(emisoras, analizador, evaluaciones, nuevas)
        return
    if args.modo == "hora":
        print("3) Revisión con la Bolsa abierta...")
        info["operaciones"], info["mensaje"] = corrida_hora(emisoras, evaluaciones, nuevas)
        return

    print("3) Descargando precios...")
    inicio = (date.today() - timedelta(days=365 * C.ANIOS_HISTORIA)).isoformat()
    cierres, aperturas = descargar(list(emisoras) + [C.INDICE] + C.TICKERS_MACRO, inicio=inicio)
    guardar_precios(cierres)
    fecha_precio = cierres.index[-1].date().isoformat()
    info["fecha_precios"] = fecha_precio
    precios = cierres.iloc[-1].dropna()
    validos = [t for t in emisoras if t in precios.index]

    # Evitar operar dos veces con el mismo precio de cierre.
    ya_operado = any(h["fecha"] == fecha_precio for h in leer_csv(ARCH_HIST))

    print("4) Decidiendo y operando...")
    puntos = puntuacion_noticias(evaluaciones)
    carteras = cargar_carteras()
    operaciones, resumen, notas = [], [], {}

    if ya_operado:
        print(f"   Ya se operó con los precios del {fecha_precio}; no se repiten operaciones.")
        info["mensaje"] = f"Sin precios nuevos (ya se había operado con los del {fecha_precio})."
    else:
        operaciones += ejecutar_ordenes_manana(carteras, aperturas, fecha_precio)
        objetivos = {
            "noticias_ia": estrategia_noticias(puntos, list(carteras["noticias_ia"].posiciones),
                                               [t for t in validos if t not in leer_bloqueos(fecha_precio)]),
            "momentum": estrategia_momentum(cierres[validos], validos),
            "indice": estrategia_indice(validos),
            # "macro" decide solo en la mañana; en la tarde conserva lo que tiene.
        }
        ml_obj, ml_met, notas["ml"] = decision_ml(carteras, cierres, validos, fecha_precio)
        if ml_obj is not None:
            objetivos["ml"] = ml_obj
        # ML + noticias: usa las probabilidades del último entrenamiento y las noticias de HOY,
        # así que puede cambiar todos los días aunque el modelo solo se reentrene cada 5.
        probs, fecha_probs = ultimas_probabilidades()
        if probs:
            obj_mn, mot_mn, _ = estrategia_ml_noticias(probs, puntos, validos)
            objetivos["ml_noticias"] = (obj_mn, mot_mn)
            notas["ml_noticias"] = (f"Probabilidades del modelo del {fecha_probs} + noticias de hoy "
                                    f"({len(obj_mn)} emisoras pasan el {C.ML_PROB_MINIMA:.0%}).")
        if ml_met and "auc" in ml_met:
            notas["ml"] += (f" Prueba fuera de muestra desde {ml_met['prueba_desde']}: AUC {ml_met['auc']:.2f}, "
                            f"exactitud {ml_met['exactitud']:.0%} (azar ≈ 50%).")
        for nombre, (objetivo, motivos) in objetivos.items():
            cartera = carteras[nombre]
            operaciones += [{**o, "fecha": fecha_precio} for o in cartera.rebalancear(objetivo, precios, motivos)]
        for nombre, cartera in carteras.items():
            cartera.guardar(C.DIR_ESTADO / f"{nombre}.json")
            resumen.append({"fecha": fecha_precio, "cartera": nombre,
                            "valor": round(cartera.valor(precios), 2),
                            "efectivo": round(cartera.efectivo, 2),
                            "posiciones": len(cartera.posiciones),
                            "ipc": round(float(precios.get(C.INDICE, float("nan"))), 2)})
        anexar_csv(ARCH_OPS, operaciones, CAMPOS_OPS)
        anexar_csv(ARCH_HIST, resumen, ["fecha", "cartera", "valor", "efectivo", "posiciones", "ipc"])

    info["operaciones"] = len(operaciones)
    print("5) Escribiendo reporte...")
    texto = escribir_reporte(fecha_precio, analizador, nuevas, puntos, carteras, precios, operaciones,
                             emisoras, notas)
    (C.DIR_REPORTES / f"{fecha_precio}.md").write_text(texto, encoding="utf-8")
    (C.DIR_REPORTES / "ULTIMO.md").write_text(texto, encoding="utf-8")
    print(f"   Listo: reportes/{fecha_precio}.md")


# ---------------------------------------------------------------- 5: reporte
def escribir_reporte(fecha, analizador, nuevas, puntos, carteras, precios, operaciones, emisoras, notas=None):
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

    for nombre, nota in (notas or {}).items():
        L += ["", f"**{CARTERAS[nombre]}:** {nota}"]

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
