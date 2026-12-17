# Respuesta del Edge ante diez cortes del láser

Sesión del 16/12/2026, 23:25:49–23:38:37, America/La_Paz (UTC−04:00).
En el monitor son el 17/12/2026, 03:25:49–03:38:37 UTC. Dispositivo `vigilante-123456`.

| Prueba | n | Media | Máximo | Criterio |
|---|---:|---:|---:|---|
| ALE-L01, corte registrado a orden de alarma | 10 | 13,3 ms | 16,0 ms | Orden registrada en ≤ 1 s |
| ALE-L02, corte registrado a orden de cierre | 10 | 9,2 ms | 10,7 ms | Orden registrada en ≤ 1 s |

Son diez cortes físicos compartidos por las dos mediciones, no veinte cortes. El contador del dispositivo pasó de 5 a 15; las muestras corresponden a los cortes 6–15. Antes de cada corte, el estado reportado era automático, puerta abierta, alarma apagada, láser encendido, barrera libre y PIR sin movimiento. Tras el corte se registraron bloqueo por la barrera, cierre y alarma, con `origen: edge` en el reporte posterior. La operadora confirmó explícitamente que vio el cierre y escuchó el buzzer en los diez.

## Archivos

- [Monitor original completo](monitor-serie.log), con marcas de recepción UTC del PC.
- [Diez muestras, estadísticas, causalidad y huellas](analisis-final.json).
- [Confirmaciones físicas de la operadora](confirmaciones-operadora.json).
- [SHA-256 del monitor](sha256-monitor.txt).

## Método y alcance

Se resta la marca de la línea `[Barrera] Corte detectado` a la de `[Puerta] Cerrando` y a la de `[Alarma] Encendida`, dentro del mismo registro y reloj del PC. El JSON conserva las marcas y diferencias con tres decimales; la tabla redondea a una decimal. La resolución del registro no expresa exactitud física: los valores incluyen transmisión y agrupación de datos USB y planificación del PC. No miden el cruce físico al giro completo ni al primer sonido. La observación de los efectos físicos se documenta por separado, sin video.

El análisis conserva las advertencias automáticas por proximidad del PIR. La revisión del orden de líneas muestra que esas detecciones nuevas ocurrieron después de ambas órdenes, sin detección PIR ni delta entre los 200 ms anteriores al corte y la última de las dos órdenes. Las líneas de bloqueo por la barrera y el primer reporte posterior están identificadas por número en cada muestra.

Los diez intervalos de cada prueba cumplen el umbral de un segundo bajo este método. Los ensayos del PIR ALE-E01 y ALE-E02 siguen pendientes. El firmware usado es el perfil `esp32dev-aws`; el JSON registra las huellas de las fuentes locales y del binario cargado, con cambios locales aún sin commit. No se incluyen secretos ni el binario en estas evidencias.
