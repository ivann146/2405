"""Interfaz gráfica del asistente de inversión.

Ejecutar con:
    streamlit run app.py
"""
import json
import sys
from datetime import timedelta
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))
import config as C  # noqa: E402
from estrategias import Parametros, _a_fecha, puntuacion_noticias  # noqa: E402
from metricas import (CONFIANZA_EXIGIDA, acierto, costo_promedio, curvas, riesgo,  # noqa: E402
                      suerte_o_habilidad, veredicto)
from simulacion import simular  # noqa: E402

st.set_page_config(page_title="Asistente de inversión IA", page_icon="📈", layout="wide")

NOMBRES_CARTERA = {"noticias_ia": "🤖 IA con noticias", "macro": "🌎 Wall Street + macro",
                   "ml": "🧠 Machine learning", "ml_noticias": "🧠🤖 Machine learning + noticias",
                   "momentum": "📈 Momentum (sin noticias)",
                   "indice": "🧺 Índice (todas por igual)", "IPC": "🇲🇽 IPC (referencia)"}
COLORES = {"🤖 IA con noticias": "#7c3aed", "🌎 Wall Street + macro": "#16a34a", "🧠 Machine learning": "#ec4899",
           "🧠🤖 Machine learning + noticias": "#ea580c",
           "📈 Momentum (sin noticias)": "#0ea5e9", "🧺 Índice (todas por igual)": "#94a3b8",
           "🇲🇽 IPC (referencia)": "#f59e0b"}
DESCRIPCION = {
    "noticias_ia": "Compra las emisoras con noticias positivas según la IA y vende las de noticias negativas.",
    "macro": "Mira a Wall Street y la economía antes de abrir: futuros del S&P 500, VIX (miedo) y el dólar. "
             "Si el peso se debilita compra exportadoras; si se fortalece, empresas domésticas. Con miedo "
             "en el mercado invierte solo una parte.",
    "ml": f"Un modelo de machine learning entrenado con {C.ANIOS_HISTORIA} años de precios estima la probabilidad "
          f"de que cada acción le gane al IPC en {C.ML_HORIZONTE} días. Compra las más probables (≥ "
          f"{C.ML_PROB_MINIMA:.0%}) y se reentrena cada {C.ML_DIAS_REBALANCEO} días hábiles.",
    "ml_noticias": f"La probabilidad del modelo de machine learning más un bono de noticias: cada punto de "
                   f"noticias (escala −2 a +2) suma o resta {C.ML_BONO_NOTICIAS * 100:.0f} puntos. Con noticias de "
                   f"{C.ML_VETO_NOTICIAS:+.0f} o menos no compra (veto). Pesos fijados de antemano.",
    "momentum": f"Control sin noticias: compra las que más subieron en {60} días.",
    "indice": "Control: todas las emisoras por igual, como comprar el IPC.",
}
ORDEN_CARTERAS = ["noticias_ia", "macro", "ml", "ml_noticias", "momentum", "indice"]
ZONA_MX = "America/Mexico_City"
# Cuadro al pasar el mouse: un renglón por cartera ("Nombre: $1,234,567") para que quepan todas.
HOVER_CARTERA = "%{fullData.name}: <b>$%{y:,.0f}</b><extra></extra>"
FUENTES_DATOS = {"Datos reales": C.RAIZ, "Datos de ejemplo": C.RAIZ / "demo"}


def nombre(t):
    return "Mercado en general" if t == "MERCADO" else C.EMISORAS.get(t, (t,))[0]


def hora_mx(fechas):
    """Convierte fechas guardadas en hora universal a texto en hora de la Ciudad de México."""
    return pd.to_datetime(fechas, utc=True, format="mixed").dt.tz_convert(ZONA_MX).dt.strftime("%Y-%m-%d %H:%M")


def texto_md(t):
    """Escapa caracteres que Streamlit interpretaría como formato ($ para fórmulas, *, _, #...)."""
    t = "" if t is None or (isinstance(t, float) and pd.isna(t)) else str(t)
    for c in "\\`*_#[]$<>|~":
        t = t.replace(c, "\\" + c)
    return t


def color_impacto(v):
    return "🟢" if v >= 0.5 else "🔴" if v <= -0.5 else "🟡"


# ---------------------------------------------------------------- carga de datos
@st.cache_data(show_spinner=False)
def cargar(base: str, _marca: float):
    base = Path(base)
    d = base / "datos"
    leer = lambda n: pd.read_csv(d / n) if (d / n).exists() else pd.DataFrame()  # noqa: E731
    datos = {"evaluaciones": leer("evaluaciones.csv"), "historial": leer("historial.csv"),
             "operaciones": leer("operaciones.csv"), "carteras": {},
             "ml_metricas": leer("ml_metricas.csv"), "ml_probabilidades": leer("ml_probabilidades.csv")}
    datos["precios"] = (pd.read_csv(d / "precios.csv", index_col=0, parse_dates=True)
                        if (d / "precios.csv").exists() else pd.DataFrame())
    for ruta in (base / "estado").glob("*.json"):
        datos["carteras"][ruta.stem] = json.loads(ruta.read_text())
    if not datos["evaluaciones"].empty:
        datos["evaluaciones"]["enlace"] = datos["evaluaciones"]["enlace"].fillna("")
    return datos


def marca_tiempo(base):
    archivos = list((base / "datos").glob("*.csv")) + list((base / "estado").glob("*.json"))
    return max((a.stat().st_mtime for a in archivos), default=0.0)


def hay_datos(base):
    return (base / "datos" / "historial.csv").exists()


# ---------------------------------------------------------------- barra lateral
st.sidebar.title("📈 Asistente de inversión IA")
st.sidebar.caption("Bolsa Mexicana · dinero ficticio")
opciones = [n for n, b in FUENTES_DATOS.items() if hay_datos(b)]
if not opciones:
    st.error("No hay datos todavía. Ejecuta `python src/ejecutar_dia.py` o `python src/generar_demo.py`.")
    st.stop()
fuente = st.sidebar.radio("Fuente de datos", opciones, index=0)
BASE = FUENTES_DATOS[fuente]
D = cargar(str(BASE), marca_tiempo(BASE))
EVS = D["evaluaciones"].to_dict("records")
PRECIOS = D["precios"]
HIST = D["historial"]
OPS = D["operaciones"]

pagina = st.sidebar.radio("Sección", ["🏠 Panel principal", "📰 Termómetro de noticias", "💼 Cartera",
                                       "🔁 Operaciones", "🎯 ¿La IA acierta?", "🎲 ¿Suerte o habilidad?", "🧠🤖 ML vs. noticias",
                                       "⚙️ Laboratorio", "🩺 Estado del sistema"])
st.sidebar.divider()
if fuente == "Datos de ejemplo":
    st.sidebar.warning("**Datos de ejemplo:** precios reales, pero **noticias inventadas** que a propósito "
                       "\"adivinan\" el futuro más de lo normal. Los resultados no prueban nada.")
st.sidebar.info("⚠️ Simulación educativa. No es recomendación de inversión.")

