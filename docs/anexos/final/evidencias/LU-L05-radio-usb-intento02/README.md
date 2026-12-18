# LU-L05: bloqueo por barrera sin WiFi y conservación al reconectar

Diez ensayos del 17/12/2026, aproximadamente 00:42:58–01:02:07 en America/La_Paz (UTC−04:00), con `vigilante-123456` y el perfil `esp32dev-aws` con control USB `w`/`r`.

| Verificación | Resultado |
|---|---:|
| Cierre físico y sonido del buzzer sin WiFi, confirmados por la operadora | 10/10 |
| Bloqueo conservado en el reporte posterior a la reconexión | 10/10 |
| Reportes posteriores coincidentes en el historial de DynamoDB | 10/10 |
| Reinicios registrados durante los ensayos | 0 |

## Método

Cada repetición empieza en modo automático, puerta abierta, alarma apagada, láser encendido, barrera libre y PIR sin movimiento. `w` desactiva realmente la radio WiFi del ESP32 y suspende sus reintentos; el USB, los sensores y las reglas siguen funcionando. La operadora interrumpe el haz, observa el cierre y escucha la alarma. `r` reactiva la radio y la conexión guardada. El router y el hotspot permanecen encendidos.

Se revisan el orden de los eventos, la ausencia de reconexión o delta antes de las órdenes locales y el estado publicado al volver: bloqueo, puerta cerrada, origen `edge` y contador actualizado. La Function URL de reportes, consultada por GET, recuperó diez lecturas con `seq`, `uptime_s`, modo, puerta, origen, cortes y alarma coincidentes con los reportes posteriores del monitor. La consulta no se truncó.

## Archivos

- [Monitor original completo](monitor-serie.log) y [SHA-256](sha256-monitor.txt).
- [Diez muestras, revisión y huellas del firmware y fuentes](analisis-final.json).
- [Confirmación física por ensayo](confirmaciones-operadora.json).
- [Respuesta original del historial AWS](historico-aws.json) y [cruce de diez reportes](cruce-historial-aws.json). La URL no se publica.
- [Captura estructurada original](captura.json), con los eventos de red y las órdenes USB.
- [Comprobación previa de w/r](diagnostico-wifi-usb.json), que no cuenta como ensayo físico.

## Alcance y tratamiento de eventos adicionales

Son diez desconexiones preparadas, ciclos de red 2–11; el ciclo 1 fue el diagnóstico de w/r sin corte de ensayo. Los cortes principales son 8 y 10–18. El corte 9 ocurrió dentro de la primera desconexión, con el sistema ya bloqueado, y se conserva como evento adicional. El historial contiene los once cortes de estas diez desconexiones. Los ajustes anteriores con WiFi activo también permanecen en el monitor, pero no son ensayos sin red.

El monitor completo permite comprobar que el estado inicial publicado no cambió antes del primer corte de cada desconexión. Durante la desconexión no hay nuevos `reported`: la advertencia automática de antigüedad del estado se resuelve revisando todas las transiciones UART, sin reinicio ni cambio previo. Las detecciones PIR cercanas en las muestras señaladas ocurrieron después de ambas órdenes; la revisión de causalidad se conserva por muestra.

Los intervalos auxiliares del JSON son diferencias entre recepciones UART del mismo PC, con transporte USB y planificación del PC incluidos; no miden el movimiento completo ni el instante físico del sonido. La confirmación física se registra por separado. La consulta GET verifica el historial persistido, no lee directamente el documento Shadow.

Esta variante usa radio WiFi desactivada por USB, no apagado físico del punto de acceso. No valida por sí sola los ensayos del portal con red caída. Tampoco completa LU-A01 (alarma por PIR y apagado de 30 s sin red) ni LU-R01 (orden de voz pendiente durante la desconexión).
