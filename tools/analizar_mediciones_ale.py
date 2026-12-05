"""Resume las mediciones de Alejandro (docs/anexos/final/ale-mediciones.csv).

Desde la raiz: python tools/analizar_mediciones_ale.py
Por cada prueba informa cuantas repeticiones estan medidas, la media y el maximo de
tiempo_ms y si cumple el valor declarado. Solo usa filas con estado "Medido": una
prueba sin las repeticiones planificadas queda como "No verificado", nunca "Aprobado".
"""
import csv
import statistics
import sys
from collections import OrderedDict
from pathlib import Path

CSV = Path(__file__).resolve().parents[1] / "docs/anexos/final/ale-mediciones.csv"

# Valor declarado en el informe (ms) para las pruebas de tiempo; None = prueba de comportamiento.
LIMITES_MS = {
    "ALE-L01": 1000, "ALE-L02": 1000,   # RF21: corte -> bloqueo <= 1 s
    "ALE-E01": 1000, "ALE-E02": 1000,   # RNF del Edge (P4): <= 1 s
    "ALE-W01": 120000,                  # configurar una red nueva <= 2 min
    "ALE-W02": None,
    "ALE-W03": 15000,                   # red caida -> portal <= 15 s
    "ALE-W04": 5000,                    # pulsador -> portal <= 5 s (3 s de pulsacion)
    "ALE-PA3": None,
}


def main():
    pruebas = OrderedDict()
    with CSV.open(encoding="utf-8-sig", newline="") as stream:
        for fila in csv.DictReader(stream):
            pruebas.setdefault(fila["prueba"], []).append(fila)

    print(f"{'Prueba':9} {'Medidas':>8} {'Media ms':>9} {'Max ms':>8} {'Limite':>8}  Estado")
    for prueba, filas in pruebas.items():
        medidas = [f for f in filas if f["estado"].strip() == "Medido"]
        tiempos = [float(f["tiempo_ms"]) for f in medidas if f["tiempo_ms"].strip()]
        limite = LIMITES_MS.get(prueba)
        if len(medidas) < len(filas):
            estado = "No verificado"
        elif limite is None:
            estado = "Aprobado" if all(f["resultado"].strip().lower() == "ok" for f in medidas) \
                else "No cumple"
        else:
            estado = "Aprobado" if tiempos and max(tiempos) <= limite else "No cumple"
        media = f"{statistics.mean(tiempos):.0f}" if tiempos else "-"
        maximo = f"{max(tiempos):.0f}" if tiempos else "-"
        print(f"{prueba:9} {len(medidas):>3}/{len(filas):<4} {media:>9} {maximo:>8} "
              f"{limite if limite else '-':>8}  {estado}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