# ---------------------------------------------------------------- estado del sistema
# Horarios de las corridas automáticas (hora de la Ciudad de México, lunes a viernes) y cuánto
# esperar antes de considerar que una no llegó (GitHub a veces las retrasa y la de la IA tarda).
HORARIOS = {
    "manana": {"nombre": "🌅 Mañana", "horas": [(7, 17)], "tolerancia": 120},
    "hora": {"nombre": "⚡ Cada hora", "horas": [(h, 37) for h in range(9, 15)], "tolerancia": 75},
    "cierre": {"nombre": "🌆 Cierre", "horas": [(17, 17)], "tolerancia": 150},
}


def cargar_corridas():
    ruta = C.RAIZ / "datos" / "corridas.csv"  # siempre la de los datos reales
    if not ruta.exists():
        return pd.DataFrame()
    df = pd.read_csv(ruta)
    for c in ("inicio_utc", "fin_utc"):
        df[c] = pd.to_datetime(df[c], utc=True, format="mixed").dt.tz_convert(ZONA_MX)
    return df


def ultima_esperada(modo, ahora):
    """Última hora en que la corrida `modo` ya debió haber terminado (o None)."""
    h = HORARIOS[modo]
    for atras in range(0, 8):
        dia = (ahora - timedelta(days=atras)).date()
        if dia.weekday() >= 5:
            continue
        for hh, mm in sorted(h["horas"], reverse=True):
            prog = pd.Timestamp(dia.year, dia.month, dia.day, hh, mm, tz=ZONA_MX)
            if prog + timedelta(minutes=h["tolerancia"]) <= ahora:
                return prog
    return None


def revisar_sistema(corridas, ahora=None):
    """Regresa {modo: (semáforo, texto)} y la lista de problemas."""
    ahora = ahora or pd.Timestamp.now(tz=ZONA_MX)
    estado, problemas = {}, []
    if corridas.empty:
        return estado, problemas
    inicio_bitacora = corridas["inicio_utc"].min()
    for modo, h in HORARIOS.items():
        del_modo = corridas[corridas["modo"] == modo]
        esperada = ultima_esperada(modo, ahora)
        ultima = del_modo.iloc[-1] if not del_modo.empty else None
        ok = del_modo[del_modo["estado"] == "ok"]
        if ultima is not None and ultima["estado"] == "error":
            texto = f"Falló el {ultima['inicio_utc']:%d/%m a las %H:%M}: {ultima['mensaje']}"
            estado[modo] = ("🔴", texto)
            problemas.append(f"{h['nombre']}: {texto}")
        elif esperada is not None and esperada > inicio_bitacora and (ok.empty or ok["inicio_utc"].max() < esperada):
            texto = f"Debió correr el {esperada:%d/%m a las %H:%M} y no hay registro."
            estado[modo] = ("🔴", texto)
            problemas.append(f"{h['nombre']}: {texto}")
        elif ultima is None:
            estado[modo] = ("⏳", "Todavía no le ha tocado correr desde que existe la bitácora.")
        else:
            duracion = (ultima["fin_utc"] - ultima["inicio_utc"]).total_seconds() / 60
            texto = f"Última: {ultima['inicio_utc']:%d/%m %H:%M} ({duracion:.0f} min)"
            alerta = ""
            if pd.notna(ultima.get("errores_noticias")) and ultima["errores_noticias"] >= 10:
                alerta = f" · {int(ultima['errores_noticias'])} búsquedas de noticias fallaron"
                problemas.append(f"{h['nombre']}: muchas búsquedas de noticias fallaron "
                                 "(Google Noticias podría estar bloqueando).")
            if str(ultima.get("analizador", "")).startswith("reglas"):
                alerta += " · usó palabras clave en vez de la IA"
                problemas.append(f"{h['nombre']}: la IA no estuvo disponible, se usaron palabras clave.")
            estado[modo] = ("🟡" if alerta else "🟢", texto + alerta)
    return estado, problemas


CORRIDAS = cargar_corridas()
ESTADO_SISTEMA, PROBLEMAS = revisar_sistema(CORRIDAS)


fin_noticias = max((_a_fecha(e["fecha"]) for e in EVS), default=None)
PUNTOS = puntuacion_noticias(EVS, ahora=fin_noticias) if EVS else {"_MERCADO": (0.0, [])}
precios_hoy = PRECIOS.iloc[-1].dropna() if not PRECIOS.empty else pd.Series(dtype=float)


def dia_anterior(fecha):
    """Último día hábil con precios antes de `fecha` (o el día de calendario anterior)."""
    previos = PRECIOS.index[PRECIOS.index < fecha] if not PRECIOS.empty else []
    return previos[-1] if len(previos) else fecha - timedelta(days=1)


def con_inicio(cv):
    """Agrega a cada cartera un punto de partida con el capital inicial el día hábil anterior a su primer día.

    Así la gráfica muestra una línea desde el primer día de la simulación
    (con un solo punto no se podría dibujar ninguna línea). Las carteras que empezaron
    después (por ejemplo, las que se agregaron más tarde) arrancan en su propia fecha.
    """
    cv = cv.copy()
    cv.index = pd.to_datetime(cv.index)
    if cv.empty:
        return cv
    for col in cv.columns:
        primero = cv[col].first_valid_index()
        if primero is not None:
            cv.loc[dia_anterior(primero), col] = C.CAPITAL_INICIAL
    return cv.sort_index()


def curva_con_ipc():
    cv = con_inicio(curvas(HIST).rename(columns=NOMBRES_CARTERA))
    # El IPC se compara contra su cierre del día anterior al inicio, igual que las carteras.
    if not PRECIOS.empty and C.INDICE in PRECIOS:
        ipc = PRECIOS[C.INDICE].reindex(cv.index).astype(float)
        if pd.notna(ipc.iloc[0]):
            cv[NOMBRES_CARTERA["IPC"]] = C.CAPITAL_INICIAL * ipc / ipc.iloc[0]
    orden = [NOMBRES_CARTERA[k] for k in ORDEN_CARTERAS + ["IPC"]]
    return cv[[c for c in orden if c in cv.columns]]


