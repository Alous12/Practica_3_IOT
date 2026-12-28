# ALE-W01 y ALE-W03: portal cautivo

Dispositivo `vigilante-123456`, 28/12/2026, 17:57 a 18:17 (tiempos) y 19:27 a 19:30 (cortes), America/La_Paz (UTC−04:00). Las dos pruebas salen de los mismos ciclos: se apaga el *hotspot* guardado, se pulsa EN, el portal abre y desde un teléfono se elige el otro *hotspot*. Las redes se alternaron entre dos teléfonos.

| Prueba | Medición | n | Media | Máximo | Criterio |
|---|---|---:|---:|---:|---|
| ALE-W01 | `[Portal] Abierto` → `[WiFi] Conectado` | 10 | 30,5 s | 38,8 s | ≤ 120 s |
| ALE-W03 | `rst:` (reinicio) → `[Portal] Abierto` | 10 | 12,0 s | 12,1 s | ≤ 15 s |

## Alcance

- **ALE-W01:** nueve muestras son de esta sesión y una del 9/12/2026 ([monitor](../RU-V01-laser-intento03/monitor-serie.log), líneas 71 y 84). Entre ambas fechas, `WifiPortal` solo recibió la pausa de WiFi por USB, que no interviene en el portal.
- **Intento fallido, no incluido en los tiempos:** a las 17:59:07 del 28/12 el objeto no pudo conectarse a la red elegida. La causa no se determinó.
- **ALE-W03, conteo:** a las 19:28 del mismo día, con el portal abierto y el objeto en `manual`, el monitor registró los cortes #1 a #14, sin saltos en la numeración. Entre la apertura del portal y el último corte no aparece ninguna orden de puerta, alarma ni modo. Se realizó en una sesión aparte de los tiempos.
- El tiempo incluye lo que tarda la persona en unirse al portal, elegir la red y escribir la contraseña.

## Archivos

- `monitor-serie-01.log` y `monitor-serie-02.log` (tiempos) y `monitor-serie-03.log` (cortes): monitor de cada sesión; solo se reemplazó el endpoint de AWS IoT por `xxxxxxxx-ats`.
- `analisis-final.json`: muestras con archivo y número de línea.
- `sha256-monitor.txt`: huella de los tres registros publicados.
