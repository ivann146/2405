"""Genera el reporte .docx de la Practica 9 y 10."""
import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
BASE = os.path.join(os.path.dirname(__file__), "..")
FIG = os.path.join(BASE, "figuras"); ML = os.path.join(BASE, "matlab")

d = Document()
st = d.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(11)
for s in d.sections:
    s.left_margin = s.right_margin = Cm(2.5); s.top_margin = s.bottom_margin = Cm(2.2)

def P(text="", bold=False, align=None, size=None, italic=False, after=6):
    p = d.add_paragraph(); r = p.add_run(text); r.bold = bold; r.italic = italic
    if size: r.font.size = Pt(size)
    if align is not None: p.alignment = align
    p.paragraph_format.space_after = Pt(after); return p
def rich(parts):
    p = d.add_paragraph()
    for t in parts:
        if isinstance(t, tuple): r = p.add_run(t[0]); r.bold = 'b' in t[1]; r.italic = 'i' in t[1]
        else: p.add_run(t)
    p.paragraph_format.space_after = Pt(6); return p
def bullet(text): d.add_paragraph(text, style="List Bullet")
def code(text):
    t = d.add_table(rows=1, cols=1); t.style = "Table Grid"; c = t.cell(0, 0)
    c.paragraphs[0].text = ""
    for i, line in enumerate(text.rstrip().split("\n")):
        p = c.paragraphs[0] if i == 0 else c.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(line); r.font.name = "Consolas"; r.font.size = Pt(8.5)
    d.add_paragraph()
def fig(name, cap, w=15.5):
    d.add_picture(os.path.join(FIG, name), width=Cm(w))
    d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    P(cap, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=9.5, after=10)
def table(rows, header=True, widths=None):
    t = d.add_table(rows=len(rows), cols=len(rows[0])); t.style = "Light Grid Accent 1"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            c = t.cell(i, j); c.text = str(v)
            for p in c.paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                for r in p.runs: r.font.size = Pt(9.5); r.bold = (i == 0 and header)
    d.add_paragraph()
def H(text, lvl=1): d.add_heading(text, level=lvl)
def readm(n): return open(os.path.join(ML, n), encoding="utf-8").read()

# ---------------- Portada ----------------
C = WD_ALIGN_PARAGRAPH.CENTER
P("UNIVERSIDAD MICHOACANA DE SAN NICOLÁS DE HIDALGO", True, C, 16, after=4)
P("Facultad de Ingeniería Eléctrica", True, C, 13, after=40)
P("Laboratorio de Control Analógico I", False, C, 13, after=40)
P("Práctica 9 y 10", True, C, 20, after=6)
P("Análisis de respuesta transitoria de sistemas de control\n(Respuesta en el tiempo de sistemas de 1er y 2º orden)", False, C, 14, after=80)
P("Alumno:", True, C, 12, after=0); P("Carlos Iván Martínez Nava", False, C, 12, after=24)
P("Profesora:", True, C, 12, after=0); P("Mtra. Marisela Yeraldin Hernández Osornio", False, C, 12, after=60)
P("Morelia, Michoacán — diciembre de 2026", False, C, 11)
d.add_page_break()

# ---------------- Objetivo ----------------
H("Objetivo")
P("Obtener y estudiar con ayuda de Matlab las características más importantes de la respuesta de sistemas "
  "lineales de primer y segundo orden ante entradas típicas (impulso, escalón y rampa), y analizar el efecto "
  "de añadir ceros y de incrementar el orden del sistema.")

H("Marco teórico (resumen)")
rich(["Un sistema de ", ("primer orden", "b"), " G(s)=K/(Ts+1) tiene un polo en p=−1/T y respuesta al escalón "
      "y(t)=K(1−e^(−t/T)); a las 5T la respuesta está al 99.33 % de su valor final K."])
rich(["Un sistema de ", ("segundo orden", "b"), " G(s)=Kωn²/(s²+2ζωn s+ωn²) tiene polos p=−ζωn ± ωn√(ζ²−1). "
      "Según ζ la respuesta es subamortiguada (0≤ζ<1), críticamente amortiguada (ζ=1) o sobreamortiguada (ζ>1). "
      "En el caso subamortiguado:"])
P("y(t) = K[1 − e^(−ζωn t)(cos ωd t + ζ/√(1−ζ²) sen ωd t)],   ωd = ωn√(1−ζ²)          (9.14)", align=C)
P("En sistemas de orden mayor, los polos con parte real más cercana a cero (constante de tiempo T=1/|Re(p)| "
  "mayor) dominan la respuesta; un polo lejano puede despreciarse conservando la ganancia K=G(0).")

