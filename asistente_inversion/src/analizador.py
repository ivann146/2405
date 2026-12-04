"""Juzga si una noticia beneficia o perjudica a una acción.

Hay dos analizadores con la misma interfaz:
- AnalizadorOllama: usa un modelo de lenguaje gratuito y local (por defecto Qwen 2.5) con Ollama.
- AnalizadorReglas: respaldo simple por palabras clave, para cuando no hay modelo disponible.

Ambos regresan un diccionario:
    {"impacto": -2..2, "confianza": 0..1, "horizonte": "corto|medio|largo", "razon": str, "analizador": str}
"""
import json
import re
import unicodedata
import urllib.request

from config import OLLAMA_MODELO, OLLAMA_URL

# El criterio fijo que sigue la IA. Mantenerlo igual en toda la simulación
# permite comparar resultados de forma justa.
CRITERIO = """Eres un analista financiero del mercado mexicano. Evalúa cómo afecta la noticia al precio
de la acción de {empresa} en las próximas semanas. Usa SIEMPRE esta escala:

+2  Muy positiva: resultados muy por encima de lo esperado, adquisición o contrato grande,
    aumento importante de dividendos, mejora de calificación crediticia.
+1  Positiva: crecimiento de ventas o utilidades, expansión, nuevo producto, entorno favorable al sector.
 0  Neutral o irrelevante: noticia informativa, sin efecto claro en el negocio, o la noticia
    no trata realmente de esta empresa.
-1  Negativa: utilidades menores a lo esperado, aumento de costos, competencia, regulación desfavorable.
-2  Muy negativa: fraude, multa o demanda grande, pérdida fuerte, quiebra, rebaja de calificación,
    salida de directivos clave, desastre operativo.

Reglas:
- Distingue hechos de rumores u opiniones; con rumores u opiniones usa menor confianza.
- Si la noticia es vieja o ya era conocida por el mercado, el impacto es menor.
- Si la noticia trata de otra empresa con nombre parecido, responde impacto 0.
- Confianza: 0.0 (no estás seguro) a 1.0 (muy seguro).
- Horizonte: "corto" (días), "medio" (semanas) o "largo" (meses).

Noticia:
Título: {titulo}
Fuente: {fuente}
Resumen: {resumen}

Responde SOLO con JSON con esta forma exacta:
{{"impacto": <entero de -2 a 2>, "confianza": <número 0 a 1>, "horizonte": "<corto|medio|largo>", "razon": "<una frase en español>"}}"""


def _normalizar_resultado(datos, nombre):
    try:
        impacto = int(round(float(datos.get("impacto", 0))))
    except (TypeError, ValueError):
        impacto = 0
    try:
        confianza = float(datos.get("confianza", 0.5))
    except (TypeError, ValueError):
        confianza = 0.5
    horizonte = str(datos.get("horizonte", "medio")).lower()
    return {
        "impacto": max(-2, min(2, impacto)),
        "confianza": max(0.0, min(1.0, confianza)),
        "horizonte": horizonte if horizonte in ("corto", "medio", "largo") else "medio",
        "razon": str(datos.get("razon", ""))[:300],
        "analizador": nombre,
    }


class AnalizadorOllama:
    """Modelo de lenguaje local servido por Ollama (https://ollama.com)."""

    def __init__(self, modelo=OLLAMA_MODELO, url=OLLAMA_URL):
        self.modelo = modelo
        self.url = url
        self.nombre = f"ollama:{modelo}"

    def disponible(self):
        try:
            with urllib.request.urlopen(f"{self.url}/api/tags", timeout=5) as r:
                modelos = [m["name"] for m in json.load(r).get("models", [])]
            return any(m.startswith(self.modelo) for m in modelos)
        except OSError:
            return False

    def evaluar(self, noticia, empresa):
        prompt = CRITERIO.format(empresa=empresa, titulo=noticia["titulo"],
                                 fuente=noticia.get("fuente", ""), resumen=noticia.get("resumen", ""))
        cuerpo = json.dumps({
            "model": self.modelo, "prompt": prompt, "format": "json", "stream": False,
            "options": {"temperature": 0},  # siempre la misma respuesta para la misma noticia
        }).encode()
        req = urllib.request.Request(f"{self.url}/api/generate", data=cuerpo,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=180) as r:
            texto = json.load(r).get("response", "{}")
        try:
            datos = json.loads(texto)
        except json.JSONDecodeError:
            datos = {"impacto": 0, "confianza": 0, "razon": "respuesta inválida del modelo"}
        return _normalizar_resultado(datos, self.nombre)


def _sin_acentos(texto):
    texto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


class AnalizadorReglas:
    """Respaldo por palabras clave. Es mucho menos preciso que un modelo de lenguaje;
    sirve para probar el sistema y como punto de comparación."""

    nombre = "reglas"
    MUY_POSITIVAS = ["record", "historico", "adquisicion", "dispara", "se dispara", "mejora calificacion",
                     "eleva calificacion", "supera expectativas", "dividendo extraordinario"]
    POSITIVAS = ["sube", "alza", "crece", "crecimiento", "aumenta", "ganancia", "utilidad aumenta",
                 "expansion", "inversion", "nuevas tiendas", "dividendo", "repunta", "avanza", "gana",
                 "mejora", "positivo", "acuerdo", "contrato"]
    NEGATIVAS = ["cae", "caida", "baja", "pierde", "perdida", "retrocede", "recorte", "disminuye",
                 "menor", "debil", "presion", "aranceles", "demanda", "huelga", "investigacion",
                 "costos", "negativo", "desacelera", "cayo"]
    MUY_NEGATIVAS = ["fraude", "quiebra", "multa", "rebaja calificacion", "recorta calificacion",
                     "desploma", "se hunde", "escandalo", "concurso mercantil"]

    def disponible(self):
        return True

    def _cuenta(self, texto, palabras):
        return sum(1 for p in palabras if re.search(r"\b" + re.escape(p) + r"\b", texto))

    def evaluar(self, noticia, empresa):
        texto = _sin_acentos(noticia["titulo"] + " " + noticia.get("resumen", ""))
        puntos = (2 * self._cuenta(texto, self.MUY_POSITIVAS) + self._cuenta(texto, self.POSITIVAS)
                  - self._cuenta(texto, self.NEGATIVAS) - 2 * self._cuenta(texto, self.MUY_NEGATIVAS))
        impacto = max(-2, min(2, puntos))
        encontradas = abs(puntos)
        return _normalizar_resultado({
            "impacto": impacto,
            "confianza": 0.3 if encontradas else 0.1,
            "horizonte": "corto",
            "razon": "Palabras clave " + ("positivas" if puntos > 0 else "negativas" if puntos < 0 else "neutras"),
        }, self.nombre)


def crear_analizador():
    """Usa el modelo local si está disponible; si no, el respaldo por reglas."""
    llm = AnalizadorOllama()
    return llm if llm.disponible() else AnalizadorReglas()