# ================================================================ 1. PANEL PRINCIPAL
if pagina == "🏠 Panel principal":
    st.title("🏠 Panel principal")
    if PROBLEMAS:
        st.error("**⚠️ Algo falló en las corridas automáticas.** Revisa la sección **🩺 Estado del sistema**.  \n"
                 + "  \n".join(f"• {p}" for p in PROBLEMAS))
    cv = curva_con_ipc()
    st.caption(f"Del {cv.index[0]:%d/%m/%Y} al {cv.index[-1]:%d/%m/%Y} · capital inicial "
               f"${C.CAPITAL_INICIAL:,.0f} por cartera")

    cols = [c for _ in range(0, len(cv.columns), 3) for c in st.columns(3)]
    for col, nom in zip(cols, cv.columns):
        serie = cv[nom].dropna()
        hoy, ayer = serie.iloc[-1], serie.iloc[-2] if len(serie) > 1 else serie.iloc[-1]
        col.metric(nom, f"${hoy:,.0f}", f"{hoy / ayer - 1:+.2%} hoy")
        col.caption(f"Total: **{hoy / C.CAPITAL_INICIAL - 1:+.2%}**")

    if not OPS.empty:
        urgentes = OPS[(OPS["fecha"] == OPS["fecha"].max()) & OPS["motivo"].astype(str).str.startswith("⚡")]
        if not urgentes.empty:
            st.subheader(f"⚡ Movimientos de emergencia del {urgentes['fecha'].iloc[0]}")
            for _, o in urgentes.iterrows():
                icono = "🔴" if o["tipo"] == "VENTA" else "🟢"
                st.warning(f"{icono} **{o['tipo'].title()}** de {int(o['acciones']):,} acciones de "
                           f"**{nombre(o['ticker'])}** a ${float(o['precio']):,.2f}: {o['motivo']}")

    st.subheader("🏁 La carrera: ¿quién va ganando?")
    if len(cv) <= 3:
        st.info(f"📅 Llevamos {len(cv) - 1} día(s) de simulación. La gráfica se irá llenando con cada día hábil.")
    fig = px.line(cv, x=cv.index, y=cv.columns, color_discrete_map=COLORES, markers=len(cv) <= 30,
                  labels={"value": "Valor (MXN)", "x": "", "variable": ""})
    fig.add_hline(y=C.CAPITAL_INICIAL, line_dash="dot", line_color="gray", annotation_text="capital inicial")
    fig.update_traces(hovertemplate=HOVER_CARTERA)
    fig.update_layout(hovermode="x unified", hoverlabel=dict(namelength=-1), legend=dict(orientation="h", y=1.1, title=None), height=430,
                      xaxis_title=None)
    fig.update_xaxes(tickformat="%d %b", dtick=86400000 if len(cv) <= 15 else None)
    st.plotly_chart(fig, width="stretch")
    st.caption("🎲 ¿La que va ganando es mejor o solo tiene suerte? Revisa la sección **¿Suerte o habilidad?**")

    st.subheader("🚦 Ánimo del mercado según las noticias")
    tono, notas = PUNTOS["_MERCADO"]
    c1, c2 = st.columns([1, 3])
    estado = "Positivo" if tono >= 0.5 else "Negativo" if tono <= -0.5 else "Neutral"
    c1.markdown(f"<div style='font-size:72px;text-align:center'>{color_impacto(tono)}</div>"
                f"<div style='text-align:center;font-size:22px'><b>{estado}</b><br>{tono:+.2f}</div>",
                unsafe_allow_html=True)
    with c2:
        if notas:
            for ev in notas:
                st.markdown(f"**[{int(ev['impacto']):+d}]** {ev['titulo']}  \n*{ev.get('razon', '')}*")
        else:
            st.write("Sin noticias recientes del mercado.")


