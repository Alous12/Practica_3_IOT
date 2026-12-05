# Lambda `vigilante-reportes`: acceso de solo lectura a los datos (RF18)

Responsable: Rubén. Despliegue en la consola: Alejandro (dueño de la cuenta).

Es la única puerta del dashboard ([`reportes/`](../reportes/), RF17) hacia `vigilante_historico`. El navegador hace un `GET` a la **Function URL**; la función hace solo `Query` y devuelve JSON. El navegador nunca ve claves de AWS y la función no tiene ninguna operación de escritura.

| Archivo | Qué es | Dónde se usa en AWS |
|---|---|---|
| [`lambda_function.py`](lambda_function.py) | Código (`Handler: lambda_function.lambda_handler`, Python 3.13, solo `boto3`) | Lambda → `vigilante-reportes` → *Code* |
| [`politica-rol.json`](politica-rol.json) | Política en línea del rol: **solo** `dynamodb:Query` sobre `vigilante_historico` | IAM → rol de `vigilante-reportes` |
| [`events/`](events/) | Peticiones de ejemplo de la Function URL (día, barrera, inválida) | Lambda → *Test* |
| [`exportar_reportes.py`](exportar_reportes.py) | Plan B: mismas consultas con las credenciales locales, escribe un `.json` | Local |
| [`tests/test_reportes.py`](tests/test_reportes.py) | 23 pruebas con pytest, sin AWS | Local y CI |

## Petición

```
GET <FUNCTION_URL>/?thing=vigilante-482917&desde=2026-12-08&hasta=2026-12-08&tipo=deteccion,corte
```

| Parámetro | Obligatorio | Valor |
|---|---|---|
| `thing` | Sí | `vigilante-` + 6 dígitos |
| `desde` | No | UTC, `AAAA-MM-DD` o `AAAA-MM-DDTHH:MM[:SS]`. Por omisión, `hasta` − 24 h |
| `hasta` | No | Igual. Una fecha sola incluye el día completo (`…T23:59:59`). Por omisión, ahora |
| `tipo` | No | Lista con comas de `lectura`, `deteccion`, `puerta`, `modo`, `alarma`, `laser`, `corte`. Por omisión, todos |

Rango máximo: 31 días (`MAX_DAYS`). Parámetros inválidos → `400 {"error": "..."}` **sin consultar** DynamoDB. Otro método que no sea `GET` → `405`.

## Respuesta

```json
{
  "thing": "vigilante-482917",
  "desde": "2026-12-08T00:00:00Z", "hasta": "2026-12-08T23:59:59Z", "generado": "2026-12-08T15:00:03Z",
  "tipos": ["deteccion", "corte"],
  "registros": {
    "deteccion": [{"tipo": "deteccion", "fecha": "2026-12-08T10:15:42Z", "epoch": 1796724942,
                   "detecciones": 4, "puerta": "cerrada", "modo": "automatico"}],
    "corte": [{"tipo": "corte", "fecha": "2026-12-08T10:20:05Z", "epoch": 1796725205, "cortes": 1,
               "bloqueo": true, "modo": "bloqueo", "puerta": "cerrada", "alarma": "encendida"}]
  },
  "truncado": {"deteccion": false, "corte": false},
  "ultima_lectura": {"tipo": "lectura", "fecha": "2026-12-08T14:59:41.250Z", "epoch": 1796741981,
                     "rssi": -61, "uptime_s": 3600, "...": "..."}
}
```

Cada registro es el ítem tal como lo guardó `vigilante-almacenamiento`, sin `thingName`, `tipo_ts` ni `expira`, ordenado del más viejo al más nuevo. `ultima_lectura` es la última lectura del Thing **aunque esté fuera del rango**: el dashboard la usa para decir si el dispositivo está fuera de línea (más de 2 min sin lecturas).

## Consultas (nunca `Scan`)

Por cada tipo pedido, un `Query` sobre la clave primaria:

```
thingName = :t AND tipo_ts BETWEEN '<tipo>#<desde>' AND '<tipo>#<hasta>~'
ScanIndexForward = false   (los más nuevos primero)
```

