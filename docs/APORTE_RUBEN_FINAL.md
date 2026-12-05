# Proyecto Final: aporte de Rubén — barrera, Alexa y reportes

Fecha: 5 de diciembre de 2026. Alcance: receptor de la barrera (`BeamSensor`) y su prueba, los tres intents del láser en la skill, el acceso a los datos (RF18) y el dashboard (RF17). Este documento reúne las secciones de Rubén para integrarlas en `INFORME_FINAL.md`. Los informes de las prácticas 3 y 4 no se modifican.

Lo que todavía no se midió figura como **No verificado**. Se completa el martes 8 con el objeto físico.

## §2 Análisis y diseño

### Receptor de la barrera (`BeamSensor`)

`BeamSensor` lee la salida digital (DO) del módulo LDR + LM393 en el GPIO 34. Usa el `LaserEmitter` (de Alejandro) solo para saber si el láser está encendido y desde cuándo.

| Paso | Regla | Constante (`config.h`) |
|---|---|---|
| 1 | Con el láser apagado: `barrera = inactiva`, no lee la LDR ni cuenta cortes | — |
| 2 | Después de encender el láser, ignora la LDR mientras se estabiliza | `BEAM_SETTLE_MS = 200` |
| 3 | Un nivel nuevo se acepta solo si se mantiene estable (filtro) | `BEAM_DEBOUNCE_MS = 30` |
| 4 | Solo el paso `libre → cortada` es un corte: suma `cortes`, sella `ultimo_corte` (0 si NTP no tiene hora) y activa `cutStarted()` durante un ciclo | `BEAM_RECEIVED_LEVEL = LOW` |
| 5 | Armar la barrera con el haz ya tapado (`inactiva → cortada`) se reporta, pero no cuenta | — |

Todas las comparaciones de tiempo son restas sin signo, así que siguen funcionando cuando `millis()` se desborda a los 49 días. `LaserTripRule` (de Luciana) consume `cutStarted()` para decidir el bloqueo.

### Registros `corte#` y `laser#` y la regla `vigilante_eventos`

La regla [`vigilante_eventos`](../aws/iot-rules/vigilante_eventos.sql) envía a `vigilante-almacenamiento` cada cambio del Shadow, con el estado anterior y el actual. Para la barrera agrega dos condiciones:

- `current.state.reported.laser <> previous.state.reported.laser`: genera un registro `laser#<fecha>` con `laser`, `anterior` y `origen`.
- `current.state.reported.cortes > previous.state.reported.cortes`: genera un registro `corte#<fecha>` con `cortes`, `bloqueo` (si ese corte pasó el objeto a bloqueo), `modo`, `puerta` y `alarma`.

Se usa `>` y no `<>`: al reiniciar el ESP32, `cortes` vuelve a 0, y eso no es un corte. Con la corrección de Luciana la clave queda `corte#<fecha>#<número>`: dos cortes en el mismo segundo no se pisan.

### Intents del láser (Alexa)

El modelo `es-US` pasa a tener 23 intents. Los 3 nuevos siguen el patrón de los demás comandos: escriben `desired` con `origen: voz`, esperan la confirmación en `reported` (3 s) y registran el comando en CloudWatch.

| Intent | Frases de ejemplo | Qué hace |
|---|---|---|
| `EncenderLaserIntent` | "enciende el láser", "arma la barrera" | `desired.laser = encendido`. Si ya estaba encendido, solo lo informa |
| `ApagarLaserIntent` | "apaga el láser", "desarma la barrera" | `desired.laser = apagado` |
| `EstadoBarreraIntent` | "cómo está la barrera", "está cortado el láser" | Lee `reported`: libre, cortada o inactiva; cuántos cortes hubo y hace cuánto fue el último. En modo manual aclara que un corte solo se registra |

### Diseño de los reportes

