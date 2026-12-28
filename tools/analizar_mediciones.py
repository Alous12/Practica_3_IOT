"""Resume las mediciones físicas del Proyecto Final (docs/anexos/final/mediciones.csv).

Desde la raiz: python tools/analizar_mediciones.py            (todas las pruebas)
               python tools/analizar_mediciones.py RU-       (solo las de un prefijo)

Cada fila es una repetición de una prueba del §4.3 del informe. Quien mide completa
fecha, thingName, sesion, valor_ms o valor_conteo, resultado ("ok" o lo observado),
evidencia (archivo del repositorio) y cambia estado a "Medido".

Por cada prueba informa cuántas filas están medidas, la media y el máximo de valor_ms y el
estado. Una prueba con filas sin medir queda "No verificado", nunca "Aprobado".
"""
import csv
import statistics
import sys
from collections import OrderedDict
from pathlib import Path

CSV = Path(__file__).resolve().parents[1] / "docs/anexos/final/mediciones.csv"

# Valor declarado en el §4.3 para las pruebas de tiempo, en ms: máximo, o (mínimo, máximo).
# Las pruebas que no están aquí son de comportamiento: aprueban si todas sus filas dicen "ok".
LIMITES_MS = {
    "ALE-L01": 1000, "ALE-L02": 1000,   # RF21: corte -> bloqueo <= 1 s
    "ALE-E01": 1000, "ALE-E02": 1000,   # RNF8: Edge <= 1 s
    "ALE-W01": 120000,                  # red nueva <= 2 min
    "ALE-W03": 15000,                   # red caída -> portal <= 15 s
    "ALE-W04": 5000,                    # pulsador -> portal <= 5 s
    "LU-A01": (29000, 31000),           # la alarma se apaga sola a los 30 +- 1 s
    "LU-R01": 30000,                    # RNF5: orden aplicada <= 30 s tras volver la red
    "RU-V01": 3000, "RU-V02": 3000,     # RNF3: voz <= 3 s
    "RU-V03": (29000, 31000),           # apagado automático 30 +- 1 s
    "RU-N01": 5000,                     # RNF9: regla de la Nube <= 5 s (la fila negativa va por resultado)
    "RU-R01": 60000,                    # RNF13: actualidad del dashboard <= 60 s
}


def cumple(fila, limite):
    """Una fila aprueba por su tiempo si tiene valor_ms y hay límite; si no, por su resultado."""
    texto = fila["valor_ms"].strip()
    if limite is not None and texto:
        valor = float(texto)
        if isinstance(limite, tuple):
            return limite[0] <= valor <= limite[1]
        return valor <= limite
    # "ok" o "ok; detalle de lo observado"
    texto = fila["resultado"].strip().lower()
    return texto == "ok" or texto.startswith(("ok;", "ok ", "ok,", "ok:"))


def main(prefijo=""):
    pruebas = OrderedDict()
    with CSV.open(encoding="utf-8-sig", newline="") as stream:
        for fila in csv.DictReader(stream):
            if fila["prueba"].startswith(prefijo):
                pruebas.setdefault(fila["prueba"], []).append(fila)

    print(f"{'Prueba':8} {'Resp.':15} {'Medidas':>8} {'Media ms':>9} {'Max ms':>8}  Estado")
    for prueba, filas in pruebas.items():
        medidas = [f for f in filas if f["estado"].strip() == "Medido"]
        tiempos = [float(f["valor_ms"]) for f in medidas if f["valor_ms"].strip()]
        limite = LIMITES_MS.get(prueba)
        if len(medidas) < len(filas):
            estado = "No verificado"
        else:
            estado = "Aprobado" if all(cumple(f, limite) for f in medidas) else "No cumple"
        media = f"{statistics.mean(tiempos):.0f}" if tiempos else "-"
        maximo = f"{max(tiempos):.0f}" if tiempos else "-"
        print(f"{prueba:8} {filas[0]['responsable']:15} {len(medidas):>3}/{len(filas):<4} "
              f"{media:>9} {maximo:>8}  {estado}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ""))
