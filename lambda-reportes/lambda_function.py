"""Lambda vigilante-reportes: acceso de solo lectura al histórico (RF18).

La invoca el dashboard de reportes/ (RF17) por su Function URL con un GET:

    ?thing=vigilante-482917&desde=2026-12-01&hasta=2026-12-07&tipo=deteccion,corte

- thing: obligatorio, "vigilante-" + 6 dígitos.
- desde / hasta: UTC, "AAAA-MM-DD" o "AAAA-MM-DDTHH:MM[:SS]". Una fecha sola en "hasta"
  incluye todo ese día. Por omisión: las últimas 24 h. Rango máximo: MAX_DAYS días.
- tipo: lista separada por comas de TYPES; por omisión, todos.

Por cada tipo hace UN Query (nunca Scan) sobre vigilante_historico:
    thingName = :t AND tipo_ts BETWEEN '<tipo>#<desde>' AND '<tipo>#<hasta>~'
del más nuevo al más viejo, siguiendo LastEvaluatedKey hasta MAX_ITEMS registros por tipo.
Si se llega al tope se devuelven los más recientes y truncado[tipo] = true.
Además devuelve la última lectura del Thing (begins_with 'lectura#', Limit 1) para saber si
el dispositivo está fuera de línea aunque el rango elegido sea viejo.

Permisos IAM mínimos: solo dynamodb:Query sobre vigilante_historico. La función no escribe
en ningún lado y el navegador nunca ve claves de AWS. El CORS lo pone la Function URL.
"""
import json
import logging
import os
import re
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import boto3
from boto3.dynamodb.types import TypeDeserializer

TABLE = os.environ.get("HISTORY_TABLE", "vigilante_historico")
THING_PREFIX = os.environ.get("THING_PREFIX", "vigilante-")
MAX_DAYS = int(os.environ.get("MAX_DAYS", "31"))
MAX_ITEMS = int(os.environ.get("MAX_ITEMS", "5000"))

# Tipos que guarda vigilante-almacenamiento, en el mismo orden que su tipo_ts.
TYPES = ("lectura", "deteccion", "puerta", "modo", "alarma", "laser", "corte")
# Claves internas de la tabla que el dashboard no necesita.
HIDDEN = ("thingName", "tipo_ts", "expira")
# Cierra el rango: '~' (0x7E) es mayor que 'Z', '.', '#' y los dígitos, así que
# "corte#2026-12-05T10:00:00Z#0000012" y "lectura#...T10:00:00.123Z" quedan dentro.
UPPER = "~"

logger = logging.getLogger()
logger.setLevel(logging.INFO)
dynamodb = boto3.client("dynamodb")
deserializer = TypeDeserializer()


class BadRequest(ValueError):
    """Parámetro inválido: se responde 400 sin consultar DynamoDB."""


def iso(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%S")


def parse_moment(text, name, end_of_day=False):
    if not isinstance(text, str):
        raise BadRequest("{} inválido".format(name))
    for pattern in ("%Y-%m-%d", "%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"):
        try:
            moment = datetime.strptime(text.strip().rstrip("Z"), pattern)
        except ValueError:
            continue
        if pattern == "%Y-%m-%d" and end_of_day:
            moment += timedelta(days=1, seconds=-1)
        return moment.replace(tzinfo=timezone.utc)
    raise BadRequest("{} inválido: use AAAA-MM-DD o AAAA-MM-DDTHH:MM:SS (UTC)".format(name))


def parse_params(params, now):
    """Valida los parámetros del GET. now: datetime UTC (se inyecta para las pruebas)."""
    params = params or {}
    thing = params.get("thing")
    if not isinstance(thing, str) or not re.fullmatch(re.escape(THING_PREFIX) + r"\d{6}", thing):
        raise BadRequest("thing inválido: se espera {}<6 dígitos>".format(THING_PREFIX))

    until = parse_moment(params["hasta"], "hasta", end_of_day=True) if params.get("hasta") else now
    since = parse_moment(params["desde"], "desde") if params.get("desde") else until - timedelta(days=1)
    if since > until:
        raise BadRequest("desde es posterior a hasta")
    if until - since > timedelta(days=MAX_DAYS):
        raise BadRequest("el rango máximo es de {} días".format(MAX_DAYS))

    raw_types = params.get("tipo") or ",".join(TYPES)
    types = []
    for kind in raw_types.split(","):
        kind = kind.strip()
        if kind not in TYPES:
            raise BadRequest("tipo desconocido: {!r}; válidos: {}".format(kind, ", ".join(TYPES)))
        if kind not in types:
            types.append(kind)
    return {"thing": thing, "desde": since, "hasta": until, "tipos": types}


def plain(value):
    """Decimal de DynamoDB -> int o float para json.dumps."""
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, (list, set)):
        return [plain(item) for item in value]
    return value


