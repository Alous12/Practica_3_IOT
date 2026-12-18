"""LU-R01: registra una orden de voz pendiente tras una desconexion USB w/r.

No accede a Alexa ni envia ordenes de puerta. El control USB de la captura
compartida admite solo w/r. Las confirmaciones de voz y efecto son separadas.
"""
import json
from capturar_edge_laser import main


class PendingVoiceReconnectSeries:
    def __init__(self):
        self.state = None
        self.state_time = None
        self.trials = []
        self.restarts = []
        self.active = None
        self.wifi_up = None
        self.network_events = []

    def extra_summary(self):
        return {'wifi_conectada_segun_uart': self.wifi_up,
                'eventos_red': self.network_events,
                'metodo_LU_R01': 'Modo manual, puerta abierta, radio WiFi apagada por USB al menos 60 s; cierra la puerta por Alexa durante el corte. Tras r, registrar delta, orden y reported. Voz y efecto fisico requieren confirmaciones independientes.',
                'limite_tiempo': '30 s desde el reconocimiento UART de r hasta reported cerrado; tambien se registra desde WiFi conectado. Recepciones UART del PC, no giro fisico completo ni lectura directa del Shadow.'}

    def observe(self, line, instant, stamp):
        notes = []
        if any(t in line for t in ('[Vigilante] Reinicio', 'Brownout', 'Guru Meditation', 'rst:0x')):
            self.restarts.append({'utc': stamp, 'linea': line})
            if self.active and not self.active.get('reported_cerrado_utc'):
                self.active['advertencias'].append('reinicio durante el ensayo')
            self.state, self.state_time, self.wifi_up = None, None, None

        if '[WiFi] Desconectada por USB:' in line:
            warnings = []
            expected = {'modo': 'manual', 'puerta': 'abierta', 'alarma': 'apagada',
                        'laser': 'encendido', 'barrera': 'libre', 'movimiento': False, 'sensor_listo': True}
            for key, value in expected.items():
                if (self.state or {}).get(key) != value:
                    warnings.append(f'previo {key}={(self.state or {}).get(key)!r}; esperado {value!r}')
            age = None if self.state_time is None else instant - self.state_time
            if age is None or age > 90:
                warnings.append('sin reported previo reciente')
            if self.active and not self.active.get('reported_cerrado_utc'):
                warnings.append('el ciclo previo no tiene reported cerrado')
            self.wifi_up = False
            self.active = {'prueba': 'LU-R01', 'numero_captura': len(self.trials)+1,
                           'wifi_perdida_utc': stamp, 'monotonico_perdida_s': instant,
                           'estado_previo': dict(self.state or {}), 'antiguedad_estado_s': age,
                           'advertencias': warnings, 'restauracion_usb_utc': None,
                           'wifi_conectada_utc': None, 'delta_utc': None, 'cierre_orden_utc': None,
                           'reported_cerrado_utc': None, 'valor_ms': None,
                           'orden_voz_confirmada': 'pendiente', 'confirmacion_fisica': 'pendiente'}
            self.trials.append(self.active)
            self.network_events.append({'utc': stamp, 'evento': 'radio_apagada_usb', 'ciclo': len(self.trials)})
            notes.append(f'LU-R01 CICLO {len(self.trials)}: radio WiFi desconectada; esperando orden de voz y restauracion.')

        trial = self.active
        if trial and '[WiFi] Reanudada por USB:' in line and not trial['restauracion_usb_utc']:
            trial.update(restauracion_usb_utc=stamp, monotonico_restauracion_s=instant,
                         desconexion_hasta_r_ms=round((instant-trial['monotonico_perdida_s'])*1000, 3))
            if trial['desconexion_hasta_r_ms'] < 60000:
                trial['advertencias'].append('radio restaurada antes de 60 s')
            notes.append('LU-R01: restauracion solicitada; midiendo hasta delta y reported cerrado.')

        if '[WiFi] Conectado a ' in line:
            self.wifi_up = True
            self.network_events.append({'utc': stamp, 'evento': 'wifi_conectada'})
            if trial and trial['restauracion_usb_utc'] and not trial['wifi_conectada_utc']:
                trial['wifi_conectada_utc'] = stamp
                trial['monotonico_wifi_s'] = instant

        if trial and 'delta recibido' in line:
            if not trial['restauracion_usb_utc']:
                trial['advertencias'].append('delta durante la desconexion')
            elif not trial['delta_utc']:
                trial['delta_utc'] = stamp

        if trial and '[Puerta] Cerrando' in line:
            if not trial['restauracion_usb_utc']:
                trial['advertencias'].append('cierre antes de restaurar la radio')
            elif not trial['cierre_orden_utc']:
                trial['cierre_orden_utc'] = stamp
                trial['cierre_desde_r_ms'] = round((instant-trial['monotonico_restauracion_s'])*1000, 3)

        if trial and self.wifi_up is False and '[Barrera] Corte detectado' in line:
            trial['advertencias'].append('corte de barrera durante la desconexion; revisar')

        marker = '[Shadow] reported -> '
        if marker in line:
            try:
                state = json.loads(line.split(marker, 1)[1])['state']['reported']
            except (ValueError, KeyError, TypeError):
                return notes
            self.state, self.state_time = state, instant
            if self.wifi_up is None:
                self.wifi_up = True
            notes.append('ESTADO ' + json.dumps({k: state.get(k) for k in
                         ('modo', 'puerta', 'alarma', 'barrera', 'movimiento', 'sensor_listo')}, ensure_ascii=False))
            if trial and trial['restauracion_usb_utc'] and not trial['reported_cerrado_utc'] and state.get('puerta') == 'cerrada':
                trial.update(reported_cerrado_utc=stamp, reported_reconexion=state,
                             valor_ms=round((instant-trial['monotonico_restauracion_s'])*1000, 3),
                             reported_desde_wifi_ms=round((instant-trial['monotonico_wifi_s'])*1000, 3) if trial.get('monotonico_wifi_s') is not None else None)
                if not trial['delta_utc'] or not trial['cierre_orden_utc']:
                    trial['advertencias'].append('reported cerrado sin secuencia delta y cierre completa')
                if state.get('modo') != 'manual' or state.get('origen') != 'voz':
                    trial['advertencias'].append('reported requiere modo manual y origen voz')
                notes.append(f"LU-R01 CICLO {trial['numero_captura']}: reported cerrado tras {trial['valor_ms']} ms desde r; falta confirmacion fisica.")
        return notes


if __name__ == '__main__':
    main(PendingVoiceReconnectSeries, ('LU-R01',), 'CAPTURA RECONEXION CON ORDEN PENDIENTE')
