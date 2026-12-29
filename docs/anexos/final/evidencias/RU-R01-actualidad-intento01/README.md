# RU-R01: tiempo hasta aparecer en el dashboard

Dispositivo `vigilante-123456`, 28/12/2026, de 20:02 a 20:08, America/La_Paz (UTC−04:00); en UTC, del 29/12 de 00:02 a 00:08. Rubén operó el objeto y el dashboard en la computadora de Alejandro. Rubén integró los datos.

| Medición | n | Media | Mínimo | Máximo | Criterio |
|---|---:|---:|---:|---:|---|
| `fecha` del registro `corte#` en DynamoDB → `generado` de la primera consulta del dashboard que lo muestra | 10 | 16,4 s | 3 s | 21 s | ≤ 60 s |

Cada evento es un corte real del láser con el objeto en `manual`. En el dashboard, el rango consultado fue "Hoy", con refresco automático cada 30 s.

## Cómo se obtuvo la hora de la consulta

Las capturas **no muestran** la hora "Actualizado …", porque la página estaba desplazada hacia abajo. La hora se reconstruyó así:

1. La pantalla muestra cuánto tiempo estuvo abierta la puerta (por ejemplo, "51 min 42 s"). El dashboard suma ese tiempo hasta el campo `generado` de la consulta. Como la puerta estuvo abierta durante toda la prueba, ese tiempo avanza un segundo por cada segundo.
2. Con las 304 lecturas de ese día y la misma regla de `analizarSeguridad()` de [`reportes/index.html`](../../../../../reportes/index.html) se buscó qué segundo de `generado` produce el tiempo de cada captura. Cada captura coincide con un solo segundo. En las diez, el total de cortes guardados hasta ese segundo es igual al que se ve en pantalla.
3. Las consultas salen cada 31 a 32 s, así que cada captura corresponde a la primera consulta que incluye su corte.

Comprobación al integrar los datos: entre capturas, el tiempo de puerta abierta avanza exactamente lo mismo que la hora de consulta reconstruida (por ejemplo, de 51 min 42 s a 56 min 56 s son 314 s, igual que de 00:03:02 a 00:08:16). Además, el número de "Interrupciones del haz" de cada captura (32, 33, 35 … 42) coincide con `mediciones-dashboard.csv`. La hora de cada corte en el monitor serie difiere menos de 1 s de su `fecha` en DynamoDB.

## Alcance y límites

- Las dos horas tienen precisión de 1 s.
- `generado` es la hora del servidor al atender la consulta. No se midió lo que tarda la respuesta en llegar al navegador y dibujarse. En [Reportes-function-url-intento01](../Reportes-function-url-intento01/resultado-http.json), una consulta tomó 1,488 s. Aun así, queda un margen amplio hasta 60 s.
- **Repetición 3:** hubo dos cortes seguidos por accidente (#3 a las 20:04:23,235 y #4 a las 20:04:23,758; en DynamoDB, 04:23 y 04:24). Con ellos, el total en pantalla pasa de 33 a 35. Se mide desde el primero, que es el caso menos favorable. Los dos cortes se conservan.
- `monitor-serie.log` empieza con la prueba RU-P01 de la misma tarde (líneas 1 a 89) y sigue con los reinicios y la conexión previos a esta prueba. Los cortes #1 a #11 de RU-R01 están entre las líneas 476 y 646.
- El repositorio estaba en `aa241f1` al integrar los datos. No se registró qué commit tenía el firmware cargado.

## Archivos

- `mediciones-dashboard.csv`: las diez repeticiones, con `fecha` en DynamoDB, consulta, `valor_ms`, cortes en pantalla y captura.
- `captura-01.png` a `captura-10.png`: pantalla Protección después de cada corte. La conexión de datos está plegada, así que la Function URL no aparece.
- `monitor-serie.log`: monitor serie del ESP32. Solo se reemplazó el endpoint de AWS IoT por `xxxxxxxx-ats`.
- `analisis-final.json`: muestras con su línea del monitor, y el corte #4, que no se midió.
- `sha256-monitor.txt`: huella del registro publicado.
