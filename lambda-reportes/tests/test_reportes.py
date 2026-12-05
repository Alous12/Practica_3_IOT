"""Pruebas de vigilante-reportes (RF18) sin acceso a AWS.

Los ítems de la tabla se generan con el código real de vigilante-almacenamiento
(reading_records / event_records + TypeSerializer), así que si cambia el formato de
tipo_ts las pruebas lo detectan. El doble de DynamoDB evalúa la consulta como la tabla:
mismo thingName, BETWEEN (incluye extremos) o begins_with sobre tipo_ts, orden por
ScanIndexForward, Limit y paginación con LastEvaluatedKey. Además falla si la Lambda
intenta cualquier operación que no sea query (solo lectura).
"""
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest
from boto3.dynamodb.types import TypeSerializer

ROOT = Path(__file__).resolve().parents[2]
THING = "vigilante-482917"
OTHER = "vigilante-654321"
NOW = datetime(2026, 12, 5, 15, 0, 0, tzinfo=timezone.utc)
EPOCH = int(datetime(2026, 12, 5, 10, 15, 42, tzinfo=timezone.utc).timestamp())


def load(name, path):
    with patch("boto3.client"):
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


storage = load("storage_rf18", ROOT / "lambda-almacenamiento" / "lambda_function.py")
serializer = TypeSerializer()


class FakeDynamoDB:
    """Tabla vigilante_historico en memoria. Solo implementa query."""

    def __init__(self, items=(), page_size=None):
        self.items = [{k: serializer.serialize(v) for k, v in item.items()} for item in items]
        self.page_size = page_size
        self.queries = []

    def query(self, **kwargs):
        self.queries.append(kwargs)
        assert kwargs["TableName"] == "vigilante_historico"
        values = {name: value["S"] for name, value in kwargs["ExpressionAttributeValues"].items()}
        condition = kwargs["KeyConditionExpression"]
        if condition == "thingName = :t AND tipo_ts BETWEEN :desde AND :hasta":
            match = lambda key: values[":desde"] <= key <= values[":hasta"]  # noqa: E731
        elif condition == "thingName = :t AND begins_with(tipo_ts, :tipo)":
            match = lambda key: key.startswith(values[":tipo"])  # noqa: E731
        else:
            raise AssertionError("consulta inesperada: " + condition)
        found = sorted((item for item in self.items
                        if item["thingName"]["S"] == values[":t"] and match(item["tipo_ts"]["S"])),
                       key=lambda item: item["tipo_ts"]["S"],
                       reverse=not kwargs.get("ScanIndexForward", True))
        start = kwargs.get("ExclusiveStartKey", {}).get("pos", {}).get("N", 0)
        start = int(start)
        size = min(kwargs.get("Limit", len(found)), self.page_size or len(found))
        page = found[start:start + size]
        response = {"Items": page, "Count": len(page)}
        if start + size < len(found):
            response["LastEvaluatedKey"] = {"pos": {"N": str(start + size)}}
        return response

    def __getattr__(self, name):
        raise AssertionError("vigilante-reportes no puede llamar a dynamodb." + name)


@pytest.fixture
def reports():
    module = load("vigilante_reportes", ROOT / "lambda-reportes" / "lambda_function.py")
    module.dynamodb = FakeDynamoDB()
    return module


def reading(epoch, thing=THING, **reported):
    state = {"movimiento": False, "detecciones": 3, "puerta": "cerrada", "modo": "manual",
             "rssi": -61, "uptime_s": 3600, "laser": "encendido", "barrera": "libre",
             "cortes": 0, "ultimo_corte": 0}
    state.update(reported)
    return storage.reading_records({"tipo": "lectura", "thingName": thing,
                                    "ts": epoch * 1000 + 250, "reported": state})


def change(epoch, before, after, thing=THING):
    base = {"movimiento": False, "detecciones": 3, "puerta": "cerrada", "modo": "manual",
            "alarma": "apagada", "laser": "encendido", "cortes": 0}
    return storage.event_records({"tipo": "cambio", "thingName": thing, "ts": epoch,
                                  "anterior": {**base, **before}, "actual": {**base, **after}})


def get(module, **params):
    event = {"version": "2.0", "requestContext": {"http": {"method": "GET"}},
             "queryStringParameters": params}
    with patch.object(module, "datetime") as fake_datetime:
        fake_datetime.now.return_value = NOW
        fake_datetime.strptime = datetime.strptime
        result = module.lambda_handler(event, None)
    return result["statusCode"], json.loads(result["body"])


# --- parámetros ---------------------------------------------------------------------------

