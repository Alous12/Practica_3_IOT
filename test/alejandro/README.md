# Pruebas de Alejandro: barrera láser y portal cautivo

Prueba host de la parte de Alejandro de la guía del láser. No usa ESP32, AWS ni credenciales: compila los `.cpp` reales con g++ y los dobles de `test/luciana/stubs/` y `test/luciana/alarm_stubs/`.

Comprueba:

- `LaserEmitter`: arranca encendido (`LASER_DEFAULT_ON`), acepta solo `encendido` / `apagado` (rechaza mayúsculas, tildes, números), escribe el pin y no reinicia `onSinceMs()` si ya estaba encendido (la espera de la LDR).
- `OperatingMode::lockdown()`: pasa a `bloqueo` y devuelve `true` solo la primera vez; la voz puede volver a `manual`.
- Integración con `SmartObject`: `laser`, `barrera`, `cortes` y `ultimo_corte` llegan a `reported`; el delta de Alexa `{"laser":"apagado","origen":"voz"}` se aplica y se confirma; el peor caso del documento publicado (contadores máximos y la limpieza de `desired` de `LaserTripRule`) cabe en el búfer de 1024 B de `ShadowClient`.

## `test_portal.cpp` — pulsador del portal cautivo (RF16)

Comprueba `HoldButton`: se activa exactamente a los `PORTAL_HOLD_MS` (3 s) y una sola vez por pulsación, un toque corto o un rebote no lo activan, la cuenta sigue bien al desbordarse `millis()`, y el bucle de `portalRequestedAtBoot()` no hace esperar un arranque normal. `WifiPortal` usa WiFiManager y se prueba con el objeto físico (ALE-W01 a ALE-W04 en `docs/anexos/final/ale-mediciones.csv`).

Las dos se ejecutan junto con las demás pruebas, desde la raíz y después de `pio run -e esp32dev`:

```
powershell -ExecutionPolicy Bypass -File test/luciana/run.ps1
```

Salida esperada: `OK: barrera láser (Alejandro)` y `OK: pulsador del portal cautivo (Alejandro)`.
