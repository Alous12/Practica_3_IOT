"""RU-V03: analiza los ciclos de alarma por Alexa y su apagado automatico.

Uso: python analizar-cloudwatch.py [carpeta]   (por defecto, la carpeta del script)
Lee cloudwatch-original.csv y monitor-serie.log; escribe analisis-cloudwatch.json.
Los tiempos de apagado salen solo del reloj del monitor serie (un unico reloj).
El CSV aporta los RequestId y la latencia de sondeo; no se restan ambos relojes.
"""
import csv, hashlib, json, re, statistics, sys
from datetime import datetime, timedelta
from pathlib import Path

base = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
INICIO_SERIE = "17:27:48"   # hora local del PC (UTC-04); reinicio de la serie
OBJETIVO_S, TOL_S = 30.0, 1.0
UTC_OFFSET_H = 4

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def seg(hms):
    h, m, s = hms.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)

# --- CloudWatch ---
ordenes = []
with open(base / "cloudwatch-original.csv", encoding="utf-8", newline="") as f:
    for row in csv.DictReader(f):
        m = re.search(r"(\{.*\})", row["@message"], re.S)
        if not m:
            continue
        d = json.loads(m.group(1))
        if d.get("evento") != "comando_alarma":
            continue
        rid = re.search(r"Z\t([0-9a-f-]{36})\t", row["@message"]).group(1)
        ordenes.append({"timestamp_utc": row["@timestamp"], "request_id": rid,
                        "objetivo": d["objetivo"], "confirmado": d["confirmado"],
                        "latencia_ms": d["latencia_ms"]})

# --- Monitor serie ---
eventos, red = [], []
for linea in open(base / "monitor-serie.log", encoding="utf-8", errors="replace"):
    m = re.match(r"(\d\d:\d\d:\d\d\.\d+) > (.*)", linea)
    if not m:
        continue
    hora, texto = m.group(1), m.group(2)
    if "[Alarma] Encendida" in texto:
        eventos.append(("ON", hora))
    elif "[Alarma] Apagada" in texto:
        eventos.append(("OFF", hora))
    elif re.search(r"\[MQTT\]|\[WiFi\]|Reinicio|\[Portal\]", texto):
        red.append((hora, texto[:100]))

ciclos, previos, on = [], [], None
for tipo, hora in eventos:
    if tipo == "ON":
        on = hora
    elif on:
        dur = round(seg(hora) - seg(on), 3)
        (ciclos if seg(on) >= seg(INICIO_SERIE) else previos).append(
            {"encendida_local": on, "apagada_local": hora, "duracion_s": dur,
             "dentro_de_30_mas_menos_1": abs(dur - OBJETIVO_S) <= TOL_S})
        on = None

red_serie = [r for r in red if seg(r[0]) > seg(INICIO_SERIE)]
for i, c in enumerate(ciclos, 1):
    c["ciclo"] = i
    c["encendida_utc"] = (datetime.strptime(c["encendida_local"], "%H:%M:%S.%f")
                          + timedelta(hours=UTC_OFFSET_H)).strftime("%H:%M:%S.%f")[:-3]
    c["apagada_utc"] = (datetime.strptime(c["apagada_local"], "%H:%M:%S.%f")
                        + timedelta(hours=UTC_OFFSET_H)).strftime("%H:%M:%S.%f")[:-3]

dur = [c["duracion_s"] for c in ciclos]
lat = [o["latencia_ms"] for o in ordenes]
res = {
    "prueba": "RU-V03-alarma-intento01",
    "thing": "vigilante-123456",
    "inicio_serie_local": INICIO_SERIE,
    "criterio": f"{OBJETIVO_S:g} +/- {TOL_S:g} s entre [Alarma] Encendida y [Alarma] Apagada, sin orden de apagado",
    "ciclos_serie": len(ciclos),
    "ciclos_dentro_del_criterio": sum(c["dentro_de_30_mas_menos_1"] for c in ciclos),
    "duracion_s": {"media": round(statistics.mean(dur), 3), "min": min(dur), "max": max(dur)},
    "ciclos": ciclos,
    "ciclos_previos_ensayo_no_sumados": previos,
    "eventos_red_en_la_serie": red_serie,
    "ordenes_cloudwatch": {
        "n": len(ordenes),
        "confirmadas": sum(o["confirmado"] for o in ordenes),
        "request_id_distintos": len({o["request_id"] for o in ordenes}),
        "objetivos": sorted({o["objetivo"] for o in ordenes}),
        "latencia_sondeo_ms": {"media": round(statistics.mean(lat), 1), "min": min(lat), "max": max(lat)},
        "detalle": ordenes,
    },
    "sha256": {"cloudwatch-original.csv": sha(base / "cloudwatch-original.csv"),
               "monitor-serie.log": sha(base / "monitor-serie.log")},
}
(base / "analisis-cloudwatch.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: res[k] for k in ("ciclos_serie", "ciclos_dentro_del_criterio", "duracion_s")}, ensure_ascii=False))
print("ordenes:", res["ordenes_cloudwatch"]["n"], "confirmadas:", res["ordenes_cloudwatch"]["confirmadas"],
      "ids:", res["ordenes_cloudwatch"]["request_id_distintos"], res["ordenes_cloudwatch"]["latencia_sondeo_ms"])
print("previos excluidos:", len(previos), "| red en la serie:", red_serie)
