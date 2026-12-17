# ALE-E01: PIR a orden de cierre

Dispositivo `vigilante-123456`. Sesión local: 2026-12-16T23:50:00.942111-04:00 a 2026-12-16T23:57:25.279433-04:00, America/La_Paz (UTC−04:00).

| Muestras | Media | Máximo | Criterio |
|---:|---:|---:|---|
| 10 | 5,8 ms | 7,6 ms | Orden registrada en ≤ 1 s |

Los diez ensayos cumplen las condiciones iniciales documentadas en el análisis y la operadora confirmó los diez efectos físicos. Las marcas del estímulo y la orden, los números de línea y el reporte posterior con `origen: edge` permiten revisar cada muestra.

- [Monitor UART completo, original](monitor-serie.log).
- [Muestras, estadísticas y revisión de causalidad](analisis-final.json).
- [Confirmación física de la operadora](confirmaciones-operadora.json).
- [SHA-256 del monitor](sha256-monitor.txt).

## Condiciones y alcance

Se inicia cada muestra con PIR listo y sin movimiento, barrera libre y alarma apagada. Para ALE-E01, el modo es automático y la puerta está abierta. Para ALE-E02, el modo es bloqueo y la puerta está cerrada. Se revisó que no hubiera un corte del haz ni un delta desde 200 ms antes de la detección hasta la orden de respuesta, y que el primer reporte posterior correspondiera a la acción local.

Se conservaron 12 detecciones adicionales fuera de las condiciones de esta serie, detalladas en el JSON. Las detecciones con la puerta ya cerrada o la alarma ya encendida no constituyen un nuevo ensayo del cambio previsto. Ningún evento se borra del monitor original.

Los tiempos son diferencias entre marcas UTC de recepción de líneas UART del mismo PC. Incluyen transporte USB y planificación del PC. No cuantifican el retardo del PIR desde la pasada física, el giro completo del servo ni el instante físico del primer sonido. La observación física se confirmó por separado, sin video. El JSON conserva los valores con tres decimales y esta tabla redondea a una decimal.
