"""Captura pasiva: corte del haz -> orden de cierre/alarma (ALE-L01/L02).
No envia comandos. Los tiempos son recepciones UART del mismo reloj del PC.
Las observaciones fisicas deben ser confirmadas por la operadora por separado.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
import serial

def utc():
    return datetime.now(timezone.utc).isoformat()

class Series:
    def __init__(self):
        self.state = None
        self.state_time = None
        self.pir_time = None
        self.delta_time = None
        self.trials = []
        self.restarts = []
        self.active = None

    def observe(self, line, instant, stamp):
        notices = []
        if '[Vigilante] Reinicio' in line or 'Brownout' in line or 'Guru Meditation' in line:
            self.restarts.append({'utc': stamp, 'linea': line})
            self.state = None
            self.state_time = None
            if self.active:
                self.active['advertencias'].append('reinicio o fallo durante el ensayo')
                self.active = None
        if '[PIR] Movimiento detectado' in line:
            self.pir_time = instant
            if self.active and 0 <= instant - self.active['monotonico_s'] <= 1:
                self.active['advertencias'].append('PIR detecto movimiento junto al corte')
        if 'delta recibido' in line:
            self.delta_time = instant
            if self.active and 0 <= instant - self.active['monotonico_s'] <= 1:
                self.active['advertencias'].append('delta junto al corte; revisar causalidad')
        marker = '[Shadow] reported -> '
        if marker in line:
            try:
                state = json.loads(line.split(marker, 1)[1])['state']['reported']
            except (ValueError, KeyError, TypeError):
                return notices
            changed = self.state is None or any(state.get(k) != self.state.get(k)
                for k in ('modo', 'puerta', 'alarma', 'barrera', 'movimiento', 'sensor_listo'))
            self.state, self.state_time = state, instant
            if changed:
                notices.append('ESTADO ' + json.dumps({k: state.get(k) for k in
                    ('modo', 'puerta', 'alarma', 'laser', 'barrera', 'movimiento', 'sensor_listo')}, ensure_ascii=False))
        if '[Barrera] Corte detectado' in line:
            warnings = []
            baseline = dict(self.state or {})
            if self.state_time is None or instant - self.state_time > 90:
                warnings.append('sin estado previo reciente')
            required = {'modo': 'automatico', 'puerta': 'abierta', 'alarma': 'apagada',
                        'laser': 'encendido', 'barrera': 'libre', 'movimiento': False}
            for key, expected in required.items():
                if baseline.get(key) != expected:
                    warnings.append(f'previo {key}={baseline.get(key)!r}; esperado {expected!r}')
            if self.pir_time is not None and instant - self.pir_time <= 0.2:
                warnings.append('PIR detecto movimiento junto al corte')
            if self.delta_time is not None and instant - self.delta_time <= 0.2:
                warnings.append('delta junto al corte; revisar causalidad')
            trial = {'numero': len(self.trials) + 1, 'corte_utc': stamp,
                     'monotonico_s': instant, 'estimulo': line, 'estado_previo': baseline,
                     'alarma_orden_ms': None, 'cierre_orden_ms': None,
                     'advertencias': warnings, 'confirmacion_fisica': 'pendiente'}
            self.trials.append(trial)
            self.active = trial
            notices.append(f'CORTE {trial["numero"]}: ' + ('revisar condiciones' if warnings else 'condiciones previas correctas'))
        if self.active:
            delay = instant - self.active['monotonico_s']
            if 0 <= delay <= 3:
                for token, key in (('[Puerta] Cerrando', 'cierre_orden_ms'), ('[Alarma] Encendida', 'alarma_orden_ms')):
                    if token in line and self.active[key] is None:
                        self.active[key] = round(delay * 1000, 3)
                        self.active[key.replace('_ms', '_utc')] = stamp
                        notices.append(f'ENSAYO {self.active["numero"]}: {key}={self.active[key]} ms (recepcion UART)')
        return notices

def main(series_factory=Series, test_ids=('ALE-L01', 'ALE-L02'), title='CAPTURA EDGE LASER'):
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', default='COM4')
    parser.add_argument('--folder', required=True)
    parser.add_argument('--minutes', type=int, default=30)
    parser.add_argument('--control-usb', action='store_true', help='Permite solo w/r desde comando-usb.txt; por defecto solo lectura.')
    args = parser.parse_args()
    folder = Path(args.folder).resolve()
    folder.mkdir(parents=True, exist_ok=False)
    log_path = folder / 'monitor-serie.log'
    series = series_factory()
    start, start_time = utc(), time.monotonic()
    reason = 'duracion maxima'
    usb_commands = []
    port = serial.Serial(port=None, baudrate=115200, timeout=0.25)
    port.dtr = False
    port.rts = False
    port.port = args.port

    def save():
        data = {'pruebas': list(test_ids), 'inicio_utc': start,
                'actualizado_utc': utc(), 'motivo': reason, 'ultimo_estado': series.state,
                'ensayos': series.trials, 'reinicios_o_fallos': series.restarts,
                'control_usb_habilitado': args.control_usb, 'comandos_usb': usb_commands,
                'limites': 'Intervalos entre recepciones de lineas UART en el PC. No mide movimiento fisico ni retardo desde el cruce fisico. Las condiciones, causalidad y efectos requieren revision y confirmacion de la operadora.'}
        if hasattr(series, 'extra_summary'):
            data.update(series.extra_summary())
        (folder / 'captura.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')

    try:
        port.open()
        mode = 'lector UART con control USB w/r' if args.control_usb else 'pasiva'
        print(f'{title} ACTIVA {args.port}, {mode}, sin reinicio. Esperando estado y estimulos.', flush=True)
        with log_path.open('x', encoding='utf-8') as log:
            save()
            while time.monotonic() - start_time < args.minutes * 60:
                if (folder / 'detener.txt').exists():
                    reason = 'solicitud de detener'
                    break
                command_path = folder / 'comando-usb.txt'
                if args.control_usb and command_path.exists():
                    command = command_path.read_text(encoding='utf-8').strip()
                    command_path.unlink()
                    if command in ('w', 'r'):
                        port.write(command.encode('ascii'))
                        port.flush()
                        item = {'utc': utc(), 'byte': command}
                        usb_commands.append(item)
                        log.write(item['utc'] + ' | [CONTROL USB PC] enviado ' + command + '\n')
                        log.flush()
                        print('CONTROL USB: enviado ' + command, flush=True)
                        save()
                    else:
                        print('CONTROL USB: solicitud rechazada; solo se admiten w/r.', flush=True)
                raw = port.readline()
                if not raw:
                    continue
                stamp, instant = utc(), time.monotonic()
                line = raw.decode('utf-8', errors='replace').rstrip()
                log.write(stamp + ' | ' + line + '\n')
                log.flush()
                notices = series.observe(line, instant, stamp)
                for notice in notices:
                    print(notice, flush=True)
                if any(token in line for token in ('[PIR]', '[Barrera]', '[Puerta]', '[Alarma]', '[Modo]', '[USB]')):
                    print(line, flush=True)
                save()
    except BaseException as exc:
        reason = f'{type(exc).__name__}: {exc}'
        raise
    finally:
        if args.control_usb and port.is_open and usb_commands and usb_commands[-1]['byte']=='w':
            port.write(b'r')
            port.flush()
            usb_commands.append({'utc':utc(),'byte':'r','motivo':'restauracion solicitada al finalizar captura; conexion no confirmada aqui'})
            print('CONTROL USB: restauracion solicitada al finalizar la captura.',flush=True)
        port.close()
        save()
        if log_path.exists():
            (folder / 'sha256-monitor.txt').write_text(hashlib.sha256(log_path.read_bytes()).hexdigest() + '\n', encoding='ascii')
        print(f'Captura finalizada; puerto liberado. Carpeta: {folder}', flush=True)

if __name__ == '__main__':
    main()
