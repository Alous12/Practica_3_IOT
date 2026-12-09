# Alarma por Alexa: diez ciclos con apagado automático

El 9 de diciembre de 2026 se realizaron diez órdenes «enciende la alarma» con el Thing `vigilante-123456`, en modo manual y sin orden de apagado. En los diez ciclos la alarma se apagó sola dentro del criterio de 30 ± 1 s.

| Medida | Resultado |
|---|---|
| Ciclos válidos | 10 |
| Dentro de 30 ± 1 s | 10 / 10 |
| Duración del sonido (monitor serie) | media 29,995 s; mínimo 29,994 s; máximo 29,996 s |
| Órdenes en CloudWatch | 10, todas `confirmado: true`, 10 RequestId distintos |
| Latencia de sondeo de la orden | media 476,4 ms; mínimo 353 ms; máximo 885 ms |

No aparecen reinicios ni reconexiones WiFi o MQTT entre el inicio de la serie y el último apagado.

## Método y alcance

Las órdenes se escribieron en el simulador de Alexa. Tras cada «enciende la alarma» se esperó el apagado automático antes de la siguiente orden. Nunca se dio una orden de apagar.

La duración sale de la resta entre `[Alarma] Encendida` y `[Alarma] Apagada` en el monitor serie, que usa un único reloj (el del PC). Con ello se mide el temporizador de 30 s del firmware (`ALARM_MAX_MS`), no la voz ni la red.

`latencia_ms` es el tiempo del sondeo de `reported.alarma` en la Lambda, después de escribir `desired`. No incluye el reconocimiento de voz ni la escritura previa del Shadow. Los relojes de CloudWatch y del PC son distintos y no se restan entre sí; el cruce de cada orden con su ciclo se hace por orden temporal (diez órdenes, diez ciclos).

El monitor serie no contiene el RequestId de Alexa. La operadora confirmó en el chat, a las 17:38 hora local, que escuchó bien el buzzer durante la prueba (`confirmacion-operadora.json`). El apagado lo acreditan los eventos del firmware.

## Ciclos de ensayo previos

Antes de la serie se hicieron cuatro ciclos de ensayo, del 9/12/2026 entre 17:24:43 y 17:27:25 hora local. También cumplieron el criterio. Un corte de luz interrumpió el ensayo: la cuarta orden quedó pendiente y se aplicó al reconectarse. Se decidió reiniciar el conteo y repetir las diez órdenes completas; por eso la serie de diez ciclos empieza a las 17:27:48 (21:27:48 UTC). Los cuatro ciclos previos están en el mismo `monitor-serie.log` y en `analisis-cloudwatch.json`, y no se suman a la serie.

| Ensayo | Encendida (UTC) | Apagada (UTC) | Duración (s) |
|---|---|---|---:|
| 1 | 21:24:43.404 | 21:25:13.399 | 29,995 |
| 2 | 21:25:16.779 | 21:25:46.773 | 29,994 |
| 3 | 21:25:57.022 | 21:26:27.012 | 29,990 |
| 4 | 21:26:55.290 | 21:27:25.285 | 29,995 |

Durante la serie se envió además una orden con la alarma ya sonando («La alarma ya está encendida»): no generó un ciclo nuevo y no aparece en CloudWatch como `comando_alarma`.

## Fuentes

- `cloudwatch-original.csv`: exportación recibida de la operadora, sin cambios. Diez eventos `comando_alarma` de 21:28:12.448Z a 21:34:35.489Z.
- `monitor-serie.log`: captura pasiva del monitor de PlatformIO con la hora local del PC (UTC-04), de 17:23:45 a 17:36:37. Incluye el arranque y los ciclos de ensayo previos.
- `analisis-cloudwatch.json`: ciclos de la serie y de ensayo, duraciones, órdenes, estadísticas y hashes SHA-256 de las dos fuentes.
- `confirmacion-operadora.json`: confirmación de la operadora de haber escuchado bien el buzzer.
- `analizar-cloudwatch.py`: regenera solo el JSON con `python analizar-cloudwatch.py .`.
- `consulta-cloudwatch.txt`: grupo, rango y consulta usados.

## Ciclos

| # | Encendida (UTC) | Apagada (UTC) | Duración (s) |
|---|---|---|---:|
| 1 | 21:28:15.464 | 21:28:45.460 | 29,996 |
| 2 | 21:28:49.256 | 21:29:19.251 | 29,995 |
| 3 | 21:29:26.324 | 21:29:56.319 | 29,995 |
| 4 | 21:29:57.863 | 21:30:27.857 | 29,994 |
| 5 | 21:30:56.743 | 21:31:26.738 | 29,995 |
| 6 | 21:31:30.434 | 21:32:00.429 | 29,995 |
| 7 | 21:32:08.525 | 21:32:38.520 | 29,995 |
| 8 | 21:33:23.794 | 21:33:53.789 | 29,995 |
| 9 | 21:34:01.575 | 21:34:31.570 | 29,995 |
| 10 | 21:34:38.751 | 21:35:08.745 | 29,994 |
