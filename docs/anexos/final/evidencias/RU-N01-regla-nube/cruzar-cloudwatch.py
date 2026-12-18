"""Cruce RU-N01: todas las decisiones exportadas y todos los grupos UART capturados."""
from collections import Counter
import csv
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import shutil

folder=Path(__file__).resolve().parent
source=folder/'cloudwatch-original.csv'
uart=json.loads((folder/'analisis-uart.json').read_text(encoding='utf-8'))
assert hashlib.sha256((folder/'monitor-serie.log').read_bytes()).hexdigest()==uart['sha256_monitor']
raw=folder/'cloudwatch-original.csv'
if raw.exists(): assert raw.read_bytes()==source.read_bytes()
else: shutil.copyfile(source,raw)
groups=[uart['negativa']]+[s['grupo'] for s in uart['muestras']]
expected=[]
for group_index,group in enumerate(groups):
    for ordinal,detection in enumerate(group['detecciones'],1):
        expected.append({'grupo':group_index,'ordinal':ordinal,'deteccion':detection})
assert len(expected)==32
with raw.open(encoding='utf-8-sig',newline='') as stream: rows=list(csv.DictReader(stream))
assert len(rows)==32
matches=[]; requests=[]; seen=[]
for number,row in enumerate(rows,1):
    prefix,info,request,payload=row['@message'].strip().split('\t',3)
    message=json.loads(payload)
    assert prefix=='[INFO]' and message['thing']=='vigilante-123456'
    assert message['max_detecciones']==3 and message['ventana_min']==1
    moment=datetime.fromisoformat(row['@timestamp'].replace('Z','+00:00'))
    if moment.tzinfo is None: moment=moment.replace(tzinfo=timezone.utc)
    log_ms=round(moment.timestamp()*1000)
    candidates=[item for item in expected if 0<=log_ms-item['deteccion']['publicacion']['publicado_ms']<=5000]
    assert len(candidates)==1,('Emparejamiento ambiguo o fuera de ventana',number)
    item=candidates[0]; seen.append((item['grupo'],item['ordinal'])); requests.append(request)
    expected_event='bloqueo_activado' if item['ordinal']==3 else 'sin_accion'
    assert message['evento']==expected_event and message['detecciones_en_ventana']==item['ordinal']
    if expected_event=='bloqueo_activado':
        assert message['desired']=={'modo':'bloqueo','puerta':'cerrada','alarma':'encendida','origen':'nube'}
    matches.append({'fila_cloudwatch':number,'grupo':item['grupo'],'deteccion_en_grupo':item['ordinal'],
        'contador_acumulado_PIR':item['deteccion']['numero_acumulado'],
        'seq_publicacion':item['deteccion']['publicacion']['seq'],'publicado_ms':item['deteccion']['publicacion']['publicado_ms'],
        'log_utc':moment.isoformat(),'fecha_INFO':info,'request_id':request,'log_stream':row['@logStream'],
        'mensaje':message,'publicacion_a_log_ms':log_ms-item['deteccion']['publicacion']['publicado_ms']})
assert len(set(seen))==len(set(requests))==32
assert set(seen)=={(item['grupo'],item['ordinal']) for item in expected}
samples=[]
for sample in uart['muestras']:
    third=next(m for m in matches if m['grupo']==sample['numero'] and m['deteccion_en_grupo']==3)
    current={**sample,'valor_ms':sample['valor_uart_ms'],'decision_cloudwatch':third,
        'confirmacion_fisica':'La operadora confirmo sonido despues de la tercera pasada en los diez ensayos.'}
    samples.append(current)
result={'prueba':'RU-N01','sesion':uart['sesion'],'thingName':'vigilante-123456',
    'resumen':uart['resumen_uart'],'conteo_decisiones':dict(Counter(m['mensaje']['evento'] for m in matches)),
    'logs':len(matches),'request_id_distintos':len(set(requests)),
    'muestras':samples,'negativa':{**uart['negativa'],'decisiones_cloudwatch':[m for m in matches if m['grupo']==0],
        'resultado':'Dos detecciones, dos sin_accion con total 1 y 2; sin bloqueo ni alarma y silencio confirmado por operadora.'},
    'cruce_completo':matches,'faltantes':[],'duplicados':[],'fallos_captura':uart['fallos_captura'],
    'sha256_monitor':uart['sha256_monitor'],'sha256_cloudwatch':hashlib.sha256(raw.read_bytes()).hexdigest(),
    'metodo':'Cada log se empareja de forma unica con el publicado_ms NTP del paquete PIR anterior en <=5 s; se comprueba secuencia 1,2,3, separacion de ventanas y desired. Tiempo principal: tercera deteccion a orden de alarma por el mismo reloj UART del PC.',
    'limites':['La latencia UART no es una medicion acustica del primer pitido; el sonido se confirma cualitativamente por la operadora.',
        'Publicacion a log cruza relojes NTP/AWS sin incertidumbre cuantificada y sirve de contraste de atribucion; no sustituye el intervalo principal del mismo reloj UART.',
        'Laser apagado y puerta cerrada durante la serie; no se presenta como medida adicional de cierre fisico por la regla de Nube.',
        'La negativa es un ensayo de dos detecciones, separado de los diez positivos; no se mezclan sus tiempos.']}
(folder/'analisis-final.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:result[k] for k in ['sesion','resumen','conteo_decisiones','logs','request_id_distintos','faltantes','duplicados','fallos_captura']},ensure_ascii=True))
