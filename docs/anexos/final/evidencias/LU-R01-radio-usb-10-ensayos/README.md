# LU-R01: orden de Alexa pendiente y aplicación al reconectar

Diez ensayos del 18/12/2026, aproximadamente 01:13–01:47 en America/La_Paz (UTC−04:00), con `vigilante-123456`.

| Verificación | Resultado |
|---|---:|
| Órdenes de cerrar dadas durante la desconexión y puerta aún abierta, confirmadas por la operadora | 10/10 |
| Secuencia WiFi → delta → orden de cierre → reported cerrado | 10/10 |
| Cierres físicos observados sin repetir la orden de Alexa | 10/10 |
| Reported cerrado en ≤ 30 s desde reactivar la radio | 10/10 |
| Media / máximo desde reactivación de radio | 3.6593 / 3.735 s |
| Media / máximo desde WiFi conectado | 3.1765 / 3.422 s |

## Método

Se prepara modo manual, puerta abierta, alarma apagada, láser encendido, haz libre y PIR listo sin movimiento. `w` apaga solo la radio WiFi del ESP32. Durante la desconexión, la operadora dice «cierra la puerta» en Alexa, comunica que Alexa envió la orden sin confirmación y observa que la puerta permanece abierta. Tras al menos 60 s sin WiFi, `r` reactiva la radio y la red guardada. Se observan la conexión WiFi y MQTT, el delta pendiente, la orden de cierre y un reported cerrado con origen `voz`. Cada cierre físico se confirma sin repetir la orden. El USB mantiene alimentado al ESP32 y el router permanece encendido.

## Repeticiones

Las duraciones se obtienen con el reloj monótono del capturador entre recepciones UART. La columna desde `r` incluye la conexión WiFi; la siguiente comienza en `[WiFi] Conectado`. Las fechas UTC y números de línea se conservan en el JSON para auditar la secuencia.

| Ensayo | Desconexión hasta r (s) | r → reported cerrado (s) | WiFi → reported cerrado (s) | Cierre físico confirmado |
|---|---:|---:|---:|---|
| 1 | 92.203 | 3.735 | 3.204 | Sí |
| 2 | 71.407 | 3.640 | 3.109 | Sí |
| 3 | 82.453 | 3.531 | 3.218 | Sí |
| 4 | 79.500 | 3.734 | 3.281 | Sí |
| 5 | 71.406 | 3.594 | 3.062 | Sí |
| 6 | 71.719 | 3.735 | 3.188 | Sí |
| 7 | 72.125 | 3.672 | 3.125 | Sí |
| 8 | 74.281 | 3.734 | 3.422 | Sí |
| 9 | 73.016 | 3.703 | 3.172 | Sí |
| 10 | 100.766 | 3.515 | 2.984 | Sí |

## Archivos

- [Monitor original](monitor-serie.log) y su [SHA-256](sha256-monitor.txt).
- [Diez muestras, tiempos, estados y líneas](analisis-final.json).
- [Captura automática original](captura.json). Sus campos de confirmación quedan pendientes porque las observaciones manuales se guardan por separado.
- [Confirmaciones de la operadora](confirmaciones-operadora.json) y los diez archivos `preparacion-ensayo-XX.json`, con la respuesta de Alexa y la puerta abierta durante el corte.
- [Capturador](herramientas/capturar_reconexion_pendiente.py), [captura compartida](herramientas/capturar_edge_laser.py), [control de radio](herramientas/control_wifi_usb.py) y [tres comprobaciones sintéticas del capturador](herramientas/verificar_reconexion_pendiente.py). Estas comprobaciones no cuentan como ensayos físicos.
- [Huellas de los archivos](sha256-archivos.json).

## Alcance

La medida de RNF5 usa el reconocimiento UART de `r` hasta el reported cerrado y también documenta el intervalo desde WiFi conectado. Los intervalos incluyen transporte USB y planificación del PC. La confirmación del movimiento físico se registra por separado; no se mide el giro completo del servo ni el tiempo total voz al efecto. Las marcas UTC sirven para auditoría y el reloj monótono para duración; la diferencia entre ambos intervalos se comprobó menor a 30 ms en cada muestra, sin usar esa tolerancia para el límite de 30 s.

El método corresponde a radio apagada por USB, no a apagar físicamente el hotspot ni a probar el portal de configuración. No hay lectura independiente del documento Shadow ni cruce de persistencia de estos reportes con DynamoDB. Los delta adicionales y las publicaciones repetidas permanecen en el registro original y no aumentan las diez repeticiones.
