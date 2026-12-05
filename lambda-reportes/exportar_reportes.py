"""Plan B de RF18: exporta el histórico a un archivo JSON sin Function URL.

Hace exactamente las mismas consultas que vigilante-reportes (importa su código), pero con
las credenciales de AWS de quien lo ejecuta (aws configure / variables de entorno). El
archivo que escribe tiene el mismo formato que la respuesta de la Function URL, así que el
dashboard lo abre con el botón "Abrir JSON".

Uso, desde la raíz del repositorio:
    python lambda-reportes/exportar_reportes.py vigilante-482917 --desde 2026-12-08 --hasta 2026-12-08
    python lambda-reportes/exportar_reportes.py vigilante-482917 --tipo corte,laser -o reportes/datos.json
    python lambda-reportes/exportar_reportes.py vigilante-482917 --cada 30     # repite cada 30 s (demo)

Solo necesita permiso dynamodb:Query sobre vigilante_historico.
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-2")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lambda_function as reportes  # noqa: E402  (después de fijar la región)


def exportar(args):
    params = {"thing": args.thing, "desde": args.desde, "hasta": args.hasta, "tipo": args.tipo}
    report = reportes.build_report({k: v for k, v in params.items() if v},
                                   datetime.now(timezone.utc))
    salida = Path(args.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    total = sum(len(items) for items in report["registros"].values())
    truncados = [kind for kind, flag in report["truncado"].items() if flag]
    print("{}: {} registros de {} ({} a {}){}".format(
        salida, total, report["thing"], report["desde"], report["hasta"],
        " — truncados: " + ", ".join(truncados) if truncados else ""))


def main():
    parser = argparse.ArgumentParser(description="Exporta vigilante_historico a JSON (RF18, plan B).")
    parser.add_argument("thing", help="vigilante-<6 dígitos>")
    parser.add_argument("--desde", help="AAAA-MM-DD o AAAA-MM-DDTHH:MM:SS, UTC (por omisión: hace 24 h)")
    parser.add_argument("--hasta", help="AAAA-MM-DD o AAAA-MM-DDTHH:MM:SS, UTC (por omisión: ahora)")
    parser.add_argument("--tipo", help="lista separada por comas (por omisión: todos)")
    parser.add_argument("-o", "--salida", default="reportes/datos.json", help="archivo de salida")
    parser.add_argument("--cada", type=int, default=0, help="repetir cada N segundos (0 = una vez)")
    args = parser.parse_args()
    try:
        while True:
            exportar(args)
            if args.cada <= 0:
                break
            time.sleep(args.cada)
    except reportes.BadRequest as error:
        sys.exit("Parámetro inválido: {}".format(error))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