def to_record(item):
    record = {key: plain(deserializer.deserialize(value)) for key, value in item.items()}
    for key in HIDDEN:
        record.pop(key, None)
    return record


def query_type(thing, kind, since, until):
    """Registros de un tipo en [since, until], del más viejo al más nuevo, y si se truncó."""
    kwargs = {
        "TableName": TABLE,
        "KeyConditionExpression": "thingName = :t AND tipo_ts BETWEEN :desde AND :hasta",
        "ExpressionAttributeValues": {
            ":t": {"S": thing},
            ":desde": {"S": "{}#{}".format(kind, iso(since))},
            ":hasta": {"S": "{}#{}{}".format(kind, iso(until), UPPER)},
        },
        "ScanIndexForward": False,  # los más nuevos primero: si hay que cortar, se pierden los viejos
    }
    items = []
    while True:
        kwargs["Limit"] = MAX_ITEMS - len(items)
        response = dynamodb.query(**kwargs)
        items.extend(response.get("Items", []))
        last_key = response.get("LastEvaluatedKey")
        if not last_key or len(items) >= MAX_ITEMS:
            break
        kwargs["ExclusiveStartKey"] = last_key
    truncated = len(items) >= MAX_ITEMS and bool(last_key)
    return [to_record(item) for item in reversed(items[:MAX_ITEMS])], truncated


def last_reading(thing):
    response = dynamodb.query(
        TableName=TABLE,
        KeyConditionExpression="thingName = :t AND begins_with(tipo_ts, :tipo)",
        ExpressionAttributeValues={":t": {"S": thing}, ":tipo": {"S": "lectura#"}},
        ScanIndexForward=False,
        Limit=1,
    )
    items = response.get("Items", [])
    return to_record(items[0]) if items else None


def build_report(params, now):
    query = parse_params(params, now)
    report = {
        "thing": query["thing"],
        "desde": iso(query["desde"]) + "Z",
        "hasta": iso(query["hasta"]) + "Z",
        "generado": iso(now) + "Z",
        "tipos": query["tipos"],
        "registros": {},
        "truncado": {},
    }
    for kind in query["tipos"]:
        records, truncated = query_type(query["thing"], kind, query["desde"], query["hasta"])
        report["registros"][kind] = records
        report["truncado"][kind] = truncated
    report["ultima_lectura"] = last_reading(query["thing"])
    return report


def response(status, body):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store"},
        "body": json.dumps(body, ensure_ascii=False),
    }


def log(event, **fields):
    logger.info(json.dumps({"evento": event, **fields}, ensure_ascii=False, default=str))


def lambda_handler(event, context):
    started = time.monotonic()
    event = event if isinstance(event, dict) else {}
    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    if method != "GET":
        return response(405, {"error": "solo se acepta GET"})
    params = event.get("queryStringParameters")
    try:
        report = build_report(params, datetime.now(timezone.utc))
    except BadRequest as error:
        log("rechazado", motivo=str(error), parametros=params)
        return response(400, {"error": str(error)})
    log("consulta", thing=report["thing"], desde=report["desde"], hasta=report["hasta"],
        registros={kind: len(items) for kind, items in report["registros"].items()},
        truncado=[kind for kind, flag in report["truncado"].items() if flag],
        latencia_ms=round((time.monotonic() - started) * 1000))
    return response(200, report)
