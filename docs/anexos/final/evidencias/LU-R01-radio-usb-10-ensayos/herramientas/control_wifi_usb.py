"""Encola solo w/r al unico proceso que tiene abierto el monitor serie."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import uuid

def send(folder, command):
    if command not in ('w','r'):
        raise ValueError('Solo se permiten las ordenes de red w/r')
    folder=Path(folder).resolve()
    state=json.loads((folder/'captura.json').read_text(encoding='utf-8'))
    if not state.get('control_usb_habilitado') or (folder/'sha256-monitor.txt').exists():
        raise RuntimeError('La captura no admite control USB o ya termino')
    target=folder/'comando-usb.txt'
    if target.exists():
        raise RuntimeError('Hay una orden pendiente; no se sobrescribe')
    temporary=folder/f'.comando-{uuid.uuid4().hex}.tmp'
    temporary.write_text(command,encoding='utf-8')
    temporary.rename(target)
    return {'utc':datetime.now(timezone.utc).isoformat(),'byte':command}

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('command',choices=['w','r'])
    args=parser.parse_args()
    print(json.dumps(send(args.folder,args.command)))
