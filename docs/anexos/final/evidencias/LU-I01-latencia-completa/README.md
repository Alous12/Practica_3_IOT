# Latencia completa ESP32 → IoT → almacenamiento (LU-I01)

Sesión `LU-I01-latencia-completa-20261218-133729025`, Thing `vigilante-123456`,
18/12/2026. Publicaciones del ESP32 entre 17:38:24,044 y 17:42:19,352 UTC
(13:38:24,044–13:42:19,352 UTC−04). Las 31 lecturas tienen seq 4–34.

## Resultado

| Muestras | Mínimo | Media | Mediana | Máximo | Límite | Dentro del límite |
|---:|---:|---:|---:|---:|---:|---:|
| 31 | 290 ms | 367,742 ms | 346 ms | 660 ms | 5000 ms | 31/31 |

Sin faltantes, duplicados, valores negativos, fallos UART ni reintentos observados.
Las 31 publicaciones tienen ACK del Shadow con el mismo clientToken; el final
de la latencia se toma del log guardado posterior a PutItem, no de ese ACK.

## Método y fuentes

1. El ESP32, sincronizado por NTP, incluye `publicado_ms` al construir cada paquete.
   La marca permanece inmutable si se reintenta. Se captura junto a `seq` y `clientToken`.
2. Para mensajes con esa marca, almacenamiento usa la misma hora en la clave de
   lectura y conserva el sufijo de seq. Los mensajes anteriores sin esa marca usan
   la hora de recepción de la regla IoT. Este ensayo usa únicamente el nuevo formato.
3. La Lambda emite `guardado` después de que retorna `dynamodb.put_item`.
4. Se cruza cada publicación con el log por Thing, seq y hora exacta de su clave.
   Latencia = `@timestamp` UTC del log − `publicado_ms` UTC del ESP32.

Se incluyen todas las 31 publicaciones capturadas hasta el objetivo, sin filtrar
solo las favorables. Los estímulos fueron órdenes alternadas de apagar y encender
el láser en manual; una orden puede generar varias publicaciones. No son 31 órdenes
de voz ni una nueva prueba de tiempos de actuación física.

- `monitor-serie.log`, `publicaciones.json`: UART íntegro, marca ESP y ACK por token.
- `cloudwatch-original.csv`: exportación original de Logs Insights, sin modificar.
- `consulta-cloudwatch.txt`: grupo `/aws/lambda/vigilante-almacenamiento`, rango
  18/12/2026 17:37–17:44 UTC, filtros de lectura/Thing y seq 4–34.
- `analisis-final.json`: 31 emparejamientos, tiempos, RequestId, flujo y resúmenes.
- `verificacion-captura.json`, `protocolo.json`, `procedencia-version.json`: alcance
  de la captura y constancia de las versiones locales y del despliegue manual.
- `analizar-latencia.py`: analizador reproducible sin AWS ni credenciales.

## Límites

La medida combina el reloj NTP del ESP32 con el reloj de AWS. Su incertidumbre de
sincronización no se cuantificó independientemente; los milisegundos son resolución
de registro, no una garantía de precisión absoluta del reloj.

En una muestra (seq 20), @timestamp aparece 16 ms después de la fecha INFO interna.
Se conservan ambas fechas y la diferencia; se usa @timestamp como referencia final
en las 31 muestras. No se excluye ni se sustituye por un tiempo menor.

Incluye construcción/envío del paquete, IoT, invocación de Lambda y escritura hasta
el log. No incluye reconocimiento de voz, giro del servo, sonido ni render del
dashboard. La serie no prueba desconexiones ni garantiza el mismo resultado en
todas las redes. Las 31 diferencias observadas cumplen ≤5 s con estos relojes.

La sesión de una hora con 183/183 lecturas se documenta por separado en
`../LU-L08-hora-estimulos/`; no se mezclan sus tiempos ni arranques con esta serie.
