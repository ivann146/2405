"""Configuración del asistente de inversión.

Todos los parámetros de la simulación están aquí para que sea fácil
experimentar sin tocar el resto del código.
"""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DIR_DATOS = RAIZ / "datos"
DIR_ESTADO = RAIZ / "estado"
DIR_REPORTES = RAIZ / "reportes"

# Emisoras a analizar: ticker de Yahoo Finance -> (nombre, términos de búsqueda de noticias).
# Lista basada en emisoras del S&P/BMV IPC. Verifícala contra la lista oficial de la BMV
# (https://www.bmv.com.mx), porque la composición del índice cambia en cada rebalanceo.
EMISORAS = {
    "AC.MX": ("Arca Continental", '"Arca Continental"'),
    "ALPEKA.MX": ("Alpek", '"Alpek"'),
    "ALSEA.MX": ("Alsea", '"Alsea"'),
    "AMXB.MX": ("América Móvil", '"América Móvil" OR Telcel'),
    "ASURB.MX": ("ASUR", '"ASUR" aeropuerto OR "Grupo Aeroportuario del Sureste"'),
    "BBAJIOO.MX": ("BanBajío", '"BanBajío" OR "Banco del Bajío"'),
    "BIMBOA.MX": ("Grupo Bimbo", '"Grupo Bimbo"'),
    "BOLSAA.MX": ("Grupo BMV", '"Grupo BMV" OR "Bolsa Mexicana de Valores" emisora'),
    "CEMEXCPO.MX": ("Cemex", '"Cemex"'),
    "CHDRAUIB.MX": ("Chedraui", '"Chedraui"'),
    "CUERVO.MX": ("Becle (José Cuervo)", '"Becle" OR "José Cuervo"'),
    "FEMSAUBD.MX": ("FEMSA", '"FEMSA" -"Coca-Cola FEMSA"'),
    "FUNO11.MX": ("Fibra Uno", '"Fibra Uno" OR FUNO11'),
    "GAPB.MX": ("GAP", '"Grupo Aeroportuario del Pacífico"'),
    "GCARSOA1.MX": ("Grupo Carso", '"Grupo Carso"'),
    "GCC.MX": ("GCC", '"GCC" cemento OR "Grupo Cementos de Chihuahua"'),
    "GENTERA.MX": ("Gentera", '"Gentera" OR "Compartamos Banco"'),
    "GFINBURO.MX": ("Inbursa", '"Inbursa"'),
    "GFNORTEO.MX": ("Banorte", '"Banorte"'),
    "GMEXICOB.MX": ("Grupo México", '"Grupo México"'),
    "GRUMAB.MX": ("Gruma", '"Gruma" OR Maseca'),
    "KIMBERA.MX": ("Kimberly-Clark de México", '"Kimberly-Clark de México"'),
    "KOFUBL.MX": ("Coca-Cola FEMSA", '"Coca-Cola FEMSA" OR KOF'),
    "LABB.MX": ("Genomma Lab", '"Genomma Lab"'),
    "LACOMERUBC.MX": ("La Comer", '"La Comer" supermercados'),
    "LIVEPOLC-1.MX": ("Liverpool", '"El Puerto de Liverpool" OR "Liverpool" tienda departamental'),
    "MEGACPO.MX": ("Megacable", '"Megacable"'),
    "OMAB.MX": ("OMA", '"OMA" aeropuertos OR "Grupo Aeroportuario Centro Norte"'),
    "ORBIA.MX": ("Orbia", '"Orbia"'),
    "PE&OLES.MX": ("Peñoles", '"Peñoles"'),
    "PINFRA.MX": ("Pinfra", '"Pinfra"'),
    "Q.MX": ("Quálitas", '"Quálitas"'),
    "RA.MX": ("Regional", '"Banregio" OR "Regional" banco'),
    "TLEVISACPO.MX": ("Televisa", '"Televisa"'),
    "VESTA.MX": ("Vesta", '"Corporación Inmobiliaria Vesta" OR "Vesta" nearshoring'),
    "WALMEX.MX": ("Walmart de México", '"Walmex" OR "Walmart de México"'),
}

