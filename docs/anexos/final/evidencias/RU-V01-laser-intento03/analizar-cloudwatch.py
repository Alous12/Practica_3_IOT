"""Analisis reproducible de la serie seleccionada, sin alterar las fuentes."""
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import statistics
import sys

folder=Path(sys.argv[1]).resolve()
source=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else folder/'cloudwatch-original.csv'
raw=source.read_bytes()
target=folder/'cloudwatch-original.csv'
if source!=target:
    assert not target.exists(), 'CSV original ya conservado.'
    shutil.copy2(source,target)
rows=list(csv.DictReader(raw.decode('utf-8-sig').splitlines(keepends=True)))
events=[]
for row in rows:
    message=row['@message'].strip()
    match=re.search(r'\{.*\}',message,re.S)
    assert match
    event=json.loads(match.group(0))
    pieces=message.split('\t',3)
    assert event['evento']=='comando_laser' and event['thing']=='vigilante-123456'
    assert type(event['confirmado']) is bool and type(event['latencia_ms']) is int
    assert 0<=event['latencia_ms']<=3000 and event['confirmado'] is True
    events.append({**event,'timestamp_cloudwatch_utc':row['@timestamp'].replace(' ','T')+'Z',
                   'timestamp_en_mensaje_utc':pieces[1],'request_id':pieces[2]})
assert len(events)==20 and len({e['request_id'] for e in events})==20
assert events==sorted(events,key=lambda e:e['timestamp_cloudwatch_utc'])
assert [e['objetivo'] for e in events]==['apagado','encendido']*10
validation=json.loads((folder/'validacion-serie-pendiente-cloudwatch.json').read_text(encoding='utf-8'))
physical=json.loads((folder/'confirmacion-fisica-operadora.json').read_text(encoding='utf-8'))
assert physical['cambios_fisicos_confirmados']==20
assert validation['sha256_monitor']==hashlib.sha256((folder/'monitor-serie.log').read_bytes()).hexdigest()
assert not validation['reinicios_en_serie'] and not validation['reconexiones_mqtt_en_serie']
samples=[]
for original,event in zip(validation['muestras'],events):
    assert original['accion']==event['objetivo']
    stamp=datetime.fromisoformat(event['timestamp_cloudwatch_utc'].replace('Z','+00:00'))
    samples.append({**original,'repeticion':original['ciclo'],'cloudwatch':event,
        'latencia_ms':event['latencia_ms'],'confirmado_shadow_cloudwatch':event['confirmado'],
        'cambio_fisico_confirmado_operadora':True,'cumple_confirmacion_3s':True,
        'reported_seq':original['reported']['seq'],
        'fecha_log_local':stamp.astimezone(timezone(timedelta(hours=-4))).isoformat(timespec='milliseconds'),
        'asociacion':'Por orden temporal y objetivo alternado. Veinte solicitudes, veinte cambios UART, sin ordenes adicionales observadas en el intervalo. UART no contiene requestId.'})
assert len({s['reported_seq'] for s in samples})==20

def stats(items):
    values=[e['latencia_ms'] for e in items]
    return {'n':len(items),'confirmados':sum(e['confirmado'] for e in items),
        'sin_confirmacion':sum(not e['confirmado'] for e in items),
        'confirmados_en_3000ms':sum(e['confirmado'] and e['latencia_ms']<=3000 for e in items),
        'espera_todas_ms':{'minimo':min(values),'media':statistics.mean(values),
            'mediana':statistics.median(values),'maximo':max(values),'suma':sum(values)},
        'muestras_con_cero_ms':values.count(0)}

result={'prueba':'RU-V01-laser-intento03','fecha':'2026-12-09','thing':'vigilante-123456',
    'fuente_cloudwatch':'cloudwatch-original.csv','sha256_csv_original':hashlib.sha256(raw).hexdigest(),
    'sha256_monitor':validation['sha256_monitor'],
    'metrica':'Tiempo de sondeo de reported en DeviceGateway.wait_for, despues de enviar desired. No incluye reconocimiento de voz ni la escritura UpdateThingShadow previa. No es voz a efecto fisico.',
    'resumen':{'total':stats(events),**{action:stats([e for e in events if e['objetivo']==action]) for action in ('apagado','encendido')}},
    'muestras':samples,'confirmacion_fisica_operadora':physical,
    'intervalo_logs_utc':{'desde':events[0]['timestamp_cloudwatch_utc'],'hasta':events[-1]['timestamp_cloudwatch_utc']},
    'intervalo_recepcion_pc_uart_utc':validation['intervalo_medicion_recepcion_pc_utc'],
    'rssi_durante_los_cambios':validation['rssi_en_primer_reporte_de_cada_cambio'],
    'reinicios_en_serie':validation['reinicios_en_serie'],'reconexiones_mqtt_en_serie':validation['reconexiones_mqtt_en_serie'],
    'preparacion':validation['preparacion'],
    'resultado':'20/20 cambios fisicos confirmados por la operadora y registrados por UART. 20/20 logs confirmado=true con sondeo <=3000 ms. Confirmacion Shadow cumple el umbral en esta serie.',
    'limites':['Solicitudes escritas en simulador Alexa; no es medicion de reconocimiento de voz hablada.',
        'Falta video sincronizado voz a efecto para acreditar el tiempo fisico total de RNF3; puerta se evalua por separado.',
        'No se restan relojes PC y AWS. Tiempos NTP del dispositivo conservados sin usarlos para aprobar latencia fisica.',
        'La serie mide su intervalo de veinte ordenes. El reinicio y la configuracion de red precedentes son preparacion y no se cuentan como orden Alexa.',
        'No se certifica que la red sea la unica causa de resultados obtenidos.']}
assert result['resumen']['total']['espera_todas_ms']['suma']==13446
assert result['resumen']['total']['confirmados']==20
(folder/'analisis-cloudwatch.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result['resumen'],ensure_ascii=True))
