"""Agrupa todos los cambios a automatico; conserva la negativa y los diez positivos."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import statistics

folder=Path(__file__).resolve().parent
capture=json.loads((folder/'captura.json').read_text(encoding='utf-8'))
assert hashlib.sha256((folder/'monitor-serie.log').read_bytes()).hexdigest()==capture['sha256_monitor']
groups=[]; active=None; state=None; last_detection=None
for line in (folder/'monitor-serie.log').read_text(encoding='utf-8').splitlines():
    stamp,_,message=line.partition(' | ')
    if not message: continue
    instant=datetime.fromisoformat(stamp)
    if '[Modo] Cambiado a automatico' in message:
        active={'inicio_utc':stamp,'baseline':state,'detecciones':[],'alarmas':[],'respuesta_nube':None,
            'separacion_desde_deteccion_previa_s':(instant-last_detection).total_seconds() if last_detection else None,
            'cortes_barrera':[]}; groups.append(active)
    match=re.search(r'\[PIR\] Movimiento detectado \(#(\d+)\)',message)
    if match:
        last_detection=instant
        if active: active['detecciones'].append({'numero_acumulado':int(match.group(1)),'utc':stamp,'publicacion':None})
    if '[Alarma] Encendida' in message and active: active['alarmas'].append(stamp)
    if '[Barrera] Corte detectado' in message and active: active['cortes_barrera'].append(stamp)
    if '[Shadow] reported -> ' in message:
        state=json.loads(message.split('[Shadow] reported -> ',1)[1])['state']['reported']
        if active:
            for detection in active['detecciones']:
                if detection['publicacion'] is None and state.get('movimiento') and state.get('detecciones')==detection['numero_acumulado']:
                    detection['publicacion']={'recepcion_pc_utc':stamp,'seq':state['seq'],'publicado_ms':state.get('publicado_ms'),
                        'ultima_deteccion':state.get('ultima_deteccion'),'modo':state.get('modo')}
            if active['respuesta_nube'] is None and state.get('modo')=='bloqueo' and state.get('alarma')=='encendida' and state.get('origen')=='nube':
                active['respuesta_nube']={'recepcion_pc_utc':stamp,'reported':state}

assert len(groups)==11
negative=groups[0]
assert len(negative['detecciones'])==2 and not negative['alarmas'] and negative['respuesta_nube'] is None
samples=[]
for number,group in enumerate(groups[1:],1):
    assert len(group['detecciones'])==3 and len(group['alarmas'])==1 and group['respuesta_nube'] is not None
    assert not group['cortes_barrera'] and group['separacion_desde_deteccion_previa_s']>=65
    assert group['baseline']['modo']=='manual' and group['baseline']['alarma']=='apagada' and group['baseline']['laser']=='apagado'
    assert group['baseline']['max_detecciones']==3 and group['baseline']['ventana_min']==1
    assert all(d['publicacion'] and d['publicacion']['modo']=='automatico' for d in group['detecciones'])
    first,_,third=group['detecciones']
    elapsed=(datetime.fromisoformat(third['utc'])-datetime.fromisoformat(first['utc'])).total_seconds()
    latency=(datetime.fromisoformat(group['alarmas'][0])-datetime.fromisoformat(third['utc'])).total_seconds()*1000
    assert elapsed<60 and latency>=0
    samples.append({'numero':number,'tercera_deteccion_utc':third['utc'],'alarma_utc':group['alarmas'][0],
        'valor_uart_ms':round(latency,6),'dentro_5000_ms':latency<=5000,
        'seq_tercera_deteccion':third['publicacion']['seq'],'seq_respuesta':group['respuesta_nube']['reported']['seq'],
        'origen':'nube','duracion_tres_pasadas_s':elapsed,'grupo':group})
values=[s['valor_uart_ms'] for s in samples]
result={'prueba':'RU-N01','sesion':capture['sesion'],'thingName':'vigilante-123456',
    'resumen_uart':{'n':len(samples),'media_ms':statistics.mean(values),'minimo_ms':min(values),'maximo_ms':max(values),
        'dentro_limite':sum(s['dentro_5000_ms'] for s in samples),'limite_ms':5000},
    'negativa':negative,'muestras':samples,'fallos_captura':capture['fallos'],'sha256_monitor':capture['sha256_monitor'],
    'estado':'UART calculado; pendiente cruce de decisiones CloudWatch sin_accion y bloqueo_activado.',
    'limites':['Recepcion UART de tercera deteccion a orden de alarma; no mide tiempo al primer sonido fisico.',
        'Origen nube y laser apagado ayudan a atribuir la respuesta; falta contraste con Lambda.',
        'Los grupos se identifican por cada cambio a automatico; se incluyen todos los grupos observados.']}
(folder/'analisis-uart.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
query=r'''fields @timestamp, @message, @logStream
| filter @message like /"thing":\s*"vigilante-123456"/
    and (@message like /"evento":\s*"sin_accion"/
         or @message like /"evento":\s*"bloqueo_activado"/)
| sort @timestamp asc
| limit 1000
'''
(folder/'consulta-cloudwatch.txt').write_text(query,encoding='utf-8')
print(json.dumps({'resumen_uart':result['resumen_uart'],'detecciones_negativa':len(negative['detecciones']),
    'fallos_captura':capture['fallos'],'confirmacion_operadora':True},ensure_ascii=True))
