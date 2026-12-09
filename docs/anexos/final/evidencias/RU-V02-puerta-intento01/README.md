# Puerta por Alexa: diez ciclos de apertura y cierre

El 9 de diciembre de 2026 se realizaron diez ciclos de «abre la puerta» y «cierra la puerta» en modo manual, con el Thing `vigilante-123456`. Cada ciclo contiene dos órdenes, por lo que hay veinte mediciones individuales. La operadora confirmó que abrió y cerró correctamente en todas.

| Acción | Órdenes | Confirmadas | Media de sondeo (ms) | Máximo (ms) |
|---|---:|---:|---:|---:|
| Abrir | 10 | 10 | 1091,3 | 1397 |
| Cerrar | 10 | 10 | 1239,1 | 2430 |
| Total | 20 | 20 | 1165,2 | 2430 |

Los veinte logs tienen `confirmado: true`, valores menores de 3000 ms y RequestId distintos. No hay tiempos cero ni esperas agotadas. El monitor registra veinte cambios alternados de puerta en modo manual. No aparecen reinicios ni reconexiones MQTT entre la primera apertura y el último cierre.

## Método y alcance

La validación combina la observación física de la operadora, la captura UART y los logs `comando_puerta` de CloudWatch. Las órdenes se escribieron en el simulador de Alexa.

`latencia_ms` mide el sondeo de `reported` de `wait_for_door`, después de escribir `desired.puerta`. No incluye el reconocimiento de voz ni la escritura previa del Shadow. Estos valores acreditan la confirmación de estado dentro del umbral en la serie, sin cuantificar el tiempo físico exacto de voz al movimiento del servo.

`reported.puerta` es el estado del actuador; el montaje no aporta un contacto independiente para confirmar la posición de la puerta. La operadora aporta la observación del movimiento físico.

## Fuentes

- `cloudwatch-original.csv`: exportación recibida de la operadora, conservada sin cambios. Veinte eventos `comando_puerta`.
- `analisis-cloudwatch.json`: cruce final de cada orden, ciclo, objetivo, RequestId, tiempo, estado UART y estadísticas.
- `monitor-serie.log` y `observaciones.json`: captura pasiva y metadatos. El capturador no envía comandos ni solicita reinicio; al finalizar libera el puerto.
- `confirmacion-operadora.json`: veinte respuestas «Listo» copiadas en el chat y confirmación física literal «se cerro y abrio bien en todas».
- `consulta-cloudwatch.txt`: consulta y rango solicitado 20:59–21:05 UTC.
- `protocolo-serie.json`: condiciones y diez ciclos previstos. `validacion-serie-pendiente-cloudwatch.json` conserva la revisión anterior a recibir el CSV; el análisis final incorpora los tiempos.

Los eventos CloudWatch van de 21:00:18.609Z a 21:03:38.117Z. Los cambios UART fueron recibidos por el PC entre 21:00:21.678701Z y 21:03:39.921031Z. No se restan estos relojes para calcular latencias.

La correspondencia se establece por orden temporal y objetivo alternado. UART no contiene el RequestId de Alexa. Se observan diez aperturas y diez cierres, sin cambios adicionales entre ellos.

El registro de mediciones usa una fila por orden: se sustituyeron las diez filas pendientes del plan por veinte filas de la serie, manteniendo las otras 219 filas intactas. Los valores representan sondeo Shadow, no una medida física de inicio de giro del servo.

Para reproducir el análisis desde esta carpeta: `python analizar-cloudwatch.py .`. El script lee las fuentes y regenera únicamente `analisis-cloudwatch.json`.
