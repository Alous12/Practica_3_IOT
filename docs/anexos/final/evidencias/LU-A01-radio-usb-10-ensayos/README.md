# LU-A01: alarma por PIR y apagado automático sin WiFi

Diez ensayos del 17/12/2026 (America/La_Paz, UTC−04:00), con `vigilante-123456`. Se conservan dos sesiones originales: tres repeticiones por la mañana y siete por la noche.

| Verificación | Resultado |
|---|---:|
| Sonido y apagado automático confirmados por la operadora | 10/10 |
| Duraciones entre 29 y 31 segundos, con WiFi desconectado hasta el apagado | 10/10 |
| Duración media entre líneas UART | 29.995712 s |
| Duración mínima / máxima entre líneas UART | 29.992211 / 29.997542 s |
| Reportes posteriores con bloqueo, puerta cerrada, alarma apagada y origen edge | 10/10 |

## Método

Se prepara modo bloqueo, puerta cerrada, alarma apagada, láser encendido, barrera libre y PIR listo sin movimiento. El comando USB `w` desactiva la radio WiFi del ESP32 conservando su alimentación y las reglas locales. Una sola pasada frente al PIR activa la alarma. Se espera su apagado automático sin dar órdenes ni restaurar la red. La operadora confirma que escuchó el buzzer y su apagado; después `r` restaura la conexión guardada. El router permanece encendido.

La revisión comprueba la secuencia pérdida de WiFi → PIR → alarma encendida → alarma apagada, sin reconexión, delta ni reinicio entre la desconexión y el apagado. El reporte posterior conserva el modo bloqueo y registra origen `edge`. Este procedimiento usa la radio desconectada por USB, no el apagado físico del punto de acceso.

## Repeticiones

Las horas son locales; el JSON conserva las fechas y marcas UTC completas. Las duraciones corresponden a recepción UART, con precisión numérica del registro que no equivale a exactitud física del cronometraje.

| Ensayo | Hora de encendido | Duración UART (s) | Confirmación física |
|---|---|---:|---|
| 1 | 10:51:28 | 29.997542 | Sí |
| 2 | 10:54:49 | 29.992211 | Sí |
| 3 | 10:57:08 | 29.993066 | Sí |
| 4 | 20:06:17 | 29.996280 | Sí |
| 5 | 20:08:29 | 29.996451 | Sí |
| 6 | 20:10:41 | 29.995908 | Sí |
| 7 | 20:12:59 | 29.996586 | Sí |
| 8 | 20:15:24 | 29.996991 | Sí |
| 9 | 20:18:12 | 29.995965 | Sí |
| 10 | 20:21:07 | 29.996125 | Sí |

## Archivos y límites

- [Diez muestras, estados, líneas y resumen](analisis-final.json).
- [Confirmaciones físicas de los diez ensayos](confirmaciones-operadora.json).
- [Registro original de la sesión 1](sesion-01/monitor-serie.log), su [captura](sesion-01/captura.json) y su [revisión](sesion-01/revision-alarma.json).
- [Registro original de la sesión 2](sesion-02/monitor-serie.log), su [captura](sesion-02/captura.json) y su [revisión](sesion-02/revision-alarma.json).
- [Huellas SHA-256 de los archivos](sha256-archivos.json).

Los intervalos son diferencias entre las recepciones de las líneas `Encendida` y `Apagada` del PC. Incluyen transporte USB y planificación del PC; el sonido físico se confirma por separado. El informe no atribuye estos intervalos a la latencia de Alexa ni al movimiento completo del servo. Las detecciones fuera de las diez ventanas permanecen en los registros originales y no aumentan el número de ensayos. El cierre del primer registro ocurrió fuera de las tres ventanas completas; las siete restantes se registraron en una sesión nueva. Los `reported` se comprobaron por UART y esta serie no verifica su persistencia en DynamoDB. LU-R01, orden de voz pendiente durante la desconexión, sigue pendiente.
