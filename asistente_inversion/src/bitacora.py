"""Bitácora de corridas: deja constancia de cada ejecución (o falla) en datos/corridas.csv.

La interfaz la usa en la página "Estado del sistema" para avisar si algo dejó de funcionar.

Uso desde GitHub Actions cuando falla un paso ANTES de que corra el programa (por ejemplo, al
instalar la IA):
    python src/bitacora.py --falla manana "No se pudo instalar Ollama"
"""
import csv
import sys
from datetime import datetime, timezone

import config as C

ARCH_CORRIDAS = C.DIR_DATOS / "corridas.csv"
CAMPOS = ["inicio_utc", "fin_utc", "modo", "estado", "analizador", "noticias_nuevas", "errores_noticias",
          "fecha_precios", "operaciones", "mensaje"]


def ahora_utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def registrar(inicio, modo, estado, **datos):
    """Agrega un renglón a la bitácora. estado: "ok" o "error"."""
    C.DIR_DATOS.mkdir(exist_ok=True)
    nuevo = not ARCH_CORRIDAS.exists()
    fila = {"inicio_utc": inicio, "fin_utc": ahora_utc(), "modo": modo, "estado": estado, **datos}
    fila["mensaje"] = str(fila.get("mensaje", ""))[:300].replace("\n", " ")
    with ARCH_CORRIDAS.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS, extrasaction="ignore")
        if nuevo:
            w.writeheader()
        w.writerow(fila)


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--falla":
        mensaje = sys.argv[3] if len(sys.argv) > 3 else "Falló un paso de GitHub Actions antes de ejecutar el programa"
        registrar(ahora_utc(), sys.argv[2], "error", mensaje=mensaje)
    else:
        sys.exit(__doc__)