# ---------------- Desarrollo: ejemplos ----------------
H("Desarrollo")
H("1. Ejemplos de la práctica", 2)
P("Se probaron los ejemplos del manual (step, impulse, lsim, modelo en variables de estado, factorización "
  "con roots y aproximación por polos dominantes). Como ejemplo representativo se muestra la respuesta a la "
  "rampa unitaria de G(s)=1/(s²+s+1) obtenida por los cuatro métodos propuestos: lsim, convolución con la "
  "respuesta al impulso, impulse(G/s²) y step(G/s).")
fig("ej_rampa.png", "Figura 1. Respuesta a la rampa unitaria de G(s)=1/(s²+s+1) por cuatro métodos.")
P("Los cuatro métodos coinciden: la diferencia máxima entre lsim, impulse(G/s²) y step(G/s) es del orden de "
  "10⁻¹⁴ (error numérico), y la convolución difiere sólo 10⁻⁴ por la aproximación de la integral con la suma "
  "dt·conv(h,r). En estado estable la salida sigue a la rampa con un error constante "
  "r(t)−y(t) → 2ζ/ωn = 1, es decir y(t) ≈ t − 1, tal como se observa en la figura (y(12) ≈ 11).")

# ---------------- Ejercicio 1 ----------------
H("2. Ejercicio 1 — step vs. solución analítica", 2)
P("Se compara la respuesta al escalón unitario calculada con step para K=1, ωn=1, ζ=0.3 con la ecuación (9.14).")
code(readm("ejercicio1.m"))
fig("ejercicio1.png", "Figura 2. Ejercicio 1: respuesta con step (azul) y analítica (rojo punteado).")
P("Ambas curvas se superponen exactamente; el error máximo entre ellas es 3.8×10⁻¹⁵, es decir, step "
  "resuelve exactamente la misma ecuación diferencial (9.12). Con el programa del reporte 1 se obtienen: "
  "tr = 1.97 s, tp = 3.29 s, Mp = 0.372 (37.2 %) y ts = 11.23 s. Los valores tr, tp y Mp concuerdan con los del "
  "manual (1.92, 3.32 y 0.37, leídos con el cursor). El ts del manual (14.3 s) es mayor porque el cursor se "
  "colocó a ojo; calculado con la banda exacta del 2 % la respuesta entra definitivamente a la banda en 11.23 s.")

# ---------------- Ejercicio 2 ----------------
H("3. Ejercicio 2 — Efecto de agregar un cero", 2)
P("Se simula G(s)=(as+1)/(s²+0.6s+1), cuyo cero está en z=−1/a, para a = 0, 0.1, 0.3, 0.5, 1 y 3. "
  "Los polos son p=−0.3 ± j0.954 (ωn=1, ζ=0.3).")
code(readm("ejercicio2.m"))
fig("ejercicio2.png", "Figura 3. Ejercicio 2: respuesta al escalón con un cero en z = −1/a.")
table([["a", "cero z", "tr (s)", "tp (s)", "Mp", "Mp (%)", "ts (s)"],
       ["0", "—", "1.966", "3.294", "0.372", "37.2", "11.23"],
       ["0.1", "−10", "1.863", "3.190", "0.374", "37.4", "11.13"],
       ["0.3", "−3.33", "1.647", "2.974", "0.391", "39.1", "12.99"],
       ["0.5", "−2", "1.430", "2.757", "0.426", "42.6", "13.09"],
       ["1", "−1", "0.983", "2.310", "0.592", "59.2", "13.13"],
       ["3", "−0.33", "0.356", "1.684", "1.728", "172.8", "15.88"]])
P("Tabla 1. Parámetros de la respuesta en función de la posición del cero.", italic=True, align=C, size=9.5)
P("Interpretación: como Y(s)=G₀(s)/s + a·s·G₀(s)/s, la respuesta con cero es y(t)=y₀(t)+a·ẏ₀(t); el cero añade "
  "un término proporcional a la derivada de la respuesta original, lo que la hace más rápida y aumenta el sobreimpulso.")
rich([("¿Cuándo afecta más el cero? ", "b"), "Cuando está más cerca del origen (a grande, a=3 → z=−0.33), "
      "en particular cuando queda más cerca del eje imaginario que los propios polos (|z| < ωn = 1). Con a=3 el "
      "sobreimpulso pasa de 37 % a 173 % y el tiempo de subida baja de 1.97 s a 0.36 s."])
rich([("¿Cuándo afecta menos? ", "b"), "Cuando está lejos del origen (a pequeño). Con a=0.1 (z=−10) la respuesta "
      "es prácticamente igual a la del sistema sin cero (Mp 37.4 % vs 37.2 %)."])
