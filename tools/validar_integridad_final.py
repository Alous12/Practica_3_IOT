"""Cruza identificadores de UNA sesion fisica; no genera mediciones.

python tools/validar_integridad_final.py --serial monitor.txt --dynamodb historico.csv \
    --thing vigilante-123456 --sesion ensayo-20261208-01 --salida cruce.json

CSV: columnas thingName, tipo (o tipo_ts), seq y cortes. Exportar la misma cohorte
sin repetir paginas. Separar archivos por arranque: seq y cortes se reinician.
"""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re


def number(value):
    return int(str(value).strip().strip("'\""))


def compare(published, stored):
    expected, actual = Counter(published), Counter(stored)
    return {
        "esperados": len(published), "almacenados": len(stored),
        "faltantes": sorted(expected.keys() - actual.keys()),
        "inesperados": sorted(actual.keys() - expected.keys()),
        "duplicados_publicados": sorted(k for k, n in expected.items() if n > 1),
        "duplicados_almacenados": sorted(k for k, n in actual.items() if n > 1),
    }


def analyze(serial, rows, thing, session):
    seqs, cuts, uptimes = [], [], []
    for line in serial.splitlines():
        marker = '[Shadow] reported -> '
        if marker in line:
            state = json.loads(line.split(marker, 1)[1])["state"]["reported"]
            if 'seq' not in state:
                raise ValueError('Publicacion sin seq: cargar el firmware actualizado')
            seqs.append(number(state['seq']))
            if 'uptime_s' in state:
                uptimes.append(number(state['uptime_s']))
        cut = re.search(r'\[Barrera\] Corte detectado \(#(\d+)\)', line)
        if cut:
            cuts.append(int(cut[1]))
    if not seqs:
        raise ValueError('No hay publicaciones exitosas identificadas en el monitor')
    for values in (seqs, cuts, uptimes):
        if any(b < a for a, b in zip(values, values[1:])):
            raise ValueError('Hay reinicios o datos fuera de orden; separar por sesion')
    stored_seqs, stored_cuts = [], []
    for row in rows:
        if row.get('thingName', '').strip().strip("'\"") != thing:
            continue
        kind = row.get('tipo', '').strip().strip("'\"") or row.get('tipo_ts', '').split('#')[0]
        if kind == 'lectura':
            if row.get('seq') in (None, ''):
                raise ValueError('Lectura sin seq en la cohorte exportada')
            stored_seqs.append(number(row['seq']))
        elif kind == 'corte':
            stored_cuts.append(number(row['cortes']))
    readings = compare(seqs, stored_seqs)
    events = compare(cuts, stored_cuts)
    errors = ('faltantes','inesperados','duplicados_publicados','duplicados_almacenados')
    ok = not any(result[key] for result in (readings, events) for key in errors)
    return {"thingName": thing, "sesion": session,
            "lecturas": readings, "cortes": events,
            "cruce_completo": ok,
            "nota": "Cruce de archivos suministrados; verificar cohorte y evidencia fisica por separado"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('serial', 'dynamodb', 'thing', 'sesion', 'salida'):
        parser.add_argument('--'+arg, required=True)
    args = parser.parse_args()
    try:
        with Path(args.dynamodb).open(encoding='utf-8-sig', newline='') as f:
            rows = list(csv.DictReader(f))
        result = analyze(Path(args.serial).read_text(encoding='utf-8-sig'), rows,
                         args.thing, args.sesion)
    except (ValueError, KeyError, OSError) as error:
        parser.error(str(error))
    Path(args.salida).write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['cruce_completo'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