@pytest.mark.parametrize("params, message", [
    ({}, "thing inválido"),
    ({"thing": "vigilante-12"}, "thing inválido"),
    ({"thing": "otro-482917"}, "thing inválido"),
    ({"thing": THING, "desde": "05/12/2026"}, "desde inválido"),
    ({"thing": THING, "hasta": "2026-13-01"}, "hasta inválido"),
    ({"thing": THING, "desde": "2026-12-06", "hasta": "2026-12-05"}, "posterior"),
    ({"thing": THING, "desde": "2026-10-01", "hasta": "2026-12-05"}, "rango máximo"),
    ({"thing": THING, "tipo": "lectura,borrar"}, "tipo desconocido"),
])
def test_parametros_invalidos_dan_400_sin_consultar(reports, params, message):
    status, body = get(reports, **params)
    assert status == 400 and message in body["error"]
    assert reports.dynamodb.queries == []


def test_solo_acepta_get(reports):
    event = {"requestContext": {"http": {"method": "POST"}}, "queryStringParameters": {"thing": THING}}
    assert reports.lambda_handler(event, None)["statusCode"] == 405
    assert reports.dynamodb.queries == []


def test_por_omision_ultimas_24_horas_y_todos_los_tipos(reports):
    status, body = get(reports, thing=THING)
    assert status == 200
    assert body["desde"] == "2026-12-04T15:00:00Z" and body["hasta"] == "2026-12-05T15:00:00Z"
    assert body["tipos"] == list(reports.TYPES)
    # Un Query por tipo + el de la última lectura; nunca Scan.
    assert len(reports.dynamodb.queries) == len(reports.TYPES) + 1


def test_una_fecha_en_hasta_incluye_todo_el_dia(reports):
    reports.dynamodb = FakeDynamoDB(reading(int(datetime(2026, 12, 5, 23, 59, 59,
                                                         tzinfo=timezone.utc).timestamp())))
    status, body = get(reports, thing=THING, desde="2026-12-05", hasta="2026-12-05", tipo="lectura")
    assert status == 200 and body["hasta"] == "2026-12-05T23:59:59Z"
    assert len(body["registros"]["lectura"]) == 1


def test_acepta_hora_con_y_sin_segundos(reports):
    status, body = get(reports, thing=THING, desde="2026-12-05T08:30", hasta="2026-12-05T09:00:15Z")
    assert status == 200
    assert body["desde"] == "2026-12-05T08:30:00Z" and body["hasta"] == "2026-12-05T09:00:15Z"


# --- consultas ----------------------------------------------------------------------------

def test_filtra_por_thing_tipo_y_rango(reports):
    items = (reading(EPOCH) + reading(EPOCH - 2 * 86400)          # una dentro, una fuera
             + reading(EPOCH, thing=OTHER)                         # otro objeto
             + change(EPOCH + 5, {"puerta": "cerrada"}, {"puerta": "abierta", "origen": "voz"})
             + change(EPOCH + 9, {"detecciones": 3}, {"detecciones": 4, "modo": "automatico"}))
    reports.dynamodb = FakeDynamoDB(items)
    status, body = get(reports, thing=THING, desde="2026-12-05", hasta="2026-12-05")
    assert status == 200
    registros = body["registros"]
    assert len(registros["lectura"]) == 1
    assert registros["puerta"] == [{"tipo": "puerta", "fecha": "2026-12-05T10:15:47Z",
                                    "epoch": EPOCH + 5, "puerta": "abierta",
                                    "anterior": "cerrada", "origen": "voz"}]
    assert registros["deteccion"][0]["detecciones"] == 4
    assert registros["modo"][0]["modo"] == "automatico"
    assert registros["corte"] == [] and registros["laser"] == []


def test_registros_sin_claves_internas_y_con_numeros_json(reports):
    reports.dynamodb = FakeDynamoDB(reading(EPOCH))
    _, body = get(reports, thing=THING, desde="2026-12-05", tipo="lectura")
    record = body["registros"]["lectura"][0]
    for hidden in ("thingName", "tipo_ts", "expira"):
        assert hidden not in record
    assert record["fecha"] == "2026-12-05T10:15:42.250Z"
    assert record["rssi"] == -61 and isinstance(record["rssi"], int)
    assert record["epoch"] == EPOCH


def test_corte_y_laser_de_la_barrera(reports):
    items = (change(EPOCH, {"cortes": 0, "modo": "automatico"},
                    {"cortes": 1, "modo": "bloqueo", "alarma": "encendida", "puerta": "cerrada",
                     "origen": "edge"})
             + change(EPOCH + 60, {"laser": "encendido"}, {"laser": "apagado", "origen": "voz"}))
    reports.dynamodb = FakeDynamoDB(items)
    _, body = get(reports, thing=THING, desde="2026-12-05", tipo="corte,laser")
    assert body["tipos"] == ["corte", "laser"]
    corte = body["registros"]["corte"][0]
    assert corte["cortes"] == 1 and corte["bloqueo"] is True and corte["modo"] == "bloqueo"
    assert body["registros"]["laser"][0]["laser"] == "apagado"
    assert body["registros"]["laser"][0]["origen"] == "voz"