# Noticias generales de la economía que afectan a todo el mercado.
BUSQUEDAS_MERCADO = [
    '"Bolsa Mexicana" OR "S&P/BMV IPC"',
    'Banxico tasa de interés',
    'peso mexicano dólar tipo de cambio',
]

INDICE = "^MXX"  # S&P/BMV IPC, usado como referencia

# --- Simulación con dinero ficticio ---
CAPITAL_INICIAL = 1_000_000.0          # pesos mexicanos ficticios
COMISION = 0.0025 * 1.16               # 0.25% + IVA por operación (supuesto; ajústalo a tu casa de bolsa)
MAX_POSICIONES = 6                     # cuántas emisoras como máximo tiene la cartera
PESO_MAXIMO = 0.25                     # ninguna emisora puede pasar del 25% de la cartera
UMBRAL_COMPRA = 0.5                    # puntuación mínima de noticias para comprar
UMBRAL_VENTA = -0.5                    # si la puntuación baja de aquí, se vende
DIAS_VIDA_NOTICIA = 3.0                # vida media del efecto de una noticia (días)
DIAS_NOTICIAS = 2                      # cuántos días hacia atrás se buscan noticias en cada corrida
MAX_NOTICIAS_POR_EMISORA = 8

# --- Modelo de lenguaje local (Ollama) ---
OLLAMA_URL = "http://localhost:11434"
OLLAMA_MODELO = "qwen2.5:3b"

# --- Datos de Wall Street y de la economía (carteras "macro" y "ml") ---
SP500 = "^GSPC"        # S&P 500 (cierre)
FUTUROS_SP = "ES=F"    # futuros del S&P 500: cotizan de noche, antes de que abra la Bolsa Mexicana
USDMXN = "MXN=X"       # pesos por dólar
VIX = "^VIX"           # "índice del miedo" de Wall Street
TICKERS_MACRO = [SP500, USDMXN, VIX]
ANIOS_HISTORIA = 3     # años de precios que se descargan (el modelo de ML aprende de ellos)

# Clasificación simplificada: emisoras con buena parte de sus ingresos en dólares o fuera de México.
# Les suele convenir que el peso se debilite. El resto se considera "doméstica".
EXPORTADORAS = {
    "CEMEXCPO.MX", "GMEXICOB.MX", "ORBIA.MX", "ALPEKA.MX", "PE&OLES.MX", "GCC.MX", "GRUMAB.MX",
    "BIMBOA.MX", "VESTA.MX", "ASURB.MX", "GAPB.MX", "OMAB.MX", "CUERVO.MX", "AMXB.MX",
}

# --- Cartera macro ---
MACRO_VIX_MIEDO = 30.0        # VIX por encima de esto = mercado con miedo
MACRO_FUTUROS_CAIDA = -0.01   # futuros del S&P cayendo más de 1% en la noche = señal de alerta
MACRO_PESO_TENDENCIA = 0.01   # cambio de 1% en 20 días del dólar = el peso tiene tendencia clara

# --- Cartera de machine learning ---
ML_HORIZONTE = 5              # días hábiles: predice si la acción le gana al IPC en la próxima semana
ML_PROB_MINIMA = 0.55         # solo compra si el modelo da al menos 55% de probabilidad
ML_DIAS_REBALANCEO = 5        # el modelo vuelve a entrenar y decidir cada 5 días hábiles

# --- Revisión cada hora con la Bolsa abierta (reglas de emergencia, solo cartera de la IA) ---
STOP_DIA = -0.05            # vender si una acción cae más de 5% en el día
STOP_COMPRA = -0.08         # vender si cae más de 8% desde su costo promedio de compra
URGENTE_CONFIANZA = 0.7     # noticias ±2 con al menos esta confianza se atienden de inmediato
URGENTE_HORAS = 3           # solo noticias publicadas en las últimas 3 horas cuentan como urgentes
DIAS_BLOQUEO = 5            # tras una venta de emergencia, no recomprar esa emisora en 5 días

# --- Cartera "Machine learning + noticias" (pesos fijados de antemano; NO ajustarlos según resultados) ---
ML_BONO_NOTICIAS = 0.03     # cada punto de noticias (escala -2..+2) suma/resta 3 puntos a la probabilidad
ML_VETO_NOTICIAS = -1.0     # con noticias de -1 o menos no se compra, diga lo que diga el modelo
