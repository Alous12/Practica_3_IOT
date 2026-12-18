"""Cruce de publicado_ms del ESP32 con guardado posterior a PutItem; solo sesion actual."""
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import statistics

folder=Path(__file__).resolve().parent
source=folder/'cloudwatch-original.csv'
capture=json.loads((folder/'publicaciones.json').read_text(encoding='utf-8'))
assert capture['motivo_fin']=='objetivo_publicaciones_con_ACK'
assert hashlib.sha256((folder/'monitor-serie.log').read_bytes()).hexdigest()==capture['sha256_monitor']
raw=folder/'cloudwatch-original.csv'
if raw.exists(): assert raw.read_bytes()==source.read_bytes(),'La exportacion original cambio'
else: shutil.copyfile(source,raw)
with raw.open(encoding='utf-8-sig',newline='') as stream: rows=list(csv.DictReader(stream))
by_seq={p['seq']:p for p in capture['publicaciones']}
assert len(by_seq)==len(capture['publicaciones'])==31
samples=[]; log_keys=[]; differences=[]
epoch=datetime(1970,1,1,tzinfo=timezone.utc)
def milliseconds(moment):
    delta=moment-epoch
    return delta.days*86400000+delta.seconds*1000+delta.microseconds//1000
for number,row in enumerate(rows,1):
    prefix,logged,request,payload=row['@message'].strip().split('\t',3)
    message=json.loads(payload)
    assert prefix=='[INFO]' and message['evento']=='guardado' and message['thing']=='vigilante-123456'
    key=message['tipo_ts'].split('#')
    assert key[0]=='lectura' and len(key)==3
    seq=message['seq']; assert type(seq) is int and seq in by_seq
    assert int(row['serie'])==seq and key[2]==format(seq,'020d')
    start=datetime.fromisoformat(key[1].replace('Z','+00:00'))
    end=datetime.fromisoformat(row['@timestamp'].replace('Z','+00:00'))
    if end.tzinfo is None: end=end.replace(tzinfo=timezone.utc)
    info_time=datetime.fromisoformat(logged.replace('Z','+00:00'))
    difference=milliseconds(end)-milliseconds(info_time)
    if difference: differences.append({'fila':number,'diferencia_ms':difference})
    publication=by_seq[seq]
    assert milliseconds(start)==publication['publicado_ms'],'La clave no corresponde a la marca capturada en el ESP32'
    assert publication['clientToken'] in capture['acknowledgements']
    latency=milliseconds(end)-publication['publicado_ms']
    samples.append({'numero':number,'repeticion_csv':number+1,'seq':seq,'clientToken':publication['clientToken'],
        'publicado_ms':publication['publicado_ms'],'publicado_ESP_utc':start.isoformat(),
        'guardado_utc':end.isoformat(),'guardado_INFO_utc':info_time.isoformat(),
        'valor_ms':latency,'valor_hasta_INFO_ms':milliseconds(info_time)-publication['publicado_ms'],
        'diferencia_timestamp_exportado_vs_INFO_ms':difference,'dentro_5000_ms':0<=latency<=5000,
        'request_id':request,'tipo_ts':message['tipo_ts'],'log_stream':row['@logStream'],
        'fila_cloudwatch':number,'fecha_local':start.astimezone(timezone.utc).isoformat()})
    log_keys.append(message['tipo_ts'])
counts=Counter(s['seq'] for s in samples)
missing=sorted(set(by_seq)-set(counts)); duplicates=sorted(k for k,n in counts.items() if n>1)
assert len(samples)==31 and not missing and not duplicates
assert len(set(log_keys))==31
values=[s['valor_ms'] for s in samples]
result={'prueba':'LU-I01','sesion':capture['sesion'],'thingName':'vigilante-123456',
    'metodo':'@timestamp UTC de guardado, emitido despues de PutItem, menos publicado_ms UTC NTP del ESP32 capturado en el mismo paquete; cruce por seq, marca y clave de lectura.',
    'resumen':{'n':len(samples),'media_ms':statistics.mean(values),'mediana_ms':statistics.median(values),
        'minimo_ms':min(values),'maximo_ms':max(values),'limite_ms':5000,'dentro_limite':sum(s['dentro_5000_ms'] for s in samples)},
    'seq_inicial':min(counts),'seq_final':max(counts),'faltantes':missing,'duplicados':duplicates,
    'muestras_negativas':[s['seq'] for s in samples if s['valor_ms']<0],
    'fallos_captura':capture['fallos'],'reintentos_publicacion':len(capture['reintentos']),
    'diferencias_timestamp_exportado_vs_INFO':differences,'muestras':samples,
    'fuentes':{'monitor':'monitor-serie.log','publicaciones':'publicaciones.json','logs':'cloudwatch-original.csv','consulta':'consulta-cloudwatch.txt'},
    'sha256_monitor':capture['sha256_monitor'],'sha256_cloudwatch':hashlib.sha256(raw.read_bytes()).hexdigest(),
    'limites':['Medicion entre el reloj NTP del ESP32 y el reloj de AWS; la incertidumbre de sincronizacion no se cuantifico independientemente.',
        'Incluye construccion y envio del paquete, IoT, invocacion Lambda y PutItem hasta el log; no mide reconocimiento de voz, efecto fisico ni render del dashboard.',
        'ACK del Shadow se contrasta por clientToken, pero el final de la latencia es el log guardado de DynamoDB, no el ACK.',
        'Se incluyen las 31 publicaciones capturadas, sin seleccionar solo muestras favorables; la serie no ensaya desconexiones.',
        'Se conserva @timestamp de la exportacion como final; cualquier diferencia frente a la fecha INFO interna se registra por muestra, sin excluirla.']}
(folder/'analisis-final.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:result[k] for k in ['sesion','resumen','seq_inicial','seq_final','faltantes','duplicados','muestras_negativas','fallos_captura','reintentos_publicacion']},ensure_ascii=True))
