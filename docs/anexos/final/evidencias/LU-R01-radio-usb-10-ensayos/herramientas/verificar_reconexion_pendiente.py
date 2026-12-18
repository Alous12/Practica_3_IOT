"""Comprueba que la captura preserve el orden, los fallos y las medidas tardias."""
from datetime import datetime, timedelta, timezone
import json
import unittest
from capturar_reconexion_pendiente import PendingVoiceReconnectSeries


class CaptureChecks(unittest.TestCase):
    def emit(self, series, second, line):
        stamp=(datetime(2026,12,18,tzinfo=timezone.utc)+timedelta(seconds=second)).isoformat()
        series.observe(line,second,stamp)

    def start(self):
        series=PendingVoiceReconnectSeries()
        state={'modo':'manual','puerta':'abierta','alarma':'apagada','laser':'encendido',
               'barrera':'libre','movimiento':False,'sensor_listo':True,'origen':'voz','seq':1}
        self.emit(series,0,'[Shadow] reported -> '+json.dumps({'state':{'reported':state}}))
        self.emit(series,1,'[WiFi] Desconectada por USB: radio apagada; NVS conservada.')
        return series,state

    def finish(self,series,state,restore=61,reported=64):
        self.emit(series,restore,'[WiFi] Reanudada por USB: conectando a la red guardada.')
        self.emit(series,restore+1,'[WiFi] Conectado a red')
        self.emit(series,restore+1.5,'[Shadow] delta recibido')
        self.emit(series,restore+1.6,'[Puerta] Cerrando')
        state=dict(state,puerta='cerrada',seq=2)
        self.emit(series,reported,'[Shadow] reported -> '+json.dumps({'state':{'reported':state}}))
        return series.trials[0]

    def test_complete_chain(self):
        s,state=self.start(); t=self.finish(s,state)
        self.assertEqual(len(s.trials),1)
        self.assertEqual(t['desconexion_hasta_r_ms'],60000)
        self.assertEqual(t['valor_ms'],3000)
        self.assertEqual(t['reported_desde_wifi_ms'],2000)
        self.assertEqual(t['advertencias'],[])
        self.assertEqual(t['orden_voz_confirmada'],'pendiente')
        self.assertEqual(t['confirmacion_fisica'],'pendiente')

    def test_early_restore_and_premature_close_are_flagged(self):
        s,state=self.start()
        self.emit(s,10,'[Puerta] Cerrando')
        t=self.finish(s,state,restore=60,reported=63)
        self.assertIn('cierre antes de restaurar la radio',t['advertencias'])
        self.assertIn('radio restaurada antes de 60 s',t['advertencias'])

    def test_late_report_is_preserved(self):
        s,state=self.start(); t=self.finish(s,state,reported=92.1)
        self.assertEqual(t['valor_ms'],31100)
        self.assertIsNotNone(t['reported_cerrado_utc'])
        self.assertEqual(len(s.trials),1)


if __name__=='__main__':
    unittest.main()
