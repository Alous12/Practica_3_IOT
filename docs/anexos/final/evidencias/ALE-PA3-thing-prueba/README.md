# ALE-PA3: Sombra clásica del Thing de prueba

El 18/12/2026 se aplicaron manualmente cuatro documentos a la Sombra clásica de vigilante-654321, sin hardware. El estado inicial transcrito por la operadora y los documentos aplicados se conservan en esta carpeta.

| Paso | Seq | Resultado comprobado |
|---|---:|---|
| 1 | 1001 | Una lectura válida, todos los atributos coincidentes |
| 2 | 1002 | Lectura, corte número 2 con bloqueo true y origen edge, cambio de modo a bloqueo y alarma encendida |
| 3 | 1003 | Lectura y evento laser apagado desde encendido, origen voz |
| 4 | 1004 | Log descartado por barrera rota; no aparece lectura 1004 en el histórico |

CloudWatch contiene nueve filas: siete guardados y dos descartados. Los guardados tienen siete claves distintas: tres lecturas y un evento de cada tipo modo, alarma, corte y laser. Las consultas de reportes no están truncadas.

## Incidencia del estado anterior

El estado inicial tenía barrera rota. Al establecer el documento válido 1001, la ruta de eventos rechazó el cambio porque su documento anterior era inválido; la ruta de lecturas sí guardó la lectura 1001. Este descarte incidental está en la primera fila del CSV y se conserva sin ocultarlo. El otro descarte, seq1004 de tipo lectura, es el caso inválido del paso 4. No se confunden entre sí ni se presentan como dos repeticiones del paso 4.

## Fuentes y alcance

`cloudwatch-original.csv` es la exportación original completa, rango 18/12/2026 20:24–20:33 UTC, grupo /aws/lambda/vigilante-almacenamiento. `consulta-cloudwatch.txt` conserva la consulta. `analisis-final.json` contiene los nueve logs con RequestId, flujo y claves y el cruce de los cuatro pasos.

`paso-01` a `paso-04` conservan los documentos y respuestas GET de vigilante-reportes, que consulta DynamoDB. Son consultas del histórico, no exportaciones directas de consola. `paso-04-validacion-parcial.json` conserva el estado anterior a recibir los logs; su descarte queda confirmado en el análisis final. `manifest-sha256.json` respalda la integridad de los archivos.

La prueba acredita el recorrido de los documentos de Sombra por reglas IoT, Lambda y almacenamiento. Los valores de origen se establecieron en los documentos de ensayo; no representan nuevas órdenes reales de Alexa ni actuaciones físicas del ESP32. El corte con bloqueo true corresponde al cambio manual del estado automático al estado de bloqueo y al incremento del contador 1 a 2.
