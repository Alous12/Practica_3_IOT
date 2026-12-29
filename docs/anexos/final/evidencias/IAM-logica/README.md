# Rol de `vigilante-logica`

El 29/12/2026 la función pasó de `PowerUserRole` a **`vigilante-logica-role`**, con solo los permisos que usa su código. No cambiaron el código, la memoria, el tiempo de espera, la variable de entorno ni la regla que la invoca.

| Política del rol | Permiso | Recurso |
|---|---|---|
| `vigilante-logica-minimo` (en línea) | `dynamodb:Query` | `table/vigilante_historico` |
| `vigilante-logica-minimo` (en línea) | `iot:UpdateThingShadow` | `thing/vigilante-*` |
| `AWSLambdaBasicExecutionRole` | Escribir logs en CloudWatch | — |

La política en línea es [`politica-rol.json`](../../../../../lambda-logica/politica-rol.json) con el ID de la cuenta completado.

## Verificación después del cambio

Dos invocaciones directas de la función desplegada, con el *Thing* de prueba `vigilante-654321` (sin hardware):

| Hora (UTC) | Entrada | Resultado |
|---|---|---|
| 22:07:41.160 | 1 detección, máximo 5 | `sin_accion`: consultó el histórico y no escribió |
| 22:07:42.236 | 1 detección, máximo 1 | `bloqueo_activado`: `desired` recibió `modo: bloqueo`, `puerta: cerrada`, `alarma: encendida`, `origen: nube` |

Después se borró ese `desired` y se comprobó que el Shadow de prueba quedó igual que antes. La regla `vigilante_deteccion` sigue habilitada y con permiso para invocar la función.

![Rol, políticas, regla y logs](rol-minimo-verificacion.png)

En la captura, `False` es el valor de `ruleDisabled`: la regla está activa.

## Alcance

- Las invocaciones fueron directas, no desde la regla de IoT ni con el objeto físico. RU-N01 (18/12/2026) se midió con el rol anterior.
- `lambda-configuracion-permisos.png`, `iam-lista-politicas.png` y `validacion-politicas.json` muestran el estado **anterior** (`PowerUserRole`) y se conservan como antecedente.