```mermaid
flowchart LR
    D[Dashboard<br>reportes/index.html] -- "GET ?thing&desde&hasta&tipo<br>(cada 30 s)" --> U[Function URL<br>CORS: origen del dashboard]
    U --> L[Lambda vigilante-reportes<br>solo dynamodb:Query]
    L -- "Query thingName + tipo_ts BETWEEN" --> T[(vigilante_historico)]
    L -- JSON --> D
    E[exportar_reportes.py<br>plan B] -- mismas consultas --> T
    E -- datos.json --> D
```

- **Una consulta por tipo de registro**, nunca un `Scan`: `thingName = :t AND tipo_ts BETWEEN '<tipo>#<desde>' AND '<tipo>#<hasta>~'`. El `~` final incluye los milisegundos de las lecturas y el número de corte. La consulta pagina con `LastEvaluatedKey` hasta 5000 registros por tipo; si llega al tope, conserva los más recientes y el dashboard lo avisa.
- **Una consulta más** trae la última lectura del Thing (`begins_with 'lectura#'`, `Limit 1`), aunque esté fuera del rango. Sirve para decir si el objeto está fuera de línea.
- **Las cinco pantallas y la decisión que apoya cada indicador** están en [`reportes/README.md`](../reportes/README.md#pantallas-e-indicadores):
  - Actividad.
  - Puerta y alarma.
  - Bloqueos y umbral.
  - Barrera láser.
  - Dispositivo.

## §3 Implementación

### Herramienta elegida para los reportes

| Opción | Por qué no / por qué sí |
|---|---|
| Amazon QuickSight | Necesita su propia suscripción y permisos sobre la cuenta. Con los créditos del curso no se puede asumir, y no lee DynamoDB sin un paso intermedio (Athena/S3) |
| Grafana (Cloud o Managed) | Hay que instalar o pagar un servicio aparte y darle credenciales de AWS. Es más infraestructura que datos |
| **Página estática + Lambda con Function URL** | **Elegida.** Una sola función de solo lectura y un archivo HTML sin dependencias. Las consultas son las mismas `Query` del modelo de datos, y el costo es de fracciones de centavo. Plan B sin cambiar nada: el mismo código corre local y escribe un JSON |

### Acceso a los datos y permisos

- El navegador solo conoce la **Function URL**, nunca claves de AWS. La URL no se sube al repositorio: se pega en la página y queda guardada en el navegador.
- La función solo tiene **`dynamodb:Query` sobre `vigilante_historico`** ([`politica-rol.json`](../lambda-reportes/politica-rol.json)), más `AWSLambdaBasicExecutionRole` para los logs. No escribe en ningún lado. Las pruebas fallan si llama a otra operación de DynamoDB o si la política incluye una acción de escritura.
- **CORS** configurado en la Function URL: solo el origen del dashboard y solo el método `GET`.
- **Auth type `NONE`**: los datos son de solo lectura y no incluyen credenciales. A cambio, cualquiera que conozca la URL y el nombre del Thing puede ver el historial. Para un uso real se pondría `AWS_IAM` detrás de CloudFront o Cognito.
- Parámetros validados antes de consultar. Un error devuelve `400` y la consulta no se ejecuta:
  - Thing `vigilante-` seguido de 6 dígitos.
  - Fechas válidas.
  - Rango de 31 días como máximo.
  - Tipos conocidos.

### Pruebas automáticas (CI)

| Prueba | Qué cubre | Resultado |
|---|---|---|
| [`test/ruben/test_beam.cpp`](../test/ruben/test_beam.cpp) (g++, `run.ps1` y CI) | Las siete condiciones de la tabla de abajo | OK |
| [`lambda/tests/test_laser.py`](../lambda/tests/test_laser.py) | Encender y apagar con `origen: voz`, ya en ese estado, sin confirmación, sin vinculación; estado de la barrera libre, cortada, en bloqueo, cortes con hora, nota de modo manual | 23/23 (skill completa: 169/169) |
| [`lambda-reportes/tests/test_reportes.py`](../lambda-reportes/tests/test_reportes.py) | Las diez condiciones de la tabla de abajo | 23/23 |

Condiciones de `test_beam.cpp`:

- espera de 200 ms;
- filtro de 30 ms (un pulso de 29 ms no cuenta);
- `cutStarted()` durante un solo ciclo;
- láser apagado, que no cuenta;
- armar con el haz tapado, que no cuenta;
- `ultimo_corte = 0` sin NTP;
- desborde de `millis()`.

Condiciones de `test_reportes.py`:

- parámetros inválidos, que no consultan;
- solo `GET`;
- filtro por Thing, tipo y fecha;
- `corte#` y `laser#`;
- número de corte en la clave;
- paginación;
- tope con los más recientes;
- última lectura fuera del rango;
- política con solo `Query`;
- ítems generados con el código real de `vigilante-almacenamiento`.

## §4 Pruebas con el objeto físico (martes 8): No verificado

10 repeticiones de cada una; se informan la media y el máximo. Evidencias en `docs/anexos/`.

| Prueba | Cómo se mide | Criterio | Resultado |
|---|---|---|---|
| "enciende / apaga el láser" por voz (RNF3) | `latencia_ms` del log `comando_laser` en CloudWatch | ≤ 3 s | No verificado |
| Regla de la Nube (RNF9, obs. 4) | De la detección que completa el umbral al `desired` con `origen: nube` (CloudWatch de `vigilante-logica` + monitor serie) | ≤ 5 s | No verificado |
| Voz → servo (RNF3, obs. 7) | De la orden "abre la puerta" al log `[Puerta]` del monitor serie, con video | ≤ 3 s | No verificado |
| PIR (obs. 7) | Detecciones correctas a 1, 2, 3 y 4 m (RNF2) en el montaje final | ≥ 90 % | No verificado |
| Orden de voz durante un corte de red (RNF5, obs. 5) | Desconectar el router, dar la orden, reconectar: el delta pendiente se aplica al volver | Aplicada ≤ 30 s después de volver la red | No verificado |
| Apagado a los 30 s de la alarma encendida por voz (obs. 5) | Del "enciende la alarma" al apagado automático de `AlarmRule` | 30 s ± 1 s | No verificado |
| Actualidad de los reportes | `fecha` del registro en DynamoDB contra la hora "Actualizado …" en que aparece en el dashboard | ≤ 60 s | No verificado |

## §5 Indicadores con datos reales: No verificado

Se completa con capturas del dashboard sobre el Thing real después de las mediciones del martes 8: una por pantalla, con la conclusión que muestra cada una. **Las capturas con `?demo=1` no sirven como evidencia**, porque la página las marca como datos de ejemplo.

Análisis Edge / Nube que hay que responder con esos datos:

- ¿Cuántos bloqueos vinieron de la barrera (Edge, < 1 s y sin red) y cuántos de la regla de la Nube (exceso de detecciones)?
- ¿Algún bloqueo de la Nube se levantó por voz en menos de 5 min? Eso indicaría un umbral demasiado sensible.

## Pendiente en la consola (no se puede hacer desde el código)

- [ ] Alexa: *Build Model* con los 23 intents y captura.
- [ ] Alexa, *Build → Language Settings*: identificar la segunda lengua del build (obs. 3). Quitarla, o versionar su JSON en `alexa/`.
- [ ] Generar `lambda/build/lambda_deployment.zip` con `build.ps1` o `build.sh`, subirlo a `vigilante-skill` y probar en el simulador.
- [ ] Pasarle a Alejandro `lambda-reportes/`: crear `vigilante-reportes`, su rol, la Function URL y el CORS (ver su [README](../lambda-reportes/README.md#configuración-en-aws-alejandro)).
- [ ] Hacer las mediciones de §4 y las capturas de §5.
