"""Pruebas sin AWS: reemplazan el cliente DynamoDB, no la logica de validacion."""
import copy
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

with patch("boto3.client") as client:
    spec = importlib.util.spec_from_file_location(
        "storage_p4", Path(__file__).resolve().parents[1] / "lambda_function.py"
    )
    storage = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(storage)


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        self.client = patch.object(storage, "dynamodb", self.db)
        self.client.start()
        self.addCleanup(self.client.stop)
        self.state = {"movimiento": True, "detecciones": 4,
                      "puerta": "cerrada", "modo": "automatico", "origen": "edge"}
        self.reading = {"tipo": "lectura", "thingName": "vigilante-123456",
                        "ts": 1795169742123, "reported": self.state}

    def test_valid_reading_keys_ttl_and_typed_data(self):
        result = storage.lambda_handler(self.reading, None)
        self.assertEqual(result["guardados"], 1)
        item = self.db.put_item.call_args.kwargs["Item"]
        self.assertEqual(item["tipo_ts"], {"S": "lectura#2026-11-20T10:15:42.123Z"})
        self.assertEqual(item["expira"], {"N": str(1795169742 + 30 * 86400)})
        self.assertEqual(item["movimiento"], {"BOOL": True})
        self.assertEqual(self.db.put_item.call_args.kwargs["TableName"], "vigilante_historico")

    def test_invalid_values_never_write(self):
        for key, value in (("puerta", "rota"), ("detecciones", True),
                           ("max_detecciones", 21), ("ventana_min", 0),
                           ("modo", "otro"), ("origen", "desconocido")):
            with self.subTest(key=key):
                event = copy.deepcopy(self.reading)
                event["reported"][key] = value
                self.assertTrue(storage.lambda_handler(event, None)["descartado"])
        self.db.put_item.assert_not_called()

    def test_retry_keeps_key_and_timestamp_when_arrival_changes(self):
        first = copy.deepcopy(self.reading)
        first["reported"].update(seq=142, publicado_ms=first["ts"])
        retry = copy.deepcopy(first)
        retry["ts"] += 103_000
        self.assertEqual(storage.reading_records(first), storage.reading_records(retry))
        self.assertTrue(storage.reading_records(first)[0]["tipo_ts"].endswith("#00000000000000000142"))

    def test_publication_timestamp_requires_valid_milliseconds_and_sequence(self):
        for value in (True, 1795169742, 0, "1795169742123", 4_102_444_800_001):
            event = copy.deepcopy(self.reading)
            event["reported"].update(seq=142, publicado_ms=value)
            self.assertTrue(storage.lambda_handler(event, None)["descartado"])
        event = copy.deepcopy(self.reading)
        event["reported"]["publicado_ms"] = event["ts"]
        self.assertTrue(storage.lambda_handler(event, None)["descartado"])
        self.db.put_item.assert_not_called()

    def test_missing_or_malformed_message(self):
        for event in (None, {}, {**self.reading, "thingName": "vigilante-X"},
                      {**self.reading, "ts": True}, {**self.reading, "reported": {}}):
            with self.subTest(event=event):
                self.assertTrue(storage.lambda_handler(event, None)["descartado"])
        self.db.put_item.assert_not_called()

    def test_changes_record_door_mode_and_detection(self):
        previous = {**self.state, "puerta": "abierta", "modo": "manual", "detecciones": 3}
        event = {"tipo": "cambio", "thingName": "vigilante-123456", "ts": 1795169742,
                 "anterior": previous, "actual": self.state}
        result = storage.lambda_handler(event, None)
        self.assertEqual(result["guardados"], 3)
        records = storage.event_records(event)
        self.assertEqual([r["tipo"] for r in records], ["puerta", "modo", "deteccion"])
        self.assertEqual(records[0]["origen"], "edge")
        self.assertEqual(records[0]["anterior"], "abierta")

    def test_heartbeat_and_restart_are_not_new_detections(self):
        event = {"tipo": "cambio", "thingName": "vigilante-123456", "ts": 1795169742,
                 "anterior": self.state, "actual": dict(self.state)}
        self.assertEqual(storage.lambda_handler(event, None)["guardados"], 0)
        event["actual"]["detecciones"] = 0
        self.assertEqual(storage.lambda_handler(event, None)["guardados"], 0)
        self.db.put_item.assert_not_called()

    def test_database_error_is_not_reported_as_success(self):
        self.db.put_item.side_effect = RuntimeError("DynamoDB no disponible")
        with self.assertRaises(RuntimeError):
            storage.lambda_handler(self.reading, None)

    def test_alarm_example_records_alarm_and_detection(self):
        event = {
            "tipo": "cambio", "thingName": "vigilante-123456", "ts": 1795169742,
            "anterior": {"movimiento": False, "detecciones": 4,
                         "puerta": "cerrada", "modo": "bloqueo", "alarma": "apagada"},
            "actual": {"movimiento": True, "detecciones": 5,
                       "puerta": "cerrada", "modo": "bloqueo", "alarma": "encendida",
                       "origen": "edge"},
        }
        result = storage.lambda_handler(event, None)
        self.assertEqual(result["claves"], ["alarma#2026-11-20T10:15:42Z",
                                          "deteccion#2026-11-20T10:15:42Z"])
        self.assertEqual(result["guardados"], 2)
        alarm = self.db.put_item.call_args_list[0].kwargs["Item"]
        self.assertEqual(alarm["alarma"], {"S": "encendida"})
        self.assertEqual(alarm["anterior"], {"S": "apagada"})
        self.assertEqual(alarm["origen"], {"S": "edge"})

    def test_alarm_turn_off_retains_each_origin(self):
        for origin in ("voz", "edge", "nube"):
            with self.subTest(origin=origin):
                self.db.reset_mock()
                event = {
                    "tipo": "cambio", "thingName": "vigilante-123456", "ts": 1795169742,
                    "anterior": {**self.state, "alarma": "encendida"},
                    "actual": {**self.state, "alarma": "apagada", "origen": origin},
                }
                result = storage.lambda_handler(event, None)
                self.assertEqual(result["guardados"], 1)
                item = self.db.put_item.call_args.kwargs["Item"]
                self.assertEqual(item["tipo"], {"S": "alarma"})
                self.assertEqual(item["alarma"], {"S": "apagada"})
                self.assertEqual(item["anterior"], {"S": "encendida"})
                self.assertEqual(item["origen"], {"S": origin})

    def test_invalid_alarm_is_discarded_without_writes(self):
        reading = {**self.reading, "reported": {**self.state, "alarma": "rota"}}
        event = {
            "tipo": "cambio", "thingName": "vigilante-123456", "ts": 1795169742,
            "anterior": {**self.state, "alarma": "apagada"},
            "actual": {**self.state, "alarma": "rota"},
        }
        for message in (reading, event):
            with self.subTest(tipo=message["tipo"]):
                result = storage.lambda_handler(message, None)
                self.assertTrue(result["descartado"])
                self.assertEqual(result["guardados"], 0)
                self.assertIn("alarma", result["motivo"])
        self.db.put_item.assert_not_called()

    def test_alarm_is_optional_for_older_firmware(self):
        result = storage.lambda_handler(self.reading, None)
        self.assertFalse(result["descartado"])
        self.assertEqual(result["guardados"], 1)
        self.assertNotIn("alarma", self.db.put_item.call_args.kwargs["Item"])

    def test_unchanged_alarm_does_not_create_event(self):
        state = {**self.state, "alarma": "encendida"}
        event = {
            "tipo": "cambio", "thingName": "vigilante-123456", "ts": 1795169742,
            "anterior": state, "actual": dict(state),
        }
        result = storage.lambda_handler(event, None)
        self.assertFalse(result["descartado"])
        self.assertEqual(result["guardados"], 0)
        self.db.put_item.assert_not_called()

    def test_reading_preserves_valid_alarm_state(self):
        for alarm in ("encendida", "apagada"):
            with self.subTest(alarma=alarm):
                message = {**self.reading, "reported": {**self.state, "alarma": alarm}}
                self.assertEqual(storage.lambda_handler(message, None)["guardados"], 1)
                self.assertEqual(self.db.put_item.call_args.kwargs["Item"]["alarma"], {"S": alarm})



    def laser_event(self, before, now):
        return {"tipo": "cambio", "thingName": "vigilante-123456", "ts": 1795169742,
                "anterior": {**self.state, **before}, "actual": {**self.state, **now}}

    def test_reading_preserves_all_laser_fields(self):
        fields = {"laser": "encendido", "barrera": "libre", "cortes": 2,
                  "ultimo_corte": 1795169740}
        result = storage.lambda_handler({**self.reading, "reported": {**self.state, **fields}}, None)
        self.assertEqual(result["guardados"], 1)
        item = self.db.put_item.call_args.kwargs["Item"]
        self.assertEqual(item["laser"], {"S": "encendido"})
        self.assertEqual(item["barrera"], {"S": "libre"})
        self.assertEqual(item["cortes"], {"N": "2"})
        self.assertEqual(item["ultimo_corte"], {"N": "1795169740"})

    def test_laser_changes_retain_previous_state_and_origin(self):
        for before, now in (("encendido", "apagado"), ("apagado", "encendido")):
            with self.subTest(laser=now):
                self.db.reset_mock()
                event = self.laser_event({"laser": before}, {"laser": now, "origen": "voz"})
                result = storage.lambda_handler(event, None)
                self.assertEqual(result["claves"], ["laser#2026-11-20T10:15:42Z"])
                item = self.db.put_item.call_args.kwargs["Item"]
                self.assertEqual(item["laser"], {"S": now})
                self.assertEqual(item["anterior"], {"S": before})
                self.assertEqual(item["origen"], {"S": "voz"})

    def test_new_cut_that_enters_lockdown(self):
        event = self.laser_event(
            {"cortes": 0, "modo": "automatico", "puerta": "abierta", "alarma": "apagada"},
            {"cortes": 1, "modo": "bloqueo", "puerta": "cerrada", "alarma": "encendida"})
        records = storage.event_records(event)
        self.assertEqual([r["tipo"] for r in records], ["puerta", "modo", "alarma", "corte"])
        self.assertEqual(records[-1]["cortes"], 1)
        self.assertIs(records[-1]["bloqueo"], True)
        result = storage.lambda_handler(event, None)
        self.assertEqual(result["guardados"], 4)
        item = self.db.put_item.call_args_list[-1].kwargs["Item"]
        self.assertEqual(item["bloqueo"], {"BOOL": True})
        for key, value in (("modo", "bloqueo"), ("puerta", "cerrada"), ("alarma", "encendida")):
            self.assertEqual(item[key], {"S": value})

    def test_cut_in_manual_and_already_locked_does_not_mark_new_lockdown(self):
        for mode in ("manual", "bloqueo"):
            with self.subTest(mode=mode):
                event = self.laser_event({"cortes": 2, "modo": mode}, {"cortes": 3, "modo": mode})
                record, = storage.event_records(event)
                self.assertEqual(record["tipo"], "corte")
                self.assertIs(record["bloqueo"], False)
                self.assertEqual(record["cortes"], 3)

    def test_cut_heartbeat_restart_and_first_value_are_not_events(self):
        for before, now in ((3, 3), (3, 0), (None, 1)):
            with self.subTest(before=before, now=now):
                event = self.laser_event({"cortes": before}, {"cortes": now})
                self.assertEqual(storage.lambda_handler(event, None)["guardados"], 0)
        self.db.put_item.assert_not_called()

    def test_invalid_laser_fields_discard_whole_message_before_writing(self):
        invalid = (("laser", "Encendido"), ("barrera", "rota"), ("cortes", -1),
                   ("cortes", True), ("cortes", 1.5), ("cortes", 10_000_001),
                   ("ultimo_corte", -1), ("ultimo_corte", True),
                   ("ultimo_corte", 4_102_444_801))
        for key, value in invalid:
            for kind in ("lectura", "cambio", "anterior_invalido"):
                with self.subTest(key=key, value=value, kind=kind):
                    if kind == "lectura":
                        message = {**self.reading, "reported": {**self.state, key: value}}
                    elif kind == "cambio":
                        message = self.laser_event({"puerta": "abierta"}, {key: value})
                    else:
                        message = self.laser_event({key: value}, {})
                    self.assertTrue(storage.lambda_handler(message, None)["descartado"])
        self.db.put_item.assert_not_called()

    def test_laser_fields_are_optional_for_previous_firmware(self):
        self.assertEqual(storage.lambda_handler(self.reading, None)["guardados"], 1)
        item = self.db.put_item.call_args.kwargs["Item"]
        for key in ("laser", "barrera", "cortes", "ultimo_corte"):
            self.assertNotIn(key, item)

    def test_laser_field_boundaries(self):
        for beam in ("libre", "cortada", "inactiva"):
            for count, epoch in ((0, 0), (10_000_000, 4_102_444_800)):
                fields = {"laser": "apagado", "barrera": beam,
                          "cortes": count, "ultimo_corte": epoch}
                result = storage.lambda_handler(
                    {**self.reading, "reported": {**self.state, **fields}}, None)
                self.assertFalse(result["descartado"])


    def test_two_cuts_in_same_second_have_distinct_keys(self):
        first = self.laser_event({"cortes": 0}, {"cortes": 1})
        second = self.laser_event({"cortes": 1}, {"cortes": 2})
        a, = storage.event_records(first)
        b, = storage.event_records(second)
        self.assertEqual(a["tipo_ts"], "corte#2026-11-20T10:15:42Z#0000001")
        self.assertEqual(b["tipo_ts"], "corte#2026-11-20T10:15:42Z#0000002")
        self.assertNotEqual(a["tipo_ts"], b["tipo_ts"])

    def test_aggregated_cuts_create_each_identifier_and_one_lockdown(self):
        event = self.laser_event({"cortes": 10, "modo": "automatico"},
                                 {"cortes": 12, "modo": "bloqueo", "seq": 8})
        cuts = [r for r in storage.event_records(event) if r["tipo"] == "corte"]
        self.assertEqual([r["cortes"] for r in cuts], [11, 12])
        self.assertEqual([r["bloqueo"] for r in cuts], [False, True])
        self.assertTrue(all(r["reconstruido"] and r["seq"] == 8 for r in cuts))

    def test_large_increment_does_not_silently_drop_first_cuts(self):
        event = self.laser_event({"cortes": 0}, {"cortes": 125})
        result = storage.lambda_handler(event, None)
        self.assertEqual(result["guardados"], 125)
        items = [call.kwargs["Item"] for call in self.db.put_item.call_args_list]
        self.assertEqual([int(i["cortes"]["N"]) for i in items], list(range(1, 126)))
        self.assertEqual(len({i["tipo_ts"]["S"] for i in items}), 125)
        self.assertTrue(result["claves_truncadas"])
        self.assertEqual(len(result["claves"]), 50)  # limite solo del resumen

    def test_delivery_retry_uses_same_keys_without_duplicate_rows(self):
        rows = {}
        def put(**args):
            item = args["Item"]
            rows[(item["thingName"]["S"], item["tipo_ts"]["S"])] = item
        self.db.put_item.side_effect = put
        event = self.laser_event({"cortes": 0}, {"cortes": 2})
        storage.lambda_handler(event, None)
        storage.lambda_handler(event, None)
        self.assertEqual(len(rows), 2)

    def test_two_readings_same_millisecond_use_seq_in_key(self):
        keys = []
        for seq in (1, 2):
            message = {**self.reading, "reported": {**self.state, "seq": seq}}
            result = storage.lambda_handler(message, None)
            keys.extend(result["claves"])
            self.assertEqual(self.db.put_item.call_args.kwargs["Item"]["seq"], {"N": str(seq)})
        self.assertNotEqual(keys[0], keys[1])
        self.assertTrue(keys[0].startswith("lectura#2026-11-20T10:15:42.123Z#"))
        # Un reintento del mismo evento conserva la clave.
        self.assertEqual(storage.lambda_handler(message, None)["claves"], [keys[-1]])

    def test_invalid_seq_never_writes(self):
        for seq in (-1, True, "2", 1.5, 18_446_744_073_709_551_616):
            message = {**self.reading, "reported": {**self.state, "seq": seq}}
            self.assertTrue(storage.lambda_handler(message, None)["descartado"])
        self.db.put_item.assert_not_called()

    def test_seq_uint64_max_is_preserved_exactly(self):
        seq = 18_446_744_073_709_551_615
        message = {**self.reading, "reported": {**self.state, "seq": seq}}
        record, = storage.reading_records(message)
        self.assertEqual(record["seq"], seq)
        self.assertTrue(record["tipo_ts"].endswith(str(seq)))

    def test_database_partial_failure_can_retry_all_cuts(self):
        event = self.laser_event({"cortes": 0}, {"cortes": 3})
        self.db.put_item.side_effect = [None, RuntimeError("timeout")]
        with self.assertRaises(RuntimeError):
            storage.lambda_handler(event, None)
        self.db.put_item.side_effect = None
        self.db.reset_mock()
        self.assertEqual(storage.lambda_handler(event, None)["guardados"], 3)
        self.assertEqual(self.db.put_item.call_count, 3)


if __name__ == "__main__":
    unittest.main()
