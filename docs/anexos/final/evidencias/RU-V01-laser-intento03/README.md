# Alexa y láser: serie de veinte órdenes

Serie del 9 de diciembre de 2026 para `vigilante-123456`, con diez apagados y diez encendidos alternados mediante texto en el simulador de Alexa. El rango de exportación solicitado es 20:38–20:43 UTC (16:38–16:43 UTC-04).

| Acción | Órdenes | Confirmadas en Shadow | Media de sondeo (ms) | Máximo (ms) |
|---|---:|---:|---:|---:|
| Encender | 10 | 10 | 602,7 | 852 |
| Apagar | 10 | 10 | 741,9 | 2694 |
| Total | 20 | 20 | 672,3 | 2694 |

Los veinte logs tienen `confirmado: true` y tiempos menores de 3000 ms. No hay esperas agotadas ni tiempos cero en el CSV. El monitor UART registra los veinte cambios, todos en modo manual, y la operadora confirmó expresamente haber visto los veinte cambios físicos.

La operadora añadió que, al enviar cada orden, percibió el apagado o encendido como inmediato. Se conserva como observación visual cualitativa, sin convertirla en una medición numérica de voz a efecto.

## Qué mide el tiempo

`latencia_ms` es el tiempo registrado por `DeviceGateway.wait_for` al sondear `reported`, después de escribir `desired`. No incluye reconocimiento de voz ni la llamada previa `UpdateThingShadow`. Es confirmación de estado en Shadow, no una medición de voz a efecto físico. El umbral de sondeo se cumple en esta serie. Para acreditar el recorrido físico completo de RNF3 hace falta el video sincronizado; la prueba de puerta se evalúa por separado.

La entrada se escribió en el simulador. Este ensayo no acredita reconocimiento de voz hablada. No se restan relojes del PC con tiempos AWS para calcular latencias.

## Fuentes y correspondencia

- `cloudwatch-original.csv`: exportación original suministrada por la operadora, preservada sin cambios. Contiene veinte RequestId distintos y veinte eventos `comando_laser` alternados.
- `analisis-cloudwatch.json`: resultados finales por solicitud, RequestId, tiempo, objetivo, cambio UART y estadísticas. Incluye hashes SHA-256 del CSV y del monitor.
- `monitor-serie.log` y `observaciones.json`: captura pasiva completa y metadatos del registro. El puerto se cerró al finalizar.
- `confirmacion-fisica-operadora.json`: confirmación explícita de los diez apagados y diez encendidos físicos.
- `confirmacion-operadora.json`: transcripción estructurada de las veinte respuestas «Listo» suministradas en el chat.
- `consulta-cloudwatch.txt`: grupo, rango y consulta usados para solicitar la exportación.

La correspondencia con UART se establece por orden temporal y objetivo alternado. UART no contiene RequestId de Alexa. No aparecen órdenes adicionales entre los veinte cambios de la serie.

Los archivos de protocolo y validación con estado pendiente documentan las etapas anteriores a recibir el CSV y la confirmación física. `analisis-cloudwatch.json` contiene la validación final.

## Intervalo de medición y preparación

Los logs de CloudWatch van de 20:39:02.875Z a 20:42:04.880Z. La recepción de los cambios por el PC va de 20:39:05.901570Z a 20:42:08.157527Z. Estos intervalos proceden de relojes distintos y no se restan entre sí para obtener tiempos de respuesta.

Durante los veinte cambios no se observan reinicios ni reconexiones MQTT. El RSSI en el primer reporte de cada cambio está entre −56 y −51 dBm. Antes del primer apagado, la captura conserva un reinicio, la apertura del portal, el guardado de la red y la conexión MQTT como preparación. El encendido de inicialización se excluye de las diez órdenes de encendido de Alexa.

Este ensayo acredita los resultados de su intervalo y sus condiciones. No determina por sí solo la causa de las latencias.

Para reproducir el análisis desde esta carpeta: `python analizar-cloudwatch.py .`. El script lee las fuentes y regenera únicamente `analisis-cloudwatch.json`.
