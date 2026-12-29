# RU-P01: detección del PIR a 11 cm

Dispositivo `vigilante-123456`, montaje final dentro de la maqueta, 28/12/2026. Las pasadas fueron de 19:48:34,619 a 19:50:29,439, America/La_Paz (UTC−04:00). Rubén pasó la mano frente al PIR y Alejandro anotó el resultado de cada pasada. Las pruebas se hicieron en la computadora de Alejandro. Rubén integró los datos.

| Distancia | Pasadas | Detectadas | Porcentaje | Criterio | Estado |
|---|---:|---:|---:|---|---|
| 11 cm | 20 | 20 | 100 % | ≥ 95 % (19 de 20) | Cumple |

## Cambio de alcance (28/12/2026)

El plan pedía 20 pasadas a 1, 2 y 3 m. La maqueta es un museo a escala y el espacio frente al PIR es de **11 cm**, así que esas distancias no existen dentro de ella. La prueba pasó a ser de 20 pasadas a 11 cm con el montaje final. El límite no cambió (≥ 95 %).

Esta prueba **no verifica** el montaje final a 1, 2 ni 3 m. La detección a 3 m se midió solo en la P3, con otro montaje (98,3 %), y se cita como antecedente.

## Método

- **Conteo:** [`deteccion-final.csv`](deteccion-final.csv), una fila por pasada, anotada por quien observaba. Rubén y Alejandro informaron 20 detecciones de 20 pasadas.
- **Cruce con el monitor:** en `monitor-11cm.log` hay 21 líneas `[PIR] Movimiento detectado` después de `[PIR] Calentamiento terminado` (línea 33). La #1 (línea 34, 19:48:25,313) salió 50 ms después de terminar el calentamiento, cuando el sensor ya estaba activo, y no se cuenta como pasada. Las #2 a #21 (líneas 36 a 80) son las 20 pasadas.

## Alcance

- La correspondencia entre las detecciones #2 a #21 y las pasadas se dedujo de las horas y del conteo informado. El monitor no distingue una pasada de otro movimiento.
- El monitor solo registra lo detectado. Que no hubo pasadas perdidas se apoya en el conteo de quien anotó.
- El objeto estaba sin red, con el portal abierto y en `manual`, así que estas detecciones no están en DynamoDB. La evidencia es el monitor serie.
- La mano también cortó la barrera tres veces (cortes #1 a #3, líneas 43, 54 y 59). Esos cortes no afectan al conteo del PIR.
- El repositorio estaba en `aa241f1` al integrar los datos. No se registró qué commit tenía el firmware cargado.
- Los 10 min sin presencia (0 falsos positivos) son otra sesión, del 18/12/2026: [RU-P01-reposo-10min](../RU-P01-reposo-10min/README.md).

## Archivos

- `monitor-11cm.log`: monitor serie de la sesión, sin cambios (no contiene el endpoint de AWS IoT).
- `deteccion-final.csv`: conteo por pasada, con la detección y la línea del monitor que le corresponden.
- `analisis-final.json`: pasadas con número de línea, detección excluida y cortes de la barrera.
- `sha256-monitor.txt`: huella del registro publicado.