rich([("¿A partir de qué valor se puede despreciar? ", "b"), "Cuando el cero está aproximadamente 5 a 10 veces más "
      "lejos del eje imaginario que la parte real de los polos dominantes (|z| ≳ 5–10·ζωn), lo que aquí "
      "corresponde a a ≲ 0.1 (z ≤ −10, más de 30 veces |Re(p)|=0.3, y unas 10 veces ωn). Para a ≥ 0.3 el efecto ya es apreciable."])

# ---------------- Reporte 1 ----------------
H("Reporte")
H("Reporte 1 — Programa para calcular tr, tp, Mp y ts", 2)
P("La función parametros_escalon.m calcula los parámetros a partir de los datos generados por step, usando las "
  "definiciones de la Figura 9.8 del manual: tr = primer instante en que y(t) alcanza el valor final (0–100 %), "
  "tp = instante del máximo, Mp = ymax − yfinal, ts = instante a partir del cual y(t) permanece dentro del ±2 % del valor final.")
code(readm("parametros_escalon.m"))
P("Ejemplo de uso:")
code(">> G = tf(1,[1 0.6 1]);\n>> [tr,tp,Mp,ts] = parametros_escalon(G,25)\nValor final      yfinal = 1.0000\n"
     "Tiempo de subida tr     = 1.9660 s\nTiempo de pico   tp     = 3.2938 s\nMax. sobreimp.   Mp     = 0.3723 (37.23 %)\n"
     "Tiempo establec. ts     = 11.2313 s (2%)")

# ---------------- Reporte 2 ----------------
H("Reporte 2 — Sistema dominante de segundo orden", 2)
P("G(s) = 16 / (s³ + 10s² + 18s + 16)          (9.30)", align=C)
code(readm("reporte2_3.m"))
P("Las raíces del denominador son p₁=−8, p₂,₃=−1 ± j1, de modo que")
P("G(s) = 16 / [(s + 8)(s² + 2s + 2)]", align=C)
P("Las constantes de tiempo son T₁ = 1/8 = 0.125 s para el polo real y T₂,₃ = 1/1 = 1 s para el par complejo. "
  "El polo en −8 está 8 veces más lejos del eje imaginario que los polos complejos, por lo que su exponencial "
  "e^(−8t) se extingue en ≈5·0.125 = 0.6 s, mucho antes que la parte oscilatoria (≈5 s). Por lo tanto el "
  "sistema es dominante de segundo orden. La ganancia es K = G(0) = 16/16 = 1. Eliminando el factor (s+8) y "
  "dividiendo el numerador entre 8 para conservar la ganancia:")
P("G(s) ≈ 2 / (s² + 2s + 2)", bold=True, align=C)
P("Comparando con Kωn²/(s²+2ζωn s+ωn²):  ωn² = 2 → ωn = √2 = 1.4142 rad/s;  2ζωn = 2 → ζ = 1/√2 = 0.7071;  K = 1.", align=C)
fig("reporte2.png", "Figura 4. Respuesta al escalón del sistema original y de la aproximación de segundo orden.")
P("Las dos curvas son casi idénticas; el sistema original sólo se retrasa ligeramente (≈0.1 s) por el polo despreciado.")

# ---------------- Reporte 3 ----------------
H("Reporte 3 — Expresiones analíticas y comparación", 2)
P("Para un sistema de segundo orden subamortiguado, con ωd = ωn√(1−ζ²) y β = arccos ζ:")
table([["Parámetro", "Expresión analítica"],
       ["Tiempo de subida (0–100 %)", "tr = (π − β)/ωd"],
       ["Tiempo de pico", "tp = π/ωd"],
       ["Máximo sobreimpulso", "Mp = K·e^(−ζπ/√(1−ζ²))"],
       ["Tiempo de establecimiento (2 %)", "ts ≈ 4/(ζωn) = 4T"],
       ["Tiempo de establecimiento (5 %)", "ts ≈ 3/(ζωn) = 3T"]])
P("Sustituyendo ζ = 0.7071, ωn = 1.4142 (ωd = 1, β = π/4): tr = 2.356 s, tp = 3.142 s, Mp = e^(−π) = 0.0432, ts = 4 s.")
table([["Parámetro", "Analítico (2º orden)", "Programa: aproximado", "Programa: original (9.30)", "Error orig. vs analít."],
       ["tr (s)", "2.356", "2.356", "2.498", "6.0 %"],
       ["tp (s)", "3.142", "3.142", "3.284", "4.5 %"],
       ["Mp", "0.0432 (4.32 %)", "0.0432 (4.32 %)", "0.0424 (4.24 %)", "1.8 %"],
       ["ts (s)", "4.000", "4.217", "4.344", "8.6 %"]])
