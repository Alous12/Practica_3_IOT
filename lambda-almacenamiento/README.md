# Lambda `vigilante-almacenamiento`: procesamiento y almacenamiento (RF10–RF12)

Valida, enriquece y guarda en DynamoDB las lecturas y los eventos del objeto inteligente. **No decide nada ni toca el Shadow**: la lógica de negocio está en [`vigilante-logica`](../lambda-logica/). Diseño completo en el [informe de la Práctica 4](../docs/INFORME_P4.md), §2.4.3 y §2.9.3.

| Archivo | Qué es | Dónde se usa en AWS |
|---|---|---|
| [`lambda_function.py`](lambda_function.py) | Código de la función (`Handler: lambda_function.lambda_handler`, Python 3.13) | Lambda → `vigilante-almacenamiento` → pestaña *Code* |
| [`../aws/almacenamiento-role-policy.json`](../aws/almacenamiento-role-policy.json) | Permiso mínimo: `dynamodb:PutItem` sobre `vigilante_historico` | IAM → rol de `vigilante-almacenamiento` |
| [`events/`](events/) | Mensajes de ejemplo de las reglas | Lambda → pestaña *Test* |
| [`tests/test_storage.py`](tests/test_storage.py) | Pruebas sin acceso a AWS | Local y GitHub Actions |

## Cuándo se ejecuta

| Regla de AWS IoT | Tópico | Mensaje que recibe |
|---|---|---|
| [`vigilante_lecturas`](../aws/iot-rules/vigilante_lecturas.sql) | `$aws/things/+/shadow/update/accepted` | `tipo: "lectura"`, `thingName`, `ts` (ms) y `reported` |
| [`vigilante_eventos`](../aws/iot-rules/vigilante_eventos.sql) | `$aws/things/+/shadow/update/documents` | `tipo: "cambio"`, `thingName`, `ts` (s), `anterior` y `actual`; solo si cambió `puerta`, `modo` o `alarma`, o si subió `detecciones` o `cortes`, o cambió `laser` |

## Qué hace

1. **Valida** el `thingName` (`vigilante-` + 6 dígitos), el `ts` y el tipo y rango de cada atributo conocido (`puerta` ∈ {abierta, cerrada}, `alarma` ∈ {encendida, apagada}, `modo`, `origen`, `max_detecciones` 1–20, `ventana_min` 1–120, …). Si algo no cuadra, registra `descartado` con el motivo y **no escribe nada**.
2. **Enriquece** cada registro con `tipo`, `fecha` ISO UTC, `epoch`, la clave `tipo_ts = <tipo>#<fecha>` y `expira = epoch + TTL_DAYS · 86 400`.
3. **Guarda** con `PutItem` en `vigilante_historico`: una fila `lectura#…` por lectura, y por cada cambio una fila `puerta#…`, `modo#…` o `alarma#…` (con el valor `anterior` y el `origen`) más una `deteccion#…` si subió el contador.

| Evento de prueba | Resultado |
|---|---|
| [`01_lectura.json`](events/01_lectura.json) | `guardados: 1`, clave `lectura#2026-11-20T10:15:42.318Z` |
| [`02_cambio_alarma.json`](events/02_cambio_alarma.json) | `guardados: 2`, claves `alarma#2026-11-20T10:15:42Z` y `deteccion#2026-11-20T10:15:42Z` |
| [`03_lectura_invalida.json`](events/03_lectura_invalida.json) | `descartado: true`, motivo `puerta inválido: 'rota'` |

## Configuración en AWS

| Dato | Valor |
|---|---|
| Nombre | `vigilante-almacenamiento` (Python 3.13), handler `lambda_function.lambda_handler`, tiempo de espera 10 s |
| Disparadores | Reglas `vigilante_lecturas` y `vigilante_eventos` (la consola agrega el permiso de invocación al crear cada acción) |
| Variables de entorno | Opcionales: `HISTORY_TABLE` (`vigilante_historico`), `THING_PREFIX` (`vigilante-`), `TTL_DAYS` (30) |
| Tabla | [`vigilante_historico`](../aws/dynamodb-historico.json) con TTL activado en `expira` ([`dynamodb-historico-ttl.json`](../aws/dynamodb-historico-ttl.json)) |

Solo usa la biblioteca estándar y `boto3`, que ya viene en Lambda: se pega `lambda_function.py` en el editor de la consola y se pulsa **Deploy**.

## Pruebas

```bash
python -m pytest -v lambda-almacenamiento/tests    # desde la raíz del repositorio
```

Reemplazan el cliente de DynamoDB por un doble: no necesitan cuenta de AWS ni credenciales, solo `boto3` y `pytest`.

## Barrera láser (Proyecto Final)

Las lecturas aceptan también `laser` (`encendido`/`apagado`), `barrera`
(`libre`/`cortada`/`inactiva`), `cortes` (entero 0–10 000 000) y
`ultimo_corte` (epoch UTC 0–4 102 444 800). Son opcionales para conservar
compatibilidad con el firmware anterior. Booleanos y decimales no son contadores.

Un cambio de `laser` crea `laser#<fecha>` con `anterior` y `origen`.
Un incremento de `cortes` crea `corte#<fecha>` con el contador, el estado disponible
de modo/puerta/alarma y `bloqueo`: verdadero únicamente al pasar a bloqueo
en ese documento. Un corte mientras ya estaba en bloqueo lleva `bloqueo: false`.
Un reinicio del contador, un latido y el primer contador sin anterior no crean cortes.
Un atributo conocido inválido descarta todo el mensaje antes de cualquier escritura.

Los eventos usan la clave de la guía, con resolución de segundos. Dos eventos del
mismo tipo y Thing en el mismo segundo comparten clave y `PutItem` puede sobrescribirlos.
Asimismo, el Shadow conserva estados: varios cortes acumulados sin red pueden llegar
como un único incremento. Esta implementación no garantiza un registro por cada corte
offline; la integridad debe medirse por contador y sesión, no inferirse del total de filas.

Los ejemplos `04_corte_bloqueo.json`, `05_corte_manual.json`, `06_laser_apagado.json`
y `07_barrera_invalida.json` permiten probar el código en Lambda. Para uso real,
Alejandro debe desplegar la Lambda y comprobar la regla `vigilante_eventos` según
la guía; estos cambios locales no modifican la cuenta AWS ni los permisos.
