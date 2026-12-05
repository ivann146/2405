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