P("Tabla 2. Comparación de los parámetros analíticos con los calculados por el programa.", italic=True, align=C, size=9.5)
P("Para el sistema aproximado, tr, tp y Mp coinciden exactamente con las fórmulas, lo que valida el programa. "
  "El ts difiere porque 4/(ζωn) es sólo una cota de la envolvente e^(−ζωn t) y no la curva real. Para el "
  "sistema original de tercer orden, los tiempos son ≈0.14 s mayores (el polo en −8 agrega un pequeño retardo) "
  "y el sobreimpulso es ligeramente menor; los errores de 2–9 % confirman que la aproximación por polos dominantes es buena.")

# ---------------- Reporte 4 ----------------
H("Reporte 4 — LTI Viewer", 2)
P("LTI Viewer (ltiview; en versiones recientes de Matlab se llama Linear System Analyzer y se abre con "
  "linearSystemAnalyzer) es una interfaz gráfica para analizar sistemas LTI. Permite graficar varias respuestas "
  "a la vez (step, impulse, bode, nyquist, pzmap, lsim, initial…) y, con clic derecho → Characteristics, "
  "marcar automáticamente Peak Response, Settling Time, Rise Time y Steady State. En Properties → Options se "
  "configuran los criterios del tiempo de subida (por defecto 10–90 %) y de establecimiento (por defecto 2 %).")
code(readm("reporte4_ltiview.m"))
fig("reporte4.png", "Figura 5. Respuesta al escalón con marcadores de tr (■), tp (●) y ts (▲) para el sistema original (azul) y el aproximado (rojo).")
table([["Parámetro (sistema original)", "Programa (reporte 1)", "LTI Viewer (opciones por defecto)"],
       ["Tiempo de subida", "2.498 s (0–100 %)", "1.554 s (10–90 %)"],
       ["Tiempo de pico", "3.284 s", "3.28 s"],
       ["Sobreimpulso", "0.0424", "4.24 %"],
       ["Tiempo de establecimiento", "4.344 s", "4.35 s"]])
P("Tabla 3. Comparación del programa con las características que marca LTI Viewer.", italic=True, align=C, size=9.5)
P("Diferencias: tp, sobreimpulso y ts coinciden. La única diferencia importante es el tiempo de subida, porque "
  "LTI Viewer lo mide por defecto del 10 % al 90 % del valor final (Observación 1 del manual), mientras que el "
  "programa lo mide del 0 al 100 %; si en Options se selecciona “Rise time from 0 to 100 %”, LTI Viewer da el "
  "mismo valor que el programa. Además LTI Viewer reporta el sobreimpulso en porcentaje y el programa en valor "
  "absoluto (Mp = ymax − yfinal), que en este caso equivalen porque K = 1.")

# ---------------- Conclusiones ----------------
H("Conclusiones")
for t in [
    "Matlab permite obtener la respuesta de sistemas lineales de muchas formas equivalentes (step, impulse, lsim, convolución), "
    "aprovechando que la rampa es la integral del escalón y éste la del impulso.",
    "La respuesta numérica de step coincide exactamente con la solución analítica (9.14) del sistema de segundo orden.",
    "Un cero agrega a la respuesta un término proporcional a su derivada: la hace más rápida y aumenta el sobreimpulso; "
    "su efecto es mayor cuanto más cerca está del origen y es despreciable cuando está ~10 veces más lejos que los polos dominantes.",
    "Un sistema de orden superior puede aproximarse por sus polos dominantes (los más cercanos al eje imaginario) conservando "
    "la ganancia G(0); el sistema (9.30) se aproxima muy bien por 2/(s²+2s+2) con K=1, ωn=√2 y ζ=0.707.",
    "Las fórmulas analíticas de tr, tp y Mp son exactas para un segundo orden puro; ts=4/(ζωn) es sólo una estimación. "
    "Al comparar resultados hay que cuidar que se use la misma definición de cada parámetro (p. ej. tr 0–100 % vs 10–90 %).",
]: bullet(t)

H("Referencias")
for t in ["Rincón Pasaye, J. J. Práctica 9 y 10. Análisis de respuesta transitoria. Laboratorio de Control Analógico I, UMSNH-FIE.",
          "Ogata, K. Ingeniería de Control Moderna, 5ª ed. Pearson, 2010.",
          "MathWorks. Documentación de Control System Toolbox: step, stepinfo, linearSystemAnalyzer."]:
    bullet(t)

out = os.path.join(BASE, "Practica9y10_CarlosIvanMartinezNava.docx"); d.save(out); print(out)
