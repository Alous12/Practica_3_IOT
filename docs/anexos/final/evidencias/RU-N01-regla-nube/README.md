# RU-N01: regla de la Nube

Sesión `RU-N01-regla-nube-20261218-135237508`, 18/12/2026, Thing `vigilante-123456`.
Captura UART: 17:53:18–18:16:11 UTC (13:53:18–14:16:11 UTC−04).

## Protocolo

PIR listo, puerta cerrada, láser apagado y alarma apagada. Umbral de tres
detecciones y ventana de un minuto. Primero se cambió a automático y se hicieron
dos pasadas para la negativa; la alarma permaneció apagada. Para cada positivo
se volvió a manual, se dejó vencer la ventana anterior (al menos 65 s desde
la última detección), se pasó a automático y se hicieron tres pasadas en menos
de un minuto, esperando Sin movimiento y al menos tres segundos entre pasadas.

Se mantuvieron láser apagado y puerta cerrada: no se atribuye a la regla de Nube
un cierre local del servo ni una activación de alarma por el haz. Se observaron
exactamente dos detecciones en la negativa y tres en cada uno de los diez positivos.
La operadora confirmó sonido después de la tercera en los diez positivos y
ausencia de sonido en la negativa (`confirmacion-operadora.json`).

## Resultados

- Diez positivos: media UART **627,625 ms**, mínimo **582,550 ms**, máximo
  **762,064 ms**; 10/10 dentro de 5000 ms hasta la orden de alarma.
- Diez respuestas con modo bloqueo, alarma encendida y origen nube.
- CloudWatch: 32 RequestId distintos, 22 sin_accion y 10 bloqueo_activado.
- Negativa: dos sin_accion, con totales 1 y 2; sin alarma ni bloqueo.
- En cada positivo: sin_accion con total 1, sin_accion con total 2 y
  bloqueo_activado con total 3 y desired de bloqueo/cierre/alarma/origen nube.
- Sin logs faltantes o duplicados ni fallos/reinicios observados por la captura.

| Ensayo | Seq tercera detección | Seq respuesta nube | Intervalo UART (ms) |
|---:|---:|---:|---:|
| 1 | 60 | 61 | 612.025 |
| 2 | 72 | 73 | 659.234 |
| 3 | 83 | 84 | 588.430 |
| 4 | 93 | 94 | 611.675 |
| 5 | 103 | 104 | 640.519 |
| 6 | 113 | 114 | 587.666 |
| 7 | 123 | 124 | 587.513 |
| 8 | 133 | 134 | 644.576 |
| 9 | 143 | 144 | 582.550 |
| 10 | 153 | 154 | 762.064 |

## Fuentes y cruce

`monitor-serie.log` y `captura.json` conservan toda la sesión. `analisis-uart.json`
agrupa cada cambio a automático, sin omitir grupos. `cloudwatch-original.csv`
es la exportación original sin modificar; `consulta-cloudwatch.txt` usa el grupo
`/aws/lambda/vigilante-logica`, rango 17:53–18:17 UTC. El cruce completo y cada
RequestId están en `analisis-final.json`.

Cada log se asocia de forma única con la publicación PIR anterior mediante
publicado_ms NTP, con ventana máxima de 5 s. Se comprueba que el número en la
ventana sea 1, 2 o 3 según la pasada y que el desired de cada activación sea
modo bloqueo, puerta cerrada, alarma encendida y origen nube. Las 32 decisiones
exportadas quedan emparejadas una a una, sin descartar filas. Los tiempos
principales se calculan entre tercera detección y orden de alarma del mismo reloj
de recepción UART del PC; los relojes NTP/AWS se usan para contrastar atribución.

## Alcance

No es una medición acústica del primer pitido ni del reconocimiento de voz.
El sonido se acredita con la observación de la operadora; su tiempo físico exacto
no se cuantifica. Los intervalos incluyen USB y planificación del PC. Por ello,
RNF9 se informa con el alcance de orden UART, conservando la distinción respecto
del objetivo físico de primer pitido. No se presenta como un nuevo ensayo de
movimiento de puerta por la Nube. La incertidumbre NTP/AWS del cruce no se cuantificó.
La negativa no se incluye en la media de los diez positivos.

Para reproducir sin AWS ni hardware, trabajar sobre una copia de esta carpeta:
`python analizar-uart.py` y `python cruzar-cloudwatch.py`. Los originales quedan
respaldados por `manifest-sha256.json`.
