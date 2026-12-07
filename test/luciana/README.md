# Prueba de comportamiento del firmware

No usa ESP32, AWS ni credenciales. Los .cpp de producción se compilan con g++ y
ArduinoJson real, sustituyendo solo reloj/GPIO/servo/transporte para la prueba.
Ejecutar desde la raíz después de pio run -e esp32dev:

```
g++ -std=c++17 -Wall -Wextra -I test/luciana/stubs -I src -I include -I .pio/libdeps/esp32dev/ArduinoJson/src test/luciana/test_firmware.cpp src/sensors/PirSensor.cpp src/actuators/DoorLock.cpp src/app/SmartObject.cpp -o test/luciana/test_firmware.exe
```

Ejecutar el binario. Se comprueban calentamiento, conteo por flanco, temporizador
con desborde, comandos inválidos, PWM de 700 ms, evento, latido, confirmación,
reintento y reporte al reconectar el transporte simulado. No incluir los stubs
en src/ ni cargar el binario de pruebas al ESP32.

## Regla de la barrera láser (Proyecto Final)

`./test/luciana/run.ps1` ejecuta también `test_laser_trip.cpp`. Para usar otra
instalación de ArduinoJson: `./test/luciana/run.ps1 -ArduinoJsonPath <ruta-src>`.
La nueva suite compila SmartObject, OperatingMode, IntSetting y LaserTripRule
reales con dobles de BeamSensor, DoorLock y Buzzer. Los dobles `laser_stubs/`
van antes de `alarm_stubs/` y `src/`; no se compilan fuentes físicas junto a ellos.
Prueba el contrato del flanco validado, no el filtrado físico de la LDR.

Comprueba manual/automático/bloqueo, rearme, temporizador no renovado, acción sin
red, delta viejo protegido incluso después de un envío fallido, limpieza de los
cuatro atributos, conservación de otras limpiezas y ajustes independientes.
La documentación y el plan físico están en el [informe final](../../docs/INFORME_FINAL.md) (§4) y en [`docs/anexos/final/lu-plan-mediciones-final.csv`](../../docs/anexos/final/lu-plan-mediciones-final.csv).

El firmware ahora reporta seq desde 1 por arranque. test_firmware.cpp comprueba
la primera publicacion, que un envio fallido no consuma un numero y el valor tras
reconectar. La prueba de Alejandro incluye UINT64_MAX en el peor caso del buffer.
El cruce fisico de seq/cortes se hace con tools/validar_integridad_final.py;
sus pruebas sinteticas forman parte de lambda-almacenamiento/tests/.
