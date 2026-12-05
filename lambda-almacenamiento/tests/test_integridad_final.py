"""El cruce se prueba con datos sinteticos; no son evidencia fisica."""
import importlib.util
import json
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('integridad_final',
    Path(__file__).resolve().parents[2] / 'tools/validar_integridad_final.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class IntegrityTests(unittest.TestCase):
    def log(self, seq):
        return '[Shadow] reported -> ' + json.dumps({'state': {'reported': {'seq': seq}}})

    def row(self, kind, number):
        return {'thingName': 'vigilante-123456', 'tipo': kind,
                'seq' if kind == 'lectura' else 'cortes': str(number)}

    def test_matches_every_seq_and_cut(self):
        serial = self.log(1)+'\n'+self.log(2)+'\n[Barrera] Corte detectado (#1)'
        rows = [self.row('lectura',1), self.row('lectura',2), self.row('corte',1)]
        result = module.analyze(serial, rows, 'vigilante-123456', 'sesion-1')
        self.assertTrue(result['cruce_completo'])

    def test_equal_totals_do_not_hide_missing_or_duplicate_identifiers(self):
        serial = self.log(1)+'\n'+self.log(2)
        result = module.analyze(serial, [self.row('lectura',1)]*2, 'vigilante-123456', 's')
        self.assertFalse(result['cruce_completo'])
        self.assertEqual(result['lecturas']['faltantes'], [2])
        self.assertEqual(result['lecturas']['duplicados_almacenados'], [1])

    def test_restarts_and_missing_seq_are_rejected(self):
        for serial in (self.log(2)+'\n'+self.log(1),
                       '[Shadow] reported -> {"state":{"reported":{}}}', ''):
            with self.assertRaises(ValueError):
                module.analyze(serial, [], 'vigilante-123456', 's')

    def test_failed_publications_are_not_counted(self):
        serial = '[Shadow] reported FALLÓ {}\n'+self.log(1)
        result = module.analyze(serial, [self.row('lectura',1)], 'vigilante-123456', 's')
        self.assertTrue(result['cruce_completo'])
