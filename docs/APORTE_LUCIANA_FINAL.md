# Proyecto Final: aporte de Luciana — barrera láser

Fecha: 5 de diciembre de 2026. Alcance: regla local, protección de ajustes al
reconectar, almacenamiento y validación de la barrera. Este documento reúne las
secciones de Luciana para integrarlas al informe final del grupo. Los informes
de las prácticas 3 y 4 conservan su contenido.

## Análisis y diseño: Shadow y lógica de control

El PIR detecta acercamientos a la vitrina; la barrera permite identificar un cruce
del haz que protege la pieza. El sensor entrega un flanco validado y la regla del
Edge decide la respuesta. Esta decisión usa información local y puede ejecutarse
sin Internet; la Nube almacena el estado comunicado por el dispositivo.

### Contrato de los atributos nuevos

| Atributo | Tipo y valores | desired | reported | Significado |
|---|---|---|---|---|
| `laser` | texto: `encendido`, `apagado` | Sí | Sí | Habilita o deshabilita el emisor; inicialmente encendido |
| `barrera` | texto: `libre`, `cortada`, `inactiva` | No | Sí | Estado validado por el receptor; inactiva cuando el emisor está apagado |
| `cortes` | entero no negativo | No | Sí | Número de flancos libre → cortada desde el arranque |
| `seq` | entero uint64, desde 1 por arranque | No | Sí | Identificador de publicación; un envío fallido conserva el número para el reintento |
| `ultimo_corte` | entero, epoch UTC en segundos | No | Sí | Hora del último flanco; 0 si no se dispone de hora válida |

El contrato del sensor exige 30 ms de nivel estable y una espera de 200 ms después
de encender el láser. `cutStarted()` dura un ciclo. La lectura, el filtro y el
conteo están implementados en `BeamSensor` por Rubén desde el commit `6fbfc74`.
La suite de Luciana usa un doble para aislar su regla; eso no reemplaza la prueba
específica del sensor ni la calibración de la LDR y las mediciones físicas.

| Modo antes del corte | Con láser activo y flanco válido | Con láser apagado |
|---|---|---|
| `manual` | El sensor cuenta y reporta; la regla no modifica modo, puerta ni alarma | El sensor no entrega cortes |
| `automatico` | Pasar a `bloqueo`, cerrar puerta y encender alarma apagada | Sin acción de la regla |
| `bloqueo` | Mantener modo, cerrar si corresponde y reencender alarma apagada | Sin acción de la regla |

Si la alarma ya está encendida, la regla no vuelve a llamar `turnOn()` y conserva
su temporizador. `AlarmRule` mantiene el apagado a los 30 s; ese apagado no cambia
el modo. Un nuevo corte en bloqueo puede volver a encender la alarma.

```mermaid
stateDiagram-v2
    [*] --> Manual
    Manual --> Automatico: orden desired.modo
    Automatico --> Manual: orden desired.modo
    Manual --> Bloqueo: orden desired.modo
    Automatico --> Bloqueo: corte validado / cerrar y activar alarma
    Bloqueo --> Bloqueo: corte validado / cerrar y rearmar alarma
    Manual --> Manual: corte validado / solo registrar
    Bloqueo --> Manual: orden nueva desired.modo
    Bloqueo --> Automatico: orden nueva desired.modo
```

Las órdenes nuevas se aplican una vez enviada la limpieza local pendiente. El
firmware protege esos atributos mientras prepara y reintenta dicha publicación.
La política de órdenes de voz pertenece a la skill y puede imponer restricciones
adicionales a estas transiciones.

### Secuencia con y sin conexión

```mermaid
sequenceDiagram
    participant B as BeamSensor
    participant O as SmartObject
    participant R as LaserTripRule
    participant M as OperatingMode
    participant A as DoorLock / Buzzer
    participant S as Device Shadow
    participant D as Lambda / DynamoDB
    O->>B: update(nowMs)
    B-->>O: cutStarted() = true, cortes incrementado
    O->>R: evaluate(snapshot)
    alt modo automatico o bloqueo
        R->>M: lockdown()
        R->>A: close(); turnOn() solo si apagado
        R-->>O: true si algun estado cambia
        O->>O: origen=edge y limpieza de modo/puerta/alarma/origen
    else modo manual
        R-->>O: false; conservar actuadores
    end
    alt conectado
        O->>S: reported completo + desired con limpieza
        S->>D: reglas IoT: lectura y cambios
    else sin conexion
        O->>O: conservar estado local y limpieza pendiente
        Note over M,A: El bloqueo local ya se ejecuto
        S-->>O: al reconectar, documento desired anterior
        O->>O: omitir atributos protegidos; aplicar otros ajustes
        O->>S: publicar estado local y limpieza; reintentar si falla
        S->>D: reglas IoT: estado sincronizado
    end
```

