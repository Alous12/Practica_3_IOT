# Dashboard de vigilancia (RF17)

Responsable del componente: Rubén. Página estática en [`index.html`](index.html), con HTML, CSS y JavaScript en un archivo, sin dependencias en producción. Consulta el historial mediante [`vigilante-reportes`](../lambda-reportes/) (RF18).

El criterio del caso de uso es **puerta cerrada durante la vigilancia**. Lo esperado es cero aperturas; cada apertura reportada requiere revisión. Una orden con origen `voz` explica de dónde vino y no acredita autorización. Las interrupciones del haz y las detecciones del PIR son eventos para revisar, no intrusiones confirmadas.

## Abrir y consultar

Desde el repositorio:

```powershell
python -m http.server 8000 --bind 127.0.0.1 --directory reportes
```

1. Abrir `http://localhost:8000/`.
2. Desplegar **Conexión de datos** y pegar la Function URL de `vigilante-reportes`. La URL se conserva en el navegador y **no se versiona**.
3. Elegir el dispositivo (Thing), **fecha y hora locales** de inicio y fin y pulsar **Consultar**. Los valores se convierten a UTC para la API.
4. Los rangos rápidos **Hoy**, **7 días** y **30 días** terminan al final del día actual. Mientras ese extremo no haya pasado, se consulta cada 30 s. Un rango histórico cerrado no se refresca automáticamente.

El origen permitido en CORS sigue siendo `http://localhost:8000`. La API admite hasta 31 días. Los enlaces anteriores con fechas sin hora siguen funcionando: `?thing=vigilante-482917&desde=2026-12-08&hasta=2026-12-08#barrera`. Los enlaces nuevos pueden delimitar una sesión: `?thing=vigilante-482917&desde=2026-12-09T13:05:00&hasta=2026-12-09T14:06:00#dispositivo` (horas locales).

**Plan B:** generar el JSON con `lambda-reportes/exportar_reportes.py` y usar **Abrir JSON**. El archivo conserva su rango y hora de generación; se marca como exportado y no se actualiza automáticamente.

**Ejemplos:** `?demo=1` muestra datos generados, identificados como ejemplos. Sirven para revisar el diseño y no son evidencia de mediciones.

## Cinco preguntas de vigilancia

| Pantalla | Indicadores | Decisión que permite tomar |
|---|---|---|
| Protección | Aperturas a revisar, tiempo con condiciones de vigilancia automática observadas, cobertura temporal, interrupciones del haz, contexto PIR | Identificar condiciones y periodos que requieren revisión antes de concluir sobre la protección |
| Aperturas a revisar | Eventos de apertura (esperado: 0), tiempo abierto observado, origen de las órdenes, cierre posterior registrado | Investigar cada apertura y su contexto; también alerta si una lectura muestra puerta abierta aunque no haya un evento de apertura en el rango |
| Respuesta del vigilante | Cortes con bloqueo, cierre y alarma reportados; respuestas incompletas; manuales y reconstruidos separados; bloqueos y alarmas por origen | Contrastar la respuesta registrada con el evento y con las pruebas físicas |
| Barrera y exposición | Interrupciones por hora/día, tiempo observado con láser apagado, cortes manuales y reconstruidos | Localizar interrupciones y periodos de barrera desactivada sin confundir cantidad de cortes con riesgo demostrado |
| Calidad de datos | Última lectura, cobertura temporal, identificadores ausentes/repetidos, posibles reinicios, orden dudoso, RSSI y uptime | Detectar límites del historial y de la conexión antes de confiar en sus conclusiones |

Los hashes anteriores (`#actividad`, `#puerta`, `#bloqueos`, `#barrera`, `#dispositivo`) se conservan. La barra superior describe el **último estado recibido**; una lectura antigua no confirma el estado físico actual. El estado de puerta reportado por el mecanismo no es una medición independiente de apertura física.

## Interpretación de datos y tiempos

- **Cobertura temporal:** se consideran las lecturas del rango, sin extrapolar `ultima_lectura` desde fuera de él. Se enlazan lecturas separadas hasta 150 s. Los intervalos mayores y los extremos sin lecturas quedan sin evidencia. La última lectura solo se extiende hasta el final evaluado si está dentro de ese límite. El extremo futuro se limita a la generación de la respuesta.
- **Campos ausentes:** si no existe información de un estado (por ejemplo, `laser`), su duración se muestra como desconocida y no como cero.
- **Vigilancia automática observada:** puerta cerrada, láser encendido, barrera libre, sensor listo y modo `automatico` o `bloqueo`, según las lecturas disponibles. Es una condición reportada, no una certificación de seguridad física.
- **Tiempos simultáneos:** puerta abierta, láser apagado y modo manual pueden coincidir; sus tarjetas no se suman. El gráfico reparte cada intervalo en una categoría, priorizando puerta abierta, láser apagado, manual, haz interrumpido, estado incompleto o vigilancia automática, y separa la falta de evidencia.
- **Aperturas:** se cuentan los eventos `puerta#` con estado `abierta`. Un cierre posterior en el rango permite mostrar tiempo entre registros, no latencia física del servo. Si no aparece, se indica «sin cierre en el rango».
- **Respuesta:** los cortes individuales con modo automático/bloqueo y campos suficientes se evalúan según bloqueo, puerta cerrada y alarma encendida. Los manuales no requieren esa respuesta. Los reconstruidos comparten el instante del reporte y se separan de la evaluación individual. La pantalla no convierte diferencias de timestamps en tiempos físicos de reacción.
- **Alarmas y umbral:** una alarma apagada pronto o un bloqueo levantado por voz no demuestran una falsa alarma ni que el umbral sea correcto. Se muestra la cronología para revisarla.
- **Secuencias:** se cuentan identificadores únicos, huecos y repeticiones entre los extremos observados de cada posible arranque. Se distinguen descensos pequeños compatibles con datos fuera de orden de reinicios aparentes del contador/uptime. Con orden dudoso, sin `seq` o con lecturas truncadas, el porcentaje no se evalúa automáticamente. El cruce UART → AWS del informe sigue siendo la referencia de RNF6.
- **Fuentes parciales:** una categoría no solicitada se muestra como desconocida; una respuesta truncada avisa que los conteos son mínimos. Cero eventos registrados no demuestra cero incidentes físicos.

La vista de calidad no cuenta reconexiones MQTT: ese dato no se transmite en el historial. Para esa evidencia se utiliza el monitor serie.

## Accesibilidad y comprobaciones

Se conserva el origen por color (voz, objeto/Edge, nube, inicio) y se agrega «sin origen registrado». Las condiciones tienen texto y tablas, además de color; los gráficos mantienen tooltips con teclado. El formulario permite delimitar sesiones con segundos y el diseño se adapta a pantallas estrechas.

Pruebas de reglas y construcción de las cinco pantallas en un DOM mínimo, sin acceso al navegador:

```powershell
node --test reportes/tests/seguridad.test.cjs
```

La CI ejecuta estas comprobaciones con Node 22. Cubren aperturas, periodos desconocidos, campos ausentes, manuales/reconstruidos, datos fuera de orden, reinicios aparentes, secuencias y filtros. No sustituyen la revisión visual en navegador ni una medición con hardware.

## Actualidad de los reportes

El objetivo es que un dato aparezca en el dashboard en ≤60 s desde su almacenamiento. El refresco es de 30 s para rangos abiertos; el cumplimiento se mide en diez repeticiones, contrastando el registro con la hora **Actualizado** en que aparece. La duración de una consulta o el refresco configurado no prueban por sí solos ese objetivo.
