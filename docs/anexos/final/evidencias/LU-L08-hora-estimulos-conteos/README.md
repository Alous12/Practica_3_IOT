# Conteo por tipo de la sesión LU-L08

Consulta del 29/12/2026 a `vigilante_historico`: un `Query` con `Select: COUNT` por tipo, para `vigilante-123456` entre `2026-12-18T16:10:41` y `2026-12-18T17:10:47` UTC (12:10:41 a 13:10:47, UTC−04:00).

| Tipo | Filas en DynamoDB | Valor del informe (§5.3) |
|---|---:|---:|
| `lectura#` | 183 | 183 |
| `deteccion#` | 11 | 11 |
| `puerta#` | 22 | 22 |
| `modo#` | 33 | 33 |
| `alarma#` | 22 | 22 |
| `laser#` | 22 | 22 |
| `corte#` | 24 | 24 |

![Salida de la consulta](conteos-por-tipo.png)

Condición usada: `thingName = :t AND tipo_ts BETWEEN '<tipo>#2026-12-18T16:10:41' AND '<tipo>#2026-12-18T17:10:47~'`. Se comparan cantidades; el cruce uno a uno de lecturas y cortes está en [`LU-L08-hora-estimulos`](../LU-L08-hora-estimulos/README.md). Las filas vencen a los 30 días por TTL.
