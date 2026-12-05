# Prueba de la barrera láser (Alejandro)

Prueba host de la parte de Alejandro de la guía del láser. No usa ESP32, AWS ni credenciales: compila los `.cpp` reales con g++ y los dobles de `test/luciana/stubs/` y `test/luciana/alarm_stubs/`.

Comprueba:

- `LaserEmitter`: arranca encendido (`LASER_DEFAULT_ON`), acepta solo `encendido` / `apagado` (rechaza mayúsculas, tildes, números), escribe el pin y no reinicia `onSinceMs()` si ya estaba encendido (la espera de la LDR).
- `OperatingMode::lockdown()`: pasa a `bloqueo` y devuelve `true` solo la primera vez; la voz puede volver a `manual`.
- Integración con `SmartObject`: `laser`, `barrera`, `cortes` y `ultimo_corte` llegan a `reported`; el delta de Alexa `{"laser":"apagado","origen":"voz"}` se aplica y se confirma; el peor caso del documento publicado (contadores máximos y la limpieza de `desired` de `LaserTripRule`) cabe en el búfer de 1024 B de `ShadowClient`.

Se ejecuta junto con las demás pruebas, desde la raíz y después de `pio run -e esp32dev`:

```
powershell -ExecutionPolicy Bypass -File test/luciana/run.ps1
```

Salida esperada: `OK: barrera láser (Alejandro)`.
