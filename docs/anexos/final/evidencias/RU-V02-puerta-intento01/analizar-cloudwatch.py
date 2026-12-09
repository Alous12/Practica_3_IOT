"""Cruce reproducible de los diez ciclos de puerta por Alexa."""
import csv
from datetime import datetime,timedelta,timezone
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
if source!=folder/'cloudwatch-original.csv':
    assert not (folder/'cloudwatch-original.csv').exists()
    shutil.copy2(source,folder/'cloudwatch-original.csv')
events=[]
for row in csv.DictReader(raw.decode('utf-8-sig').splitlines(keepends=True)):
    message=row['@message'].strip()
    event=json.loads(re.search(r'\{.*\}',message,re.S).group())
    parts=message.split('\t',3)
    assert event['evento']=='comando_puerta' and event['thing']=='vigilante-123456'
    assert event['confirmado'] is True and type(event['latencia_ms']) is int and 0<=event['latencia_ms']<=3000
    events.append({**event,'timestamp_cloudwatch_utc':row['@timestamp'].replace(' ','T')+'Z',
        'timestamp_en_mensaje_utc':parts[1],'request_id':parts[2]})
assert len(events)==20 and len({e['request_id'] for e in events})==20
assert events==sorted(events,key=lambda e:e['timestamp_cloudwatch_utc'])
assert [e['objetivo'] for e in events]==['abierta','cerrada']*10
validation=json.loads((folder/'validacion-serie-pendiente-cloudwatch.json').read_text(encoding='utf-8'))
assert len(validation['muestras'])==20
assert hashlib.sha256((folder/'monitor-serie.log').read_bytes()).hexdigest()==validation['sha256_monitor']
assert not validation['reinicios_en_serie'] and not validation['reconexiones_mqtt_en_serie']
samples=[]
for ordinal,(sample,event) in enumerate(zip(validation['muestras'],events),start=1):
    assert sample['objetivo']==event['objetivo'] and sample['reported']['modo']=='manual'
    assert sample['cambio_fisico_confirmado_operadora'] is True
    stamp=datetime.fromisoformat(event['timestamp_cloudwatch_utc'].replace('Z','+00:00'))
    samples.append({**sample,'repeticion':ordinal,'cloudwatch':event,'latencia_ms':event['latencia_ms'],
        'confirmado_shadow_cloudwatch':True,'cumple_confirmacion_3s':True,
        'fecha_log_local':stamp.astimezone(timezone(timedelta(hours=-4))).isoformat(timespec='milliseconds'),
        'asociacion':'Por orden temporal y objetivo alternado; veinte logs y veinte cambios UART en diez ciclos. UART no contiene RequestId de Alexa.'})

def stats(items):
    values=[e['latencia_ms'] for e in items]
    return {'n':len(items),'confirmados':sum(e['confirmado'] for e in items),'sin_confirmacion':sum(not e['confirmado'] for e in items),
        'confirmados_en_3000ms':sum(e['confirmado'] and e['latencia_ms']<=3000 for e in items),
        'espera_todas_ms':{'minimo':min(values),'media':statistics.mean(values),'mediana':statistics.median(values),'maximo':max(values),'suma':sum(values)},
        'muestras_con_cero_ms':values.count(0)}

result={'prueba':'RU-V02-puerta-intento01','fecha':'2026-12-09','thing':'vigilante-123456','ciclos':10,
    'fuente_cloudwatch':'cloudwatch-original.csv','sha256_csv_original':hashlib.sha256(raw).hexdigest(),
    'sha256_monitor':validation['sha256_monitor'],
    'metrica':'latencia_ms del sondeo de reported en wait_for_door, despues de enviar desired.puerta. No incluye reconocimiento de voz ni UpdateThingShadow previo. No mide el tiempo exacto hasta el giro del servo.',
    'resumen':{'total':stats(events),**{target:stats([e for e in events if e['objetivo']==target]) for target in ('abierta','cerrada')}},
    'muestras':samples,'confirmacion_operadora':validation['confirmacion_operadora'],
    'intervalo_logs_utc':{'desde':events[0]['timestamp_cloudwatch_utc'],'hasta':events[-1]['timestamp_cloudwatch_utc']},
    'intervalo_recepcion_pc_uart_utc':validation['intervalo_medicion_recepcion_pc_utc'],
    'reinicios_en_serie':validation['reinicios_en_serie'],'reconexiones_mqtt_en_serie':validation['reconexiones_mqtt_en_serie'],
    'resultado':'10/10 aperturas y 10/10 cierres observados por la operadora, UART y confirmado=true en CloudWatch; veinte sondeos <=3000 ms.',
    'limites':['Ordenes escritas en simulador. Se registra el cambio fisico por observacion de la operadora.',
        'Reported.puerta representa el estado del actuador; no hay sensor de contacto independiente.',
        'No se cuantifica el tiempo fisico total voz a efecto. Los tiempos publicados son de sondeo de confirmacion Shadow.',
        'No se restan relojes PC y AWS.']}
assert result['resumen']['total']['espera_todas_ms']['suma']==23304
assert len({sample['reported']['seq'] for sample in samples})==20
(folder/'analisis-cloudwatch.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result['resumen'],ensure_ascii=True))