def test_corte_con_numero_en_la_clave_sigue_dentro_del_rango(reports):
    """Corrección de Luciana: tipo_ts = corte#<fecha>#<número>. El '~' final lo incluye."""
    items = []
    for number in (1, 2):
        record = change(EPOCH, {"cortes": number - 1}, {"cortes": number})[0]
        record["tipo_ts"] += "#{:07d}".format(number)
        items.append(record)
    reports.dynamodb = FakeDynamoDB(items)
    _, body = get(reports, thing=THING, desde="2026-12-05T10:15:42", hasta="2026-12-05T10:15:42",
                  tipo="corte")
    assert [r["cortes"] for r in body["registros"]["corte"]] == [1, 2]


def test_orden_cronologico_y_paginacion(reports):
    items = []
    for i in range(25):
        items += change(EPOCH + i * 60, {"detecciones": i}, {"detecciones": i + 1})
    reports.dynamodb = FakeDynamoDB(items, page_size=4)
    _, body = get(reports, thing=THING, desde="2026-12-05", tipo="deteccion")
    detecciones = [r["detecciones"] for r in body["registros"]["deteccion"]]
    assert detecciones == list(range(1, 26))
    assert body["truncado"]["deteccion"] is False
    # 25 ítems en páginas de 4 = 7 consultas siguiendo LastEvaluatedKey (+1 de la última lectura).
    pages = [q for q in reports.dynamodb.queries if "BETWEEN" in q["KeyConditionExpression"]]
    assert len(pages) == 7
    assert all(q["ScanIndexForward"] is False for q in pages)


def test_tope_de_registros_conserva_los_mas_recientes(reports):
    reports.MAX_ITEMS = 10
    items = []
    for i in range(30):
        items += change(EPOCH + i * 60, {"detecciones": i}, {"detecciones": i + 1})
    reports.dynamodb = FakeDynamoDB(items, page_size=4)
    _, body = get(reports, thing=THING, desde="2026-12-05", tipo="deteccion")
    assert [r["detecciones"] for r in body["registros"]["deteccion"]] == list(range(21, 31))
    assert body["truncado"]["deteccion"] is True


def test_ultima_lectura_aunque_el_rango_sea_viejo(reports):
    reports.dynamodb = FakeDynamoDB(reading(EPOCH - 600, uptime_s=100)
                                    + reading(EPOCH, uptime_s=700)
                                    + reading(EPOCH + 60, thing=OTHER))
    _, body = get(reports, thing=THING, desde="2026-12-01", hasta="2026-12-01", tipo="deteccion")
    assert body["registros"]["deteccion"] == []
    assert body["ultima_lectura"]["epoch"] == EPOCH
    assert body["ultima_lectura"]["uptime_s"] == 700


def test_sin_datos_devuelve_listas_vacias(reports):
    status, body = get(reports, thing=THING)
    assert status == 200 and body["ultima_lectura"] is None
    assert all(records == [] for records in body["registros"].values())


def test_respuesta_json_sin_cache(reports):
    event = {"requestContext": {"http": {"method": "GET"}}, "queryStringParameters": {"thing": THING}}
    result = reports.lambda_handler(event, None)
    assert result["headers"]["Content-Type"].startswith("application/json")
    assert result["headers"]["Cache-Control"] == "no-store"
    # El CORS lo pone la Function URL; la función no abre el origen a '*'.
    assert "Access-Control-Allow-Origin" not in result["headers"]


def test_eventos_de_ejemplo(reports):
    for path in sorted((ROOT / "lambda-reportes" / "events").glob("*.json")):
        event = json.loads(path.read_text(encoding="utf-8"))
        result = reports.lambda_handler(event, None)
        expected = 400 if "invalido" in path.name else 200
        assert result["statusCode"] == expected, path.name


def test_politica_solo_query():
    policy = json.loads((ROOT / "lambda-reportes" / "politica-rol.json").read_text(encoding="utf-8"))
    actions = []
    for statement in policy["Statement"]:
        value = statement["Action"]
        actions += value if isinstance(value, list) else [value]
    data_actions = [a for a in actions if a.startswith("dynamodb:")]
    assert data_actions == ["dynamodb:Query"]
    assert all(not a.startswith(("dynamodb:Put", "dynamodb:Delete", "dynamodb:Update", "iot:"))
               for a in actions)