`SmartObject` evalúa las reglas antes de comprobar la conexión. Si una regla
actúa, vuelve a construir el estado para que las reglas posteriores vean el modo
actualizado. El registro de `LaserTripRule` antes de `AlarmRule` ya está en `main.cpp`.
La limpieza agrega valores JSON `null` sin borrar las claves de otras reglas.

## Desarrollo e implementación de Luciana

| Archivo | Cambio |
|---|---|
| `src/rules/LaserTripRule.cpp` | Consumir flanco, validar modo y evaluar cada efecto por separado, sin cortocircuito |
| `src/app/SmartObject.cpp` | Aplicar a los settings el mismo filtro de limpieza pendiente que a los actuadores |
| `lambda-almacenamiento/lambda_function.py` | Validar los cuatro atributos nuevos y generar eventos `laser#` y `corte#` |
| `test/luciana/test_laser_trip.cpp` | Verificar regla y reconexión con dobles de sensor, puerta, buzzer y transporte |
| `lambda-almacenamiento/tests/test_storage.py` | Comprobar cortes, transiciones del láser, rangos, tipos y compatibilidad anterior |

Los campos nuevos son opcionales para admitir dispositivos anteriores. Se rechaza
un valor conocido inválido antes de escribir cualquier registro del mensaje.
`laser#` guarda valor nuevo, anterior y origen. `corte#` guarda el contador y los
estados disponibles de modo, puerta y alarma. Su booleano `bloqueo` indica que el
documento pasó de otro modo a bloqueo; en un corte estando ya en bloqueo es falso.
La Lambda conserva su responsabilidad de almacenamiento y sus permisos `PutItem`.

Los ejemplos 04–07 de `lambda-almacenamiento/events/` son entradas de prueba,
no mediciones del prototipo. La regla SQL ya actualizada en el pull debe estar
desplegada en AWS junto con esta Lambda; aquí no se modificó la cuenta AWS.

### Límites de la sincronización y el histórico

La limpieza pendiente se libera cuando `publishUpdate()` devuelve éxito. En el
transporte actual ese retorno corresponde al envío MQTT, no a una confirmación
del servicio mediante `update/accepted`; las pruebas no prueban entrega durable.

La clave de cortes ahora es `corte#<fecha UTC>#<numero de 7 digitos>`.
Cada entero entre el contador anterior +1 y el actual genera una fila, aunque
varios cortes lleguen juntos. Los incrementos se recorren con un iterador; el
límite de 50 se aplica solo a las claves de muestra devueltas por la Lambda.
Se evitó el truncamiento de los cortes antiguos del ejemplo del plan.
Los reintentos del mismo mensaje usan las mismas claves. Si hay error de DynamoDB,
se propaga para permitir el reintento; no se devuelve éxito tras un fallo parcial.

Un grupo reconstruido lleva `reconstruido: true`. Comparte la hora y el estado final
del reporte; no recupera las horas individuales. `bloqueo` solo se atribuye al último
número del grupo si el documento cambió a bloqueo, conforme al plan. Esa atribución
es una convención y no prueba cuál corte causó físicamente la transición.
Una sesión debe tener un contador anterior conocido: el primer valor sin anterior
y una disminución por reinicio no se inventan como cortes nuevos.

Las lecturas nuevas conservan `seq` y usan `lectura#<fecha UTC ms>#<seq de 20 digitos>`.
Se evita que dos reportes en el mismo milisegundo se sobrescriban. `seq` reinicia a 1
al arrancar: los cruces se separan por Thing y sesión. El éxito de MQTT no garantiza
entrega durable: el cruce con DynamoDB sigue siendo obligatorio. Los demás tipos de
evento, por ejemplo `laser#`, mantienen su clave anterior y su resolución temporal.
Un salto extraordinariamente grande aún puede agotar el tiempo de Lambda; se debe
ensayar el peor incremento previsto y revisar los reintentos antes del Deploy.

## Pruebas y validaciones

### Verificación automática local

Se ejecutaron las seis suites de `test/luciana/run.ps1`: firmware, hardware de
Rubén, cierre Edge, alarma, integración láser de Alejandro y regla láser de Luciana.
Pasaron las seis. Se ejecutaron también las pruebas de almacenamiento:
28 pruebas de almacenamiento y 4 del cruce por identificador aprobadas;
52 subcasos de validación. DynamoDB está simulado en las pruebas de almacenamiento.

