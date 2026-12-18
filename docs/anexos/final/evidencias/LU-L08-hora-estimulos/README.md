# Hora con estímulos: LU-L08, LU-I01

Sesión `LU-L08-hora-estimulos-20261218-120917569`, Thing `vigilante-123456`, 18/12/2026.
Inicio: 12:10:41.682 UTC−04; fin: 13:10:47.153 UTC−04. Duración
monótona: **3605,485 s** (60 min 5,485 s); incremento de uptime: 3605 s.

## Protocolo y resultado

Sistema encendido y conectado, dashboard abierto; once ciclos programados en los
minutos 5 a 55 con apertura por voz, pasada PIR, corte en manual, cambio a automático,
corte con cierre y alarma, retorno a manual y apagado/encendido del láser.
La operadora confirmó los once ciclos, los efectos físicos y la actualización
del dashboard en `confirmacion-operadora.json`. Falta la captura visual del dashboard.

- 183 publicaciones UART, seq 17 a 199, cruzadas una a una con 183 lecturas
  recuperadas de DynamoDB por GET de vigilante-reportes: **100 %**.
- Sin faltantes, duplicados ni diferencias de atributos en la cohorte.
- 24 cortes numerados 1 a 24, presentes en el historial de la misma ventana.
- Cero reinicios, discontinuidades de seq/uptime y reconexiones MQTT observadas.
- Doce consultas periódicas de reportes, todas HTTP 200.
- Cuarenta intervalos de latido aislados: mínimo 59,984 s, media 60,000025 s,
  máximo 60,016 s; todos dentro de 60 ± 1 s.
- 191 eventos de cambio emparejados con el siguiente reported y su atributo:
  mínimo 22,180 ms, media 83,057 ms, máximo 478,548 ms; todos ≤ 1 s.

El primer ciclo volvió a manual a los 19,784 s de encender la alarma, por lo que
no acredita apagado automático de 30 s. Los diez ciclos restantes registran
apagado a los 29,994–29,996 s antes del cambio a manual. Se conservan los once
ciclos completos. Se detectaron 24 cortes en total durante los estímulos; no se
presentan como una prueba nueva de un corte único por cada cruce físico.

## Archivos y método

- `monitor-serie.log`, `sha256-monitor.txt`: UART íntegro y hash comprobado.
- `inicio-prueba.json`, `observaciones.json`: estado inicial, ventana y reloj monótono.
- `analisis-final.json`, `confirmaciones-ciclos.json`, `confirmacion-operadora.json`:
  resultados y observaciones físicas separadas de los tiempos registrados.
- `cruce-historial-nuevo.json`, `historial-nuevo-01.json`,
  `lecturas-cohorte-nueva.json`: parámetros, respuesta y cruce por seq/atributos.
- `consultas-aws.json`, `aws-respuesta-*.json`: consultas periódicas y hashes.
- `frecuencia-reportes.json`: cada muestra de latido y evento, con su secuencia.

La consulta del cruce no está truncada. El rango incluye un margen temporal de
120 s; la cohorte se filtra por seq 17–199 y uptime 786–4391. No se eliminan
duplicados antes de comprobarlos. La API de reportes omite las claves tipo_ts y
expira: los JSON son consultas de la tabla, no una exportación directa de consola.

Los latidos se seleccionan por estado sin cambios (excluidos seq, uptime y RSSI)
y ausencia de eventos entre extremos, sin filtrar previamente por su duración.
Para los eventos se toma el siguiente reporte y se comprueba el atributo; los
cortes rápidos pueden compartir un reporte que conserva el contador acumulado.
Los eventos registrados no equivalen a 191 estímulos físicos independientes.

Los tiempos UART incluyen transporte USB y planificación del PC. No miden
reconocimiento de voz, recorrido del servo, sonido ni latencia completa hasta
DynamoDB. No validan falsos positivos del PIR, pues hubo estímulos durante la hora.
La sesión no presenta `publicado_ms` ni ACK por clientToken en sus reportes: no
se atribuye este resultado a la corrección de reintentos preparada por separado.
