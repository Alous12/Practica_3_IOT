-- Regla:   vigilante_eventos
-- Acción:  Lambda vigilante-almacenamiento
-- Para qué: guardar en vigilante_historico los cambios de estado (tipo "cambio"): apertura o
--           cierre de la puerta, cambio de modo, encendido o apagado de la alarma o del láser,
--           cada detección nueva del PIR y cada corte nuevo de la barrera láser, con el estado
--           anterior y el actual para conocer el origen del cambio. La Lambda los guarda como
--           puerta#, modo#, alarma#, laser#, deteccion# y corte#.
--           ts = instante en que el Shadow registró detecciones (metadata, epoch en segundos):
--           el ESP32 envía detecciones en cada reporte, así que siempre existe.
--           detecciones y cortes usan ">" y no "<>": al reiniciar el ESP32 vuelven a 0 y eso no
--           es una detección ni un corte.
SELECT 'cambio' AS tipo, topic(3) AS thingName,
       current.metadata.reported.detecciones.timestamp AS ts,
       previous.state.reported AS anterior, current.state.reported AS actual
FROM '$aws/things/+/shadow/update/documents'
WHERE startswith(topic(3), 'vigilante-')
  AND (current.state.reported.puerta <> previous.state.reported.puerta
       OR current.state.reported.modo <> previous.state.reported.modo
       OR current.state.reported.alarma <> previous.state.reported.alarma
       OR current.state.reported.laser <> previous.state.reported.laser
       OR current.state.reported.detecciones > previous.state.reported.detecciones
       OR current.state.reported.cortes > previous.state.reported.cortes)
