# Entrega y reintentos de lecturas

El firmware conserva una publicacion inmutable hasta recibir `shadow/update/accepted`
con el mismo `clientToken`. Reintenta cada cinco segundos y al reconectar; un
resultado positivo de `publish()` por si solo no consume `seq`. Las reglas locales
siguen ejecutandose mientras espera. Los cambios posteriores se reportan despues
de confirmar el paquete pendiente.

`reported.publicado_ms` contiene la hora UTC de la primera publicacion y permanece
igual durante los reintentos. Almacenamiento usa esa hora y `seq` para la clave de
lectura: recibir otra vez el mismo paquete actualiza la misma fila. Los emisores
anteriores sin ese campo siguen usando `ts` de la regla IoT. La regla que proyecta
`state.reported AS reported` no necesita cambios. Instalar primero esta Lambda y
despues el firmware para evitar duplicados durante la transicion.

La politica IoT debe permitir suscribirse y recibir `shadow/update/accepted` y
`shadow/update/rejected` del Thing. La plantilla `aws/iot-policy.json` ya incluye
`shadow/*`; comprobar la politica realmente instalada si no llegan ACK.

La cola conserva un solo paquete en RAM; no sobrevive a un reinicio y no genera
una fila por cada minuto transcurrido sin conexion. Los estados intermedios pueden
agruparse. Un ACK del Shadow no confirma una escritura DynamoDB: se mantiene el
cruce de secuencias UART/historial y los registros de almacenamiento para medir
integridad. Los errores permanentes 4xx (excepto 429) dejan el paquete bloqueado y
registrado, sin declarar entrega. No se rellenan lecturas historicas ausentes.

Validacion local: `test/luciana/run.ps1` y
`python -m unittest discover -s lambda-almacenamiento/tests -p test_storage.py`.
Despues de instalar ambos componentes, comprobar reconexion con un paquete pendiente
y ejecutar una nueva hora para verificar el objetivo de integridad; los tests de
software no acreditan por si solos el 99 % del sistema fisico.