También compilaron correctamente `esp32dev` y `esp32dev-aws` con PlatformIO;
el segundo utilizó exclusivamente la plantilla de secretos en una copia de
validación. No se cargó firmware ni se accedió a la cuenta AWS. Las salidas de
almacenamiento y de la regla están conservadas en
`anexos/final/lu-pruebas-almacenamiento.txt` y `lu-pruebas-laser-trip.txt`.

La nueva suite comprueba modo manual, los tres efectos en automático sin red,
rearme en bloqueo, conservación del plazo de alarma, ausencia de flanco con
el sensor desarmado, limpieza de cuatro atributos, delta antiguo, reintento de
publicación y aplicación normal de otro parámetro no protegido.
La suite del sensor desarmado verifica el contrato del doble; no verifica el
cableado, el filtrado de 30 ms ni la implementación física del sensor de Rubén.

Desde la raíz del repositorio, con g++, PlatformIO, boto3 y pytest instalados:

```powershell
pio run -e esp32dev
./test/luciana/run.ps1
python -m pytest -v lambda-almacenamiento/tests
```

La compilación no equivale a una prueba física ni a una integración con AWS.

### Plan coordinado de medición física

| ID | Procedimiento y repeticiones | Criterio | Estado |
|---|---|---|---|
| LU-L01 | Video a 60 fps: corte → primer pitido y comienzo del giro; 10 repeticiones por efecto | Media y máximo; máximo ≤ 1 s | No verificado |
| LU-L02 | 20 cruces separados con barrera activa | 20 incrementos, uno por cruce | No verificado |
| LU-L03 | Cruzar cada contador publicado con cada `corte#`, por Thing y sesión | 0 faltantes y 0 duplicados | No verificado |
| LU-L04 | 10 min sin cruzar, luz de sala encendida | 0 cortes nuevos | No verificado |
| LU-L05 | Automático, cortar WiFi, cruzar, reconectar; 10 repeticiones si se mide tiempo | Bloqueo local conservado; origen Edge al volver | No verificado |
| LU-L06 | Encender/apagar láser por voz; 10 repeticiones por orden | Media y máximo; máximo ≤ 3 s | No verificado |
| LU-L07 | Enviar `barrera: rota` a la Lambda desplegada | Log descartado y ninguna escritura | No verificado |
| LU-L08 | Operación integrada ≥ 60 min, según el plan final | Sin reinicios; registros visibles en reportes | No verificado |

Luciana coordina el registro y el cruce; cada integrante obtiene las evidencias
de su componente. Para tiempos se conserva cada muestra, se calcula la media
aritmética y el máximo, y se enlaza el video o log. El archivo
`anexos/final/lu-mediciones-laser.csv` contiene filas sin mediciones con estado
«No verificado»; no deben interpretarse como resultados.

Para integridad se exportan publicaciones y filas DynamoDB, se identifica cada
arranque y se compara la tupla `(thingName, sesion, cortes)`. Deben reportarse los
identificadores faltantes y repetidos, incluyendo cortes acumulados sin red.
Las evidencias de la Práctica 4 no sustituyen las de la nueva barrera.

## Resultados y conclusión del aporte

La lógica y la validación de almacenamiento pasan las pruebas locales descritas.
Quedan explícitamente sin verificar los tiempos físicos, la calibración, la
integridad en DynamoDB y el comportamiento integrado con Alexa y reportes.
El siguiente ensayo físico requiere el firmware actualizado con `seq` cargado,
la LDR calibrada y el almacenamiento corregido desplegado por Alejandro.
Los indicadores reales y su análisis para la decisión del usuario corresponden
a la sección de reportes de Rubén.

## Coordinación según el plan del 5 de diciembre

Mediciones: martes **8 de diciembre de 2026**; revisión cruzada y congelamiento
del repositorio: miércoles **9 a las 22:00**, hora de Bolivia. Son hitos del plan,
no evidencia de actividades ya realizadas.

Luciana reúne monitor serie y exportaciones de la misma sesión, ejecuta el cruce
con `tools/validar_integridad_final.py`, coordina reconexión y alarma sin red,
obtiene la captura LU-03 y consolida la tabla RF19 en `INFORME_FINAL.md`.
Las plantillas ampliadas están en `anexos/final/lu-plan-mediciones-final.csv`.

```powershell
python tools/validar_integridad_final.py --serial monitor.txt --dynamodb historico.csv --thing vigilante-123456 --sesion ensayo-20261208-01 --salida cruce.json
```

Se debe exportar una única cohorte por arranque, con columnas `thingName`, `tipo`
(o `tipo_ts`), `seq` y `cortes`. La herramienta informa los identificadores
faltantes, inesperados y duplicados. No acepta reportes sin `seq`, un archivo sin
publicaciones exitosas o secuencias decrecientes. El código de salida es 1 si hay
discrepancias; un cruce completo de archivos no acredita por sí solo la medición física.