# ================================================================ 2. TERMÓMETRO
elif pagina == "📰 Termómetro de noticias":
    st.title("📰 Termómetro de noticias")
    if not EVS:
        st.info("Todavía no hay noticias analizadas.")
        st.stop()
    mercado = PUNTOS["_MERCADO"][0]
    ev_df = D["evaluaciones"].copy()
    ev_df["fecha_dt"] = pd.to_datetime(ev_df["fecha"], utc=True, format="mixed").dt.tz_convert(ZONA_MX)
    ev_df["fecha"] = ev_df["fecha_dt"].dt.strftime("%Y-%m-%d %H:%M")  # hora de México
    recientes = ev_df[ev_df["fecha_dt"] >= ev_df["fecha_dt"].max() - timedelta(days=6 * C.DIAS_VIDA_NOTICIA)]
    conteo = recientes["ticker"].value_counts()
    filas = [{"emisora": nombre(t), "ticker": t,
              "puntuación": PUNTOS.get(t, (0.5 * mercado, []))[0],
              "noticias": int(conteo.get(t, 0))} for t in C.EMISORAS]
    tabla = pd.DataFrame(filas)

    st.subheader("🗺️ Mapa de calor de las emisoras")
    st.caption("Color = tono de sus noticias recientes (−2 muy negativo, +2 muy positivo). "
               "Tamaño = cuántas noticias tiene.")
    fig = px.treemap(tabla, path=[px.Constant("IPC"), "emisora"], values=tabla["noticias"] + 1,
                     color="puntuación", color_continuous_scale="RdYlGn", range_color=[-2, 2],
                     custom_data=["ticker", "noticias", "puntuación"])
    fig.update_traces(texttemplate="<b>%{label}</b><br>%{customdata[2]:+.2f}",
                      hovertemplate="<b>%{label}</b> (%{customdata[0]})<br>Puntuación: %{customdata[2]:+.2f}"
                                    "<br>Noticias: %{customdata[1]}<extra></extra>")
    fig.update_layout(height=520, margin=dict(t=10, l=0, r=0, b=0))
    st.plotly_chart(fig, width="stretch")

    st.subheader("🔎 Noticias analizadas por la IA")
    c1, c2, c3 = st.columns([2, 2, 2])
    opciones_em = ["Todas"] + sorted(ev_df["ticker"].unique(), key=nombre)
    em = c1.selectbox("Emisora", opciones_em, format_func=lambda t: t if t == "Todas" else nombre(t))
    dmin, dmax = ev_df["fecha_dt"].min().date(), ev_df["fecha_dt"].max().date()
    rango = c2.date_input("Fechas", (max(dmin, dmax - timedelta(days=14)), dmax), min_value=dmin, max_value=dmax)
    imps = c3.multiselect("Calificación", [2, 1, 0, -1, -2], default=[2, 1, -1, -2],
                          format_func=lambda v: f"{v:+d}")
    f = ev_df[ev_df["impacto"].isin(imps)]
    if em != "Todas":
        f = f[f["ticker"] == em]
    if isinstance(rango, tuple) and len(rango) == 2:
        f = f[(f["fecha_dt"].dt.date >= rango[0]) & (f["fecha_dt"].dt.date <= rango[1])]
    f = f.sort_values("fecha_dt", ascending=False).assign(
        emisora=lambda x: x["ticker"].map(nombre),
        tono=lambda x: x["impacto"].map(lambda v: color_impacto(v) + f" {v:+d}"))
    c1, c2 = st.columns([3, 1])
    c1.caption(f"{len(f)} noticias")
    vista = c2.radio("Vista", ["Tarjetas", "Tabla"], horizontal=True, label_visibility="collapsed")
    if vista == "Tarjetas":
        POR_PAGINA = 20
        paginas = max(1, -(-len(f) // POR_PAGINA))
        pag = st.number_input(f"Página (de {paginas})", 1, paginas, 1) if paginas > 1 else 1
        for _, ev in f.iloc[(pag - 1) * POR_PAGINA: pag * POR_PAGINA].iterrows():
            with st.container(border=True):
                enlace = f" · [abrir noticia ↗]({ev['enlace']})" if ev.get("enlace") else ""
                st.markdown(f"**{ev['tono']}** · **{ev['emisora']}** · {ev['fecha']} · "
                            f"{texto_md(ev.get('fuente', ''))}{enlace}")
                st.markdown(f"##### {texto_md(ev['titulo'])}")
                st.markdown(f"🧠 {texto_md(ev.get('razon', ''))}")
                st.caption(f"Confianza: {float(ev['confianza']):.0%} · Horizonte: {ev.get('horizonte', '')}")
    else:
        st.dataframe(
            f[["fecha", "emisora", "tono", "titulo", "razon", "confianza", "horizonte", "fuente", "enlace"]],
            hide_index=True, width="stretch", height=420,
            column_config={"tono": "Calificación", "titulo": st.column_config.TextColumn("Noticia", width="large"),
                           "razon": st.column_config.TextColumn("Razón de la IA", width="large"),
                           "confianza": st.column_config.ProgressColumn("Confianza", min_value=0, max_value=1,
                                                                        format="%.2f"),
                           "enlace": st.column_config.LinkColumn("Enlace", display_text="abrir")})
        st.caption("En la tabla el texto largo se corta: pasa el mouse sobre la celda o usa la vista de tarjetas.")


# ================================================================ 3. CARTERA
elif pagina == "💼 Cartera":
    st.title("💼 Cartera")
    disponibles = [c for c in ORDEN_CARTERAS if c in D["carteras"]]
    cart = st.selectbox("Cartera", disponibles, format_func=lambda c: NOMBRES_CARTERA[c])
    st.caption(DESCRIPCION[cart])
    datos_c = D["carteras"][cart]
    costos = costo_promedio(OPS, cart) if not OPS.empty else {}
    filas = []
    for t, n in datos_c["posiciones"].items():
        pr = float(precios_hoy.get(t, float("nan")))
        costo = costos.get(t, float("nan"))
        filas.append({"emisora": nombre(t), "ticker": t, "acciones": n, "costo promedio": costo,
                      "precio actual": pr, "valor": n * pr, "ganancia %": pr / costo - 1 if costo else None})
    pos = pd.DataFrame(filas)
    total = datos_c["efectivo"] + (pos["valor"].sum() if not pos.empty else 0)

    c1, c2, c3 = st.columns(3)
    c1.metric("Valor total", f"${total:,.0f}", f"{total / C.CAPITAL_INICIAL - 1:+.2%} desde el inicio")
    c2.metric("Efectivo", f"${datos_c['efectivo']:,.0f}")
    c3.metric("Comisiones pagadas", f"${datos_c.get('comisiones_pagadas', 0):,.0f}")

    c1, c2 = st.columns([2, 3])
    with c1:
        pastel = pd.concat([pos[["emisora", "valor"]] if not pos.empty else pd.DataFrame(),
                            pd.DataFrame([{"emisora": "💵 Efectivo", "valor": datos_c["efectivo"]}])])
        fig = px.pie(pastel, names="emisora", values="valor", hole=0.45,
                     color_discrete_sequence=px.colors.qualitative.Pastel)
        fig.update_layout(height=380, margin=dict(t=10, b=10), legend=dict(orientation="h"))
        st.plotly_chart(fig, width="stretch")
    with c2:
        if pos.empty:
            st.info("La cartera está toda en efectivo.")
        else:
            st.dataframe(pos.sort_values("valor", ascending=False).drop(columns="ticker"),
                         hide_index=True, width="stretch",
                         column_config={"costo promedio": st.column_config.NumberColumn(format="$%.2f"),
                                        "precio actual": st.column_config.NumberColumn(format="$%.2f"),
                                        "valor": st.column_config.NumberColumn(format="$%,.0f"),
                                        "ganancia %": st.column_config.NumberColumn(format="percent")})

    if cart == "noticias_ia" and not pos.empty:
        st.subheader("🧠 ¿Por qué la IA tiene cada acción?")
        for t in pos.sort_values("valor", ascending=False)["ticker"]:
            pts, notas = PUNTOS.get(t, (0.0, []))
            with st.expander(f"{color_impacto(pts)} **{nombre(t)}**: puntuación de noticias {pts:+.2f}"):
                compras = OPS[(OPS["cartera"] == cart) & (OPS["ticker"] == t) & (OPS["tipo"] == "COMPRA")]
                if not compras.empty:
                    u = compras.iloc[-1]
                    st.markdown(f"**Última compra:** {u['fecha']} · {int(u['acciones']):,} acciones a "
                                f"${float(u['precio']):,.2f} · *{u['motivo']}*")
                st.markdown("**Noticias que más pesan hoy:**" if notas else "Sin noticias recientes.")
                for ev in notas:
                    enlace = f" [↗]({ev['enlace']})" if ev.get("enlace") else ""
                    st.markdown(f"- **[{int(ev['impacto']):+d}]** {ev['titulo']} *({ev.get('fuente', '')})*{enlace}"
                                f"  \n  {ev.get('razon', '')}")
    elif not pos.empty and not OPS.empty:
        st.subheader("🧐 ¿Por qué tiene cada acción?")
        for t in pos.sort_values("valor", ascending=False)["ticker"]:
            compras = OPS[(OPS["cartera"] == cart) & (OPS["ticker"] == t) & (OPS["tipo"] == "COMPRA")]
            if not compras.empty:
                u = compras.iloc[-1]
                st.markdown(f"- **{nombre(t)}** (comprada el {u['fecha']}): *{u['motivo']}*")


# ================================================================ 4. OPERACIONES
elif pagina == "🔁 Operaciones":
    st.title("🔁 Historial de operaciones")
    if OPS.empty:
        st.info("Todavía no hay operaciones.")
        st.stop()
    c1, c2 = st.columns(2)
    cart = c1.selectbox("Cartera", [c for c in ORDEN_CARTERAS if c in set(OPS["cartera"])],
                        format_func=lambda c: NOMBRES_CARTERA[c])
    ops = OPS[OPS["cartera"] == cart]
    tickers_ops = sorted(ops["ticker"].unique(), key=nombre)
    t = c2.selectbox("Emisora para la gráfica", tickers_ops, format_func=nombre)

    st.subheader(f"📉 {nombre(t)}: precio y operaciones")
    inicio = pd.to_datetime(HIST["fecha"]).min() - timedelta(days=30)
    serie = PRECIOS.loc[PRECIOS.index >= inicio, t].dropna()
    fig = go.Figure(go.Scatter(x=serie.index, y=serie, name="Precio", line=dict(color="#64748b")))
    for tipo, simbolo, color in (("COMPRA", "triangle-up", "#16a34a"), ("VENTA", "triangle-down", "#dc2626")):
        o = ops[(ops["ticker"] == t) & (ops["tipo"] == tipo)]
        fig.add_trace(go.Scatter(x=pd.to_datetime(o["fecha"]), y=o["precio"], mode="markers", name=tipo.title(),
                                 marker=dict(symbol=simbolo, size=14, color=color, line=dict(width=1, color="white")),
                                 text=o["motivo"], customdata=o["acciones"],
                                 hovertemplate="%{x|%d/%m/%Y}<br>$%{y:,.2f} · %{customdata:,} acciones"
                                               "<br>%{text}<extra>" + tipo.title() + "</extra>"))
    fig.update_layout(height=420, hovermode="closest", legend=dict(orientation="h", y=1.1),
                      yaxis_title="Precio (MXN)")
    st.plotly_chart(fig, width="stretch")

    st.subheader("🗓️ Todas las operaciones")
    tipos = st.multiselect("Tipo", ["COMPRA", "VENTA"], default=["COMPRA", "VENTA"])
    tabla = ops[ops["tipo"].isin(tipos)].assign(emisora=lambda x: x["ticker"].map(nombre))
    tabla = tabla.iloc[::-1]
    st.dataframe(tabla[["fecha", "tipo", "emisora", "acciones", "precio", "monto", "comision", "motivo"]],
                 hide_index=True, width="stretch", height=400,
                 column_config={"precio": st.column_config.NumberColumn(format="$%.2f"),
                                "monto": st.column_config.NumberColumn(format="$%,.0f"),
                                "comision": st.column_config.NumberColumn("Comisión", format="$%.2f")})


# ================================================================ 5. ¿ACIERTA?
elif pagina == "🎯 ¿La IA acierta?":
    st.title("🎯 ¿La IA acierta?")
    dias = st.slider("Días hábiles después de la noticia para medir", 1, 20, 5)
    st.caption("Para cada noticia calificada como positiva o negativa, se compara el precio antes de la noticia "
               f"con el de {dias} días después, **descontando lo que hizo el IPC**. Acierta si la acción le "
               "ganó al IPC tras una noticia positiva, o perdió contra él tras una negativa.")
    ac = acierto(EVS, PRECIOS, dias=dias)
    if ac.empty:
        st.info("Todavía no hay suficientes días de datos después de las noticias para medir aciertos.")
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Noticias evaluables", f"{len(ac):,}")
        c2.metric("Aciertos", f"{ac['acierto'].mean():.1%}", f"{ac['acierto'].mean() - 0.5:+.1%} vs. azar (50%)")
        fuertes = ac[ac["impacto"].abs() == 2]
        c3.metric("Aciertos en noticias ±2", f"{fuertes['acierto'].mean():.1%}" if len(fuertes) else "-")
        seguras = ac[ac["confianza"] >= 0.7]
        c4.metric("Aciertos con confianza ≥ 0.7", f"{seguras['acierto'].mean():.1%}" if len(seguras) else "-")

        c1, c2 = st.columns(2)
        with c1:
            por_imp = ac.groupby("impacto")["acierto"].agg(["mean", "count"]).reset_index()
            fig = px.bar(por_imp, x="impacto", y="mean", text=por_imp["mean"].map("{:.0%}".format),
                         labels={"impacto": "Calificación de la IA", "mean": "% de aciertos"},
                         title="Aciertos por calificación", color="impacto",
                         color_continuous_scale="RdYlGn", range_color=[-2, 2])
            fig.add_hline(y=0.5, line_dash="dot", annotation_text="azar")
            fig.update_layout(coloraxis_showscale=False, yaxis_tickformat=".0%", height=380)
            st.plotly_chart(fig, width="stretch")
        with c2:
            cajas = ac.assign(cal=ac["impacto"].map("{:+d}".format))
            fig = px.box(cajas, x="cal", y="exceso", points=False, color="cal",
                         category_orders={"cal": ["-2", "-1", "+1", "+2"]},
                         color_discrete_map={"-2": "#b91c1c", "-1": "#f87171", "+1": "#4ade80", "+2": "#15803d"},
                         labels={"cal": "Calificación de la IA", "exceso": "Rendimiento vs. IPC"},
                         title="¿Cuánto se movió la acción después?")
            fig.add_hline(y=0, line_dash="dot")
            fig.update_layout(showlegend=False, yaxis_tickformat=".0%", height=380)
            st.plotly_chart(fig, width="stretch")

        st.subheader("😬 Las noticias en las que más se equivocó")
        errores = ac[~ac["acierto"]].assign(error=lambda x: x["exceso"].abs()).nlargest(10, "error")
        st.dataframe(errores.assign(emisora=errores["ticker"].map(nombre), fecha=hora_mx(errores["fecha"]))[
            ["fecha", "emisora", "impacto", "titulo", "razon", "exceso"]],
            hide_index=True, width="stretch",
            column_config={"exceso": st.column_config.NumberColumn("Lo que pasó vs. IPC", format="percent"),
                           "titulo": st.column_config.TextColumn("Noticia", width="large")})

    st.subheader("🧠 ¿Y el modelo de machine learning?")
    mm = D["ml_metricas"]
    if mm.empty or "auc" not in mm:
        st.info("El modelo todavía no se ha entrenado con estos datos.")
    else:
        u = mm.dropna(subset=["auc"]).iloc[-1]
        st.caption(f"Cada vez que se reentrena, el modelo se pone a prueba con los meses que **no vio** al "
                   f"entrenar (desde el {u['prueba_desde']}). Si no supera claramente al azar, no hay que "
                   "confiar en él.")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Exactitud", f"{u['exactitud']:.1%}", f"{u['exactitud'] - 0.5:+.1%} vs. azar (50%)")
        c2.metric("AUC", f"{u['auc']:.3f}", help="0.5 = azar; 1.0 = perfecto. Arriba de 0.55 ya sería notable.")
        c3.metric("Aciertos cuando está seguro", f"{u['aciertos_seguras']:.1%}" if pd.notna(u["aciertos_seguras"])
                  else "-", help=f"Solo las predicciones con probabilidad ≥ {C.ML_PROB_MINIMA:.0%}")
        c4.metric("Casos de prueba seguros", f"{int(u['n_seguras']):,}")
        pr = D["ml_probabilidades"]
        if not pr.empty:
            ult = pr[pr["fecha"] == pr["fecha"].max()].assign(emisora=lambda x: x["ticker"].map(nombre))
            ult = ult.sort_values("prob", ascending=True)
            fig = px.bar(ult, x="prob", y="emisora", orientation="h", color="prob", range_color=[0.4, 0.6],
                         color_continuous_scale="RdYlGn", text=ult["prob"].map("{:.0%}".format),
                         labels={"prob": f"Probabilidad de ganarle al IPC en {C.ML_HORIZONTE} días", "emisora": ""},
                         title=f"Lo que predijo el modelo el {ult['fecha'].iloc[0]}")
            fig.add_vline(x=C.ML_PROB_MINIMA, line_dash="dot", annotation_text="mínimo para comprar")
            fig.update_layout(coloraxis_showscale=False, xaxis_tickformat=".0%", height=max(400, 22 * len(ult)))
            st.plotly_chart(fig, width="stretch")

    st.subheader("⚖️ Riesgo y rendimiento de cada cartera")
    r = riesgo(curva_con_ipc())
    if not r.empty:
        st.dataframe(r, width="stretch", column_config={
            "rendimiento": st.column_config.NumberColumn("Rendimiento", format="percent"),
            "rendimiento_anualizado": st.column_config.NumberColumn("Rend. anualizado", format="percent"),
            "volatilidad_anual": st.column_config.NumberColumn("Volatilidad anual", format="percent"),
            "peor_caida": st.column_config.NumberColumn("Peor caída", format="percent"),
            "sharpe": st.column_config.NumberColumn("Sharpe", format="%.2f")})
        st.caption("**Peor caída:** lo máximo que llegó a perder desde su punto más alto. **Sharpe:** rendimiento "
                   "por unidad de riesgo (más alto es mejor; aquí sin restar la tasa libre de riesgo).")


# ================================================================ 6. ML VS. NOTICIAS
elif pagina == "🧠🤖 ML vs. noticias":
    from ml import estrategia_ml_noticias
    st.title("🧠🤖 Machine learning vs. noticias vs. las dos juntas")
    st.caption(f"¿Las noticias le agregan algo al modelo? La cartera combinada suma a la probabilidad del modelo "
               f"**{C.ML_BONO_NOTICIAS * 100:.0f} puntos por cada punto de noticias** y no compra si las noticias "
               f"son de **{C.ML_VETO_NOTICIAS:+.0f} o menos**.")
    if fuente == "Datos de ejemplo":
        st.warning("En los datos de ejemplo las noticias son inventadas y \"adivinan\" el futuro: aquí las carteras "
                   "con noticias siempre se verán mejor. Solo los datos reales dicen la verdad.")

    tres = [NOMBRES_CARTERA[k] for k in ("noticias_ia", "ml", "ml_noticias", "IPC")]
    cv = curva_con_ipc()
    cv = cv[[c for c in tres if c in cv.columns]]
    if cv.shape[1] <= 1:
        st.info("Las carteras de machine learning todavía no tienen historia. Aparecerán después de la próxima "
                "corrida de la tarde.")
    else:
        fig = px.line(cv, x=cv.index, y=cv.columns, color_discrete_map=COLORES, markers=len(cv) <= 30,
                      labels={"value": "Valor (MXN)", "x": "", "variable": ""})
        fig.add_hline(y=C.CAPITAL_INICIAL, line_dash="dot", line_color="gray")
        fig.update_traces(hovertemplate=HOVER_CARTERA)
        fig.update_layout(hovermode="x unified", hoverlabel=dict(namelength=-1), legend=dict(orientation="h", y=1.1, title=None), height=420,
                          xaxis_title=None)
        fig.update_xaxes(tickformat="%d %b", dtick=86400000 if len(cv) <= 15 else None)
        st.plotly_chart(fig, width="stretch")
        r = riesgo(cv)
        if not r.empty:
            inv = {v: k for k, v in NOMBRES_CARTERA.items()}
            r["operaciones"] = [str(int((OPS["cartera"] == inv[c]).sum())) if not OPS.empty and c in inv
                                and inv[c] != "IPC" else "-" for c in r.index]
            st.dataframe(r, width="stretch", column_config={
                "cartera": "Cartera", "operaciones": "Operaciones",
                "rendimiento": st.column_config.NumberColumn("Rendimiento", format="percent"),
                "rendimiento_anualizado": st.column_config.NumberColumn("Rend. anualizado", format="percent"),
                "volatilidad_anual": st.column_config.NumberColumn("Volatilidad anual", format="percent"),
                "peor_caida": st.column_config.NumberColumn("Peor caída", format="percent"),
                "sharpe": st.column_config.NumberColumn("Sharpe", format="%.2f")})

    pr = D["ml_probabilidades"]
    if pr.empty:
        st.info("El modelo todavía no ha hecho predicciones.")
        st.stop()

    st.subheader("📋 Lo que piensa cada una hoy")
    ultima = pr["fecha"].max()
    probs = dict(zip(pr.loc[pr["fecha"] == ultima, "ticker"], pr.loc[pr["fecha"] == ultima, "prob"]))
    _, _, tabla = estrategia_ml_noticias(probs, PUNTOS, list(probs))
    tabla = pd.DataFrame(tabla)
    tabla["emisora"] = tabla["ticker"].map(nombre)
    si_no = lambda b: "✅ compra" if b else "—"  # noqa: E731
    tabla["🧠 ML"] = (tabla["prob_modelo"] >= C.ML_PROB_MINIMA).map(si_no)
    tabla["🤖 Noticias"] = (tabla["noticias"] >= C.UMBRAL_COMPRA).map(si_no)
    tabla["🧠🤖 Juntas"] = [("🚫 veto" if v else si_no(c)) for v, c in zip(tabla["veto"], tabla["compra"])]
    tabla = tabla.sort_values("prob_final", ascending=False)
    st.caption(f"Probabilidades del modelo del {ultima}; noticias al día de hoy.")
    st.dataframe(tabla[["emisora", "prob_modelo", "noticias", "prob_final", "🧠 ML", "🤖 Noticias", "🧠🤖 Juntas"]],
                 hide_index=True, width="stretch", height=420, column_config={
                     "prob_modelo": st.column_config.NumberColumn("Prob. del modelo", format="percent"),
                     "noticias": st.column_config.NumberColumn("Puntuación de noticias", format="%+.2f"),
                     "prob_final": st.column_config.NumberColumn("Prob. con noticias", format="percent")})

    st.subheader("⚖️ Cuando no estaban de acuerdo, ¿quién tuvo razón?")
    st.caption(f"Para cada día en que el modelo hizo predicciones, se mira qué hizo cada acción en los "
               f"{C.ML_HORIZONTE} días siguientes **contra el IPC**.")
    filas = []
    fechas_px = PRECIOS.index
    for f, grupo in pr.groupby("fecha"):
        pos = fechas_px.searchsorted(pd.Timestamp(f))
        if pos >= len(fechas_px) or pos + C.ML_HORIZONTE >= len(fechas_px) or C.INDICE not in PRECIOS:
            continue
        corte = pd.Timestamp(f).tz_localize("UTC") + timedelta(hours=21)
        pts = puntuacion_noticias(EVS, ahora=corte.to_pydatetime()) if EVS else {}
        p0, p1 = PRECIOS.iloc[pos], PRECIOS.iloc[pos + C.ML_HORIZONTE]
        ipc = p1[C.INDICE] / p0[C.INDICE] - 1
        for t, prob in zip(grupo["ticker"], grupo["prob"]):
            if t not in PRECIOS or pd.isna(p0[t]) or pd.isna(p1[t]):
                continue
            filas.append({"ml": prob >= C.ML_PROB_MINIMA, "nota": pts.get(t, (0.0, []))[0],
                          "exceso": p1[t] / p0[t] - 1 - ipc})
    if not filas:
        st.info(f"Todavía no hay predicciones con {C.ML_HORIZONTE} días de resultados. Vuelve en una semana.")
    else:
        df = pd.DataFrame(filas)
        grupos = {
            "🧠🤖 Los dos a favor": df["ml"] & (df["nota"] >= C.UMBRAL_COMPRA),
            "🧠 Solo el modelo a favor": df["ml"] & (df["nota"] < C.UMBRAL_COMPRA),
            "🤖 Solo las noticias a favor": ~df["ml"] & (df["nota"] >= C.UMBRAL_COMPRA),
            "⚔️ Modelo a favor, noticias en contra": df["ml"] & (df["nota"] <= C.ML_VETO_NOTICIAS),
            "➖ Ninguno a favor (referencia)": ~df["ml"] & (df["nota"] < C.UMBRAL_COMPRA),
        }
        res = pd.DataFrame([{"situación": g, "casos": int(m.sum()),
                             "rendimiento promedio vs. IPC": df.loc[m, "exceso"].mean() if m.any() else None,
                             "% que le ganó al IPC": (df.loc[m, "exceso"] > 0).mean() if m.any() else None}
                            for g, m in grupos.items()])
        st.dataframe(res, hide_index=True, width="stretch", column_config={
            "rendimiento promedio vs. IPC": st.column_config.NumberColumn(format="percent"),
            "% que le ganó al IPC": st.column_config.NumberColumn(format="percent")})
        st.caption("Si \"Los dos a favor\" le gana a \"Solo el modelo a favor\", las noticias están aportando. "
                   "Con pocos casos, las diferencias pueden ser pura suerte.")


# ================================================================ 7. LABORATORIO
elif pagina == "⚙️ Laboratorio":
    st.title("⚙️ Laboratorio")
    tab1, tab2 = st.tabs(["🧪 ¿Y si cambio las reglas?", "🗞️ Analizar una noticia"])

    with tab1:
        st.caption("Repite la simulación con las **mismas noticias y precios**, pero con otras reglas. "
                   "Cuidado: si ajustas las reglas hasta que salga bien, te engañas a ti mismo (*sobreajuste*).")
        c1, c2, c3 = st.columns(3)
        p = Parametros(
            umbral_compra=c1.slider("Puntuación mínima para comprar", 0.0, 2.0, C.UMBRAL_COMPRA, 0.1),
            umbral_venta=c1.slider("Vender si la puntuación baja de", -2.0, 0.0, C.UMBRAL_VENTA, 0.1),
            max_posiciones=c2.slider("Máximo de emisoras", 1, 15, C.MAX_POSICIONES),
            peso_maximo=c2.slider("Peso máximo por emisora", 0.05, 1.0, C.PESO_MAXIMO, 0.05),
            dias_vida_noticia=c3.slider("Vida media de una noticia (días)", 0.5, 10.0, C.DIAS_VIDA_NOTICIA, 0.5),
            peso_mercado=c3.slider("Peso de las noticias del mercado", 0.0, 1.0, 0.5, 0.1),
        )
        comision = st.slider("Comisión por operación (%)", 0.0, 1.0, C.COMISION * 100, 0.05) / 100

        if st.button("▶️ Simular", type="primary"):
            with st.spinner("Simulando día por día..."):
                inicio = pd.to_datetime(HIST["fecha"]).min()
                h, o, _ = simular([dict(e) for e in EVS], PRECIOS, list(C.EMISORAS), inicio=inicio, p=p,
                                  comision=comision, carteras=("noticias_ia", "indice"))
            nueva = con_inicio(curvas(h))
            orig = curva_con_ipc().reindex(nueva.index)
            comp = pd.DataFrame({"🧪 IA con tus reglas": nueva["noticias_ia"],
                                 "🤖 IA con reglas originales": orig[NOMBRES_CARTERA["noticias_ia"]],
                                 "🧺 Índice": orig[NOMBRES_CARTERA["indice"]]})
            fig = px.line(comp, markers=len(comp) <= 30,
                          labels={"value": "Valor (MXN)", "index": "", "variable": ""},
                          color_discrete_sequence=["#16a34a", "#7c3aed", "#94a3b8"])
            fig.update_traces(hovertemplate=HOVER_CARTERA)
            fig.update_layout(hovermode="x unified", hoverlabel=dict(namelength=-1), legend=dict(orientation="h", y=1.1), height=420)
            fig.update_xaxes(tickformat="%d %b", dtick=86400000 if len(comp) <= 15 else None)
            st.plotly_chart(fig, width="stretch")
            n_ops = len(o[o["cartera"] == "noticias_ia"]) if not o.empty else 0
            st.dataframe(riesgo(comp), width="stretch", column_config={
                c: st.column_config.NumberColumn(format="percent")
                for c in ("rendimiento", "rendimiento_anualizado", "volatilidad_anual", "peor_caida")})
            st.caption(f"Operaciones con tus reglas: {n_ops}")

    with tab2:
        st.caption("Escribe un titular y la IA te dice cómo lo calificaría con su criterio.")
        from analizador import AnalizadorOllama, AnalizadorReglas
        llm = AnalizadorOllama()
        usa_llm = llm.disponible()
        st.write(f"Analizador: **{'🤖 ' + llm.nombre if usa_llm else '📖 palabras clave (Ollama no disponible)'}**")
        em = st.selectbox("Empresa", list(C.EMISORAS), format_func=nombre, key="lab_em")
        titulo = st.text_input("Titular de la noticia", "Walmex reporta ventas récord en el Buen Fin")
        resumen = st.text_area("Resumen (opcional)", "")
        if st.button("🧠 Analizar"):
            with st.spinner("Analizando..."):
                r = (llm if usa_llm else AnalizadorReglas()).evaluar(
                    {"titulo": titulo, "resumen": resumen, "fuente": ""}, nombre(em))
            c1, c2, c3 = st.columns(3)
            c1.metric("Calificación", f"{color_impacto(r['impacto'])} {r['impacto']:+d}")
            c2.metric("Confianza", f"{r['confianza']:.0%}")
            c3.metric("Horizonte", r["horizonte"])
            st.info(f"**Razón:** {r['razon']}")


# ================================================================ 8. ESTADO DEL SISTEMA
elif pagina == "🩺 Estado del sistema":
    st.title("🩺 Estado del sistema")
    st.caption("¿Están funcionando las corridas automáticas de GitHub? Horarios en hora de la Ciudad de México, "
               "de lunes a viernes. Esta página siempre muestra los **datos reales**.")
    if CORRIDAS.empty:
        st.info("Todavía no hay registros. La bitácora empieza con la próxima corrida automática.")
        st.stop()
    if PROBLEMAS:
        st.error("**Hay problemas:**  \n" + "  \n".join(f"• {p}" for p in PROBLEMAS))
    else:
        st.success("✅ Todo funciona: las corridas recientes terminaron bien.")

    horarios_txt = {"manana": "7:17", "hora": "9:37 a 14:37", "cierre": "17:17"}
    for col, (modo, h) in zip(st.columns(3), HORARIOS.items()):
        semaforo, texto = ESTADO_SISTEMA.get(modo, ("⏳", "Sin registros."))
        with col.container(border=True):
            st.markdown(f"### {semaforo} {h['nombre']}")
            st.caption(f"Programada: {horarios_txt[modo]}")
            st.write(texto)

    st.subheader("📰 Noticias nuevas analizadas por día")
    cr = CORRIDAS.assign(dia=CORRIDAS["inicio_utc"].dt.date)
    por_dia = cr.groupby("dia")[["noticias_nuevas", "errores_noticias"]].sum().tail(30)
    if not por_dia.empty:
        fig = px.bar(por_dia.reset_index().rename(columns={"noticias_nuevas": "Analizadas",
                                                           "errores_noticias": "Con error"}),
                     x="dia", y=["Analizadas", "Con error"], barmode="group",
                     color_discrete_sequence=["#7c3aed", "#dc2626"],
                     labels={"dia": "", "value": "Noticias", "variable": ""})
        fig.update_layout(height=320, legend=dict(orientation="h", y=1.15))
        fig.update_xaxes(tickformat="%d %b")
        st.plotly_chart(fig, width="stretch")
        st.caption("Si un día hábil aparece en cero, probablemente falló la lectura de noticias.")

    st.subheader("🗒️ Últimas corridas")
    tabla = CORRIDAS.iloc[::-1].head(40).copy()
    tabla["inicio"] = tabla["inicio_utc"].dt.strftime("%d/%m %H:%M")
    tabla["duración"] = ((tabla["fin_utc"] - tabla["inicio_utc"]).dt.total_seconds() / 60).round(0)
    tabla["corrida"] = tabla["modo"].map(lambda m: HORARIOS.get(m, {}).get("nombre", m))
    tabla["resultado"] = tabla["estado"].map({"ok": "✅ bien", "error": "❌ falló"})
    st.dataframe(tabla[["inicio", "corrida", "resultado", "duración", "noticias_nuevas", "errores_noticias",
                        "operaciones", "analizador", "mensaje"]],
                 hide_index=True, width="stretch", column_config={
                     "duración": st.column_config.NumberColumn("Duración (min)", format="%d"),
                     "noticias_nuevas": st.column_config.NumberColumn("Noticias", format="%d"),
                     "errores_noticias": st.column_config.NumberColumn("Errores", format="%d"),
                     "operaciones": st.column_config.NumberColumn("Operaciones", format="%d"),
                     "mensaje": st.column_config.TextColumn("Detalle", width="large")})
    st.caption("Para ver el detalle técnico de una falla, abre la pestaña **Actions** del repositorio en GitHub.")


# ================================================================ SUERTE O HABILIDAD
elif pagina == "🎲 ¿Suerte o habilidad?":
    st.title("🎲 ¿Suerte o habilidad?")
    st.markdown("En pocas semanas cualquier cartera puede ir ganando **por pura suerte**. Aquí se mide qué tan "
                "probable es que la ventaja de cada estrategia sea real.")
    if fuente == "Datos de ejemplo":
        st.warning("En los datos de ejemplo las noticias son inventadas y \"adivinan\" el futuro, así que la IA "
                   "con noticias saldrá como habilidad. Solo los datos reales dicen la verdad.")
    cv = curva_con_ipc()
    refs = [c for c in (NOMBRES_CARTERA["indice"], NOMBRES_CARTERA["IPC"]) if c in cv.columns]
    if not refs:
        st.info("Todavía no hay datos suficientes.")
        st.stop()
    ref = st.radio("Comparar contra", refs, horizontal=True,
                   help="El Índice es la cartera con todas las emisoras por igual, con las mismas comisiones. "
                        "Es la comparación más justa.")
    candidatas = [c for c in cv.columns if c not in (ref, NOMBRES_CARTERA["IPC"])]

    resultados = []
    for col in candidatas:
        res = suerte_o_habilidad(cv[col], cv[ref])
        if res["dias"] < 2:
            continue
        icono, titulo, texto = veredicto(res)
        resultados.append((col, res))
        with st.container(border=True):
            c1, c2 = st.columns([1, 1])
            c1.markdown(f"### {icono} {col}")
            c1.markdown(f"**{titulo}.** {texto}")
            m1, m2, m3 = c2.columns(3)
            m1.metric("Días", res["dias"])
            m2.metric("vs. referencia", f"{res['exceso_total']:+.1%}")
            m3.metric("Confianza", f"{res['confianza']:.0%}" if "confianza" in res else "-",
                      help="En cuántas de 5,000 historias alternativas (armadas mezclando al azar bloques de "
                           "días reales) la cartera le sigue ganando a la referencia.")
            c2.progress(min(1.0, res.get("confianza", 0.0)),
                        text=f"Se necesita {CONFIANZA_EXIGIDA:.0%} para decir que difícilmente es suerte")

    if not resultados:
        st.info("⏳ Todavía no hay suficientes días de datos. Esta página empieza a tener sentido después de unas "
                "semanas de simulación (y a decir algo firme, después de varios meses).")
    if resultados:
        st.subheader("📏 Ventaja por año: lo que se ve y el rango probable")
        g = pd.DataFrame([{"cartera": c, "ventaja": r["exceso_anual"], "bajo": r["ic_bajo"], "alto": r["ic_alto"]}
                          for c, r in resultados if "ic_bajo" in r])
        fig = go.Figure()
        for _, f in g.iterrows():
            fig.add_trace(go.Scatter(
                x=[f["ventaja"]], y=[f["cartera"]], mode="markers", showlegend=False,
                marker=dict(size=14, color=COLORES.get(f["cartera"], "#64748b")),
                error_x=dict(type="data", symmetric=False, array=[f["alto"] - f["ventaja"]],
                             arrayminus=[f["ventaja"] - f["bajo"]], thickness=3, width=8),
                hovertemplate=f"<b>{f['cartera']}</b><br>Ventaja por año: {f['ventaja']:+.1%}<br>"
                              f"Rango probable: {f['bajo']:+.1%} a {f['alto']:+.1%}<extra></extra>"))
        fig.add_vline(x=0, line_dash="dot", annotation_text="igual que la referencia")
        fig.update_layout(height=110 + 55 * len(g), xaxis_tickformat=".0%", margin=dict(l=10),
                          xaxis_title=f"Ventaja por año contra {ref} (punto) y rango probable al 90% (línea)")
        st.plotly_chart(fig, width="stretch")
        st.caption("Si la línea cruza el cero, no se puede descartar que la estrategia sea igual (o peor) que la "
                   "referencia. Con pocos días las líneas son muy largas: se van acortando con el tiempo.")

    with st.expander("❓ ¿Cómo se calcula y qué tan confiable es?"):
        st.markdown(f"""
1. Se toma cuánto ganó o perdió cada día la cartera **menos** lo que hizo la referencia.
2. Se arman **5,000 historias alternativas** juntando al azar bloques de 5 días reales (bloques para respetar
   las rachas buenas y malas).
3. La **confianza** es el porcentaje de esas historias en que la cartera sigue ganando.
4. Para decir *"difícil que sea solo suerte"* se pide **{CONFIANZA_EXIGIDA:.0%}** y al menos 60 días.

**¿Por qué tan exigente?** Compiten 5 estrategias. Si a cada una se le pidiera 95%, habría casi una
probabilidad en cuatro de que **alguna** pareciera buena por puro azar. Con {CONFIANZA_EXIGIDA:.0%} ese riesgo
baja mucho, aunque no a cero: en una prueba con 200 carteras sin ninguna ventaja real, un 2.5% salió marcado
como ✅ (con pocos datos el método es un poco optimista).

**Los "días que faltan"** suponen que la ventaja se mantendrá igual, lo cual casi nunca pasa: tómalos como
una idea del orden de magnitud, no como una fecha exacta.
""")
