# ALE-W02: contraseña incorrecta en el portal

Dispositivo `vigilante-123456`, 28/12/2026, America/La_Paz (UTC−04:00). Un solo ciclo, sin reiniciar el objeto: portal abierto a las 18:28:49, conexión a las 18:31:28.

| Ensayo | Envío | Resultado | El portal siguió disponible |
|---:|---|---|---|
| 1 | 18:29:26 | Falló a las 18:29:36 | Sí: aceptó otro envío a las 18:29:50 |
| 2 | 18:29:50 | Falló a las 18:30:00 | Sí: aceptó otro envío a las 18:30:08 |
| 3 | 18:30:08 | Falló a las 18:30:19 | Sí: aceptó otro envío a las 18:30:38 |

El operador confirmó que las tres contraseñas eran incorrectas a propósito; el monitor solo registra que la conexión falló. La disponibilidad del portal se comprueba porque aceptó un nuevo envío después de cada fallo.

Hubo tres envíos más antes de terminar (18:30:38, 18:30:58, 18:31:27). WiFiManager también los registró como fallidos, pero el objeto quedó conectado a "iPhone de Ruben" menos de un segundo después del último, sin reiniciarse. El monitor no permite saber qué contraseña se escribió en cada uno.

- `monitor-serie.log`: ciclo completo; solo se reemplazó el endpoint de AWS IoT por `xxxxxxxx-ats`.
- `analisis-final.json`: horas y números de línea.
- `sha256-monitor.txt`: huella del registro publicado.