- El `~` final (0x7E, mayor que `Z`, `.`, `#` y los dígitos) incluye los milisegundos de `lectura#…​.123Z` y el número de corte de la corrección de Luciana (`corte#<fecha>#0000012`). `begins_with(tipo_ts, 'corte#2026-12')` sigue funcionando igual.
- Sigue `LastEvaluatedKey` hasta `MAX_ITEMS` (5000) registros por tipo. Si se llega al tope, se quedan **los más recientes** y `truncado[tipo] = true`; el dashboard lo avisa.
- Uno más para la última lectura: `begins_with(tipo_ts, 'lectura#')`, `ScanIndexForward = false`, `Limit = 1`.

Con un latido cada 60 s hay ~1 440 lecturas por día, así que un rango de 3 días entra entero. Para rangos más largos conviene pedir `tipo` sin `lectura`.

## Configuración en AWS (Alejandro)

| Dato | Valor |
|---|---|
| Nombre | `vigilante-reportes`, Python 3.13, handler `lambda_function.lambda_handler` |
| Rol | Nuevo, con `AWSLambdaBasicExecutionRole` (logs) + [`politica-rol.json`](politica-rol.json) en línea. Si la cuenta no deja crear roles: `PowerUserRole`, justificando en el informe que el código solo hace `Query` |
| Tiempo de espera | 10 s · Memoria 256 MB |
| Variables de entorno | Ninguna obligatoria. Opcionales: `HISTORY_TABLE` (`vigilante_historico`), `MAX_DAYS` (31), `MAX_ITEMS` (5000) |
| Function URL | *Configuration → Function URL → Create*. Auth type `NONE` (los datos son de solo lectura y no exponen credenciales). CORS: ver abajo |
| Logs | `/aws/lambda/vigilante-reportes`: una línea JSON por petición (`consulta` con registros y `latencia_ms`, o `rechazado`) |

CORS de la Function URL (es la Function URL la que responde el `OPTIONS` y pone las cabeceras; el código no abre el origen a `*`):

| Campo | Valor |
|---|---|
| Allow origin | El origen donde se abre el dashboard, p. ej. `http://localhost:8000` (ver [`reportes/README.md`](../reportes/README.md)) |
| Allow methods | `GET` |
| Allow headers | (vacío) |
| Max age | `300` |

La URL de la función **no se sube al repositorio**: se pega en el dashboard (campo *Function URL*), que la guarda en el navegador.

## Plan B: sin Function URL

Si la Function URL no se puede usar, el mismo código corre local con las credenciales de quien lo ejecuta (solo necesita `dynamodb:Query`):

```bash
pip install boto3
python lambda-reportes/exportar_reportes.py vigilante-482917 --desde 2026-12-08 --hasta 2026-12-08
python lambda-reportes/exportar_reportes.py vigilante-482917 --cada 30    # durante la demo
```

Escribe `reportes/datos.json` con el mismo formato que la respuesta; en el dashboard, botón **Abrir JSON**.

## Pruebas

```bash
cd lambda-reportes
python -m pip install boto3 pytest
python -m pytest -v
```

Los ítems de prueba se generan con el código real de `vigilante-almacenamiento` (`reading_records` / `event_records`), así que si cambia el formato de `tipo_ts` estas pruebas fallan. El doble de DynamoDB falla si la función llama a cualquier operación que no sea `query`. Cubren: parámetros inválidos (400 sin consultar), solo `GET`, rango por omisión, día completo, filtro por Thing/tipo/fecha, claves internas ocultas, `corte#` y `laser#`, número de corte en la clave, orden y paginación, tope con los más recientes, última lectura fuera del rango, eventos de ejemplo y política con solo `dynamodb:Query`.

## Actualidad de los datos

El dashboard vuelve a pedir los datos cada 30 s. Lo que se declara: **un dato es visible en el dashboard ≤ 60 s después de quedar en DynamoDB** (≤ 30 s de espera del dashboard + latencia de la consulta). Se mide 10 veces comparando la `fecha` del registro con la hora en que aparece en la pantalla (el dashboard muestra la hora de la última actualización).
