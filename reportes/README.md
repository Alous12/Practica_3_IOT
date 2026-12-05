# Dashboard de reportes (RF17)

Responsable: Rubén.

Página estática ([`index.html`](index.html), un solo archivo, sin dependencias) con las tres pantallas de los mockups de la P4 ([`tools/mockups-rf15/`](../tools/mockups-rf15/)) **con datos reales**, más una pantalla de la barrera láser y otra del dispositivo. Lee los datos **solo** a través de la Function URL de [`vigilante-reportes`](../lambda-reportes/) (RF18): el navegador nunca ve claves de AWS.

## Abrirlo

```bash
cd reportes
python3 -m http.server 8000
# abrir http://localhost:8000
```

1. Pegar la **Function URL** de `vigilante-reportes` (se guarda en el navegador, no en el repositorio).
2. Escribir el **Thing** (`vigilante-<código>`), elegir el rango (**Hoy**, **7 días**, **30 días** o fechas) y **Consultar**.
3. Si el rango incluye hoy, la página vuelve a pedir los datos **cada 30 s** y muestra la hora de la última actualización y la latencia de la consulta.

El origen `http://localhost:8000` es el que hay que poner en el CORS de la Function URL. Si se publica en otro lado (p. ej. GitHub Pages), se agrega ese origen.

**Plan B** (sin Function URL): `python lambda-reportes/exportar_reportes.py vigilante-482917 --cada 30` y en la página **Abrir JSON** → `reportes/datos.json`. Con el servidor de arriba también sirve `http://localhost:8000/?datos=datos.json`. Se marca como "archivo exportado" y no se actualiza solo.

**Datos de ejemplo**: `index.html?demo=1` dibuja todo con datos generados en el navegador, para revisar la página sin AWS. Cada pantalla muestra el aviso "DATOS DE EJEMPLO: no son mediciones". **No usar esas capturas como evidencia.**

## Filtros

Una fila arriba de todo, que se aplica a todas las pantallas: Thing, fecha desde y hasta (en la zona horaria del navegador; la página los convierte a UTC para la consulta) y rangos rápidos. El máximo es de 31 días (lo valida la Lambda). También se pueden pasar en la URL: `?thing=vigilante-482917&desde=2026-12-08&hasta=2026-12-08#barrera`.

## Pantallas e indicadores

Cada pantalla empieza con una **conclusión** calculada con los datos, y cada gráfico dice qué decisión apoya.

| Pantalla | Indicador | Registros | Decisión que apoya |
|---|---|---|---|
| Actividad | Detecciones por hora del día y por día, por modo | `deteccion#` | Horas en que conviene vigilar más o pasar a automático (horas con detecciones en modo manual) |
| Puerta y alarma | Aperturas y cierres por origen (voz / edge / nube / inicio) | `puerta#` | Si la puerta se abre por voz fuera de horario (horario configurable, por omisión 08–20 h) |
| Puerta y alarma | Alarmas por origen y su duración; apagadas por voz en < 2 min | `alarma#` | Si el umbral o la ventana generan falsas alarmas |
| Bloqueos y umbral | Bloqueos de la Nube contra los de la barrera, por día; bloqueos de la Nube levantados por voz en < 5 min | `modo#`, `corte#` | Si `max_detecciones` y `ventana_min` están bien elegidos |
| Barrera láser | Cortes por hora y por día, % que terminó en bloqueo, cortes en modo manual | `corte#` | Cuándo la pieza está más expuesta |
| Barrera láser | Tiempo con el láser apagado y sus tramos | `laser#` | Si la barrera queda desarmada demasiado tiempo |
| Dispositivo | En línea / fuera de línea (última lectura hace más de 2 min), RSSI, uptime, reinicios y huecos sin lecturas | `lectura#` | Si hay que revisar la red o la alimentación |

Arriba de cada pantalla, el **estado actual** sale de la última lectura (conexión, modo, puerta, alarma, láser, barrera, RSSI).

### Cómo se calcula cada uno

- **Alarmas y bloqueos**: cada `encendida` / `bloqueo` se empareja con el siguiente cambio que lo deshace; la duración es la diferencia y "levantado por" es el `origen` de ese cambio.
- **Bloqueos por causa**: el `origen` del registro `modo#` que pasó a `bloqueo` (`nube` = regla de vigilante-logica, `edge` = `LaserTripRule` por un corte).
- **Láser apagado**: se parte del estado `anterior` del primer `laser#` del rango (o de la primera lectura si no hubo cambios) y se suman los tramos en `apagado` hasta el final del rango (o hasta ahora).
- **Reinicios**: veces que `uptime_s` baja entre dos lecturas seguidas. **Huecos**: dos lecturas separadas más de 150 s (el latido es de 60 s).
- Con más de 300 lecturas, las líneas de RSSI y uptime se promedian en 300 tramos; los números (mediana, reinicios, huecos) usan todas las lecturas.

## Accesibilidad y colores

- Paleta categórica validada (contraste, daltonismo) con un orden fijo: **voz azul, edge naranja, nube verde agua, inicio amarillo**. El mismo origen tiene el mismo color en todas las pantallas.
- Cada gráfico tiene leyenda (si hay más de una serie), tooltip con el mouse y con el teclado (Tab), y una **tabla** con los mismos números.
- Los valores que piden atención (aperturas fuera de horario, posibles falsas alarmas, reinicios) se marcan con texto y fondo, no solo con color.

## Actualidad (medición)

Se declara **≤ 60 s** desde que el dato queda en DynamoDB hasta que se ve en la pantalla (refresco de 30 s + consulta). Para medirlo 10 veces: provocar un evento (p. ej. cortar el haz), anotar la `fecha` del registro en DynamoDB y la hora "Actualizado …" en que aparece en la tabla de cortes.
