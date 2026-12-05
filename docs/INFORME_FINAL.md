# Proyecto Final — Vigilante Inteligente

SIS-234 · Ingeniería de Sistemas · UCB

Integrantes: Alejandro Machaca, Rubén Cordero y Luciana Leaño.
Versión de integración al 5 de diciembre de 2026. Este informe distingue código
verificado localmente de pruebas físicas y configuraciones aún no verificadas.
Las observaciones y las correcciones de la P4 se integran aquí; los informes
[P3](INFORME_P3.md) y [P4](INFORME_P4.md) conservan su contenido histórico.

## 1. Caso de uso y requerimientos

El sistema protege una pieza de una vitrina de museo con un ESP32. El PIR detecta
acercamientos; el láser y la LDR forman una barrera que detecta el cruce del haz.
El servo representa el pestillo y el buzzer da la alarma. La voz opera a través
de Alexa, Lambda y Device Shadow. La lógica local funciona sin red y la lógica
de Nube usa el histórico de detecciones. La cantidad propuesta es un objeto con
dos sensores y tres actuadores; la calibración y el montaje final se verifican
en el prototipo físico.

| Requerimientos | Estado documentado al corte |
|---|---|
| RF1–RF9 | Base implementada en P3; especificaciones y evidencia histórica en INFORME_P3.md. Validación física del montaje final: No verificado |
| RF10–RF14 | Almacenamiento, eventos, reglas y parámetros de P4; pruebas locales disponibles. Repetición física final: No verificado |
| RF15 | Diseño de reportes de P4, reemplazado por RF17 en la entrega final |
| RF16 | Portal cautivo y reapertura: asignados a Alejandro; No verificado |
| RF17 | Dashboard con datos reales, filtro por Thing y fecha: asignado a Rubén; No verificado |
| RF18 | Acceso de solo lectura y frecuencia de actualización: asignados a Rubén y despliegue de Alejandro; No verificado |
| RF19 | Matriz de observaciones y evidencias en §6; sin cierres físicos ficticios |
| RF20 | Contar cortes válidos del haz y reportarlos: sensor implementado; medición física de 20 cruces: No verificado |
| RF21 | Corte en automático/bloqueo → modo bloqueo, puerta cerrada y alarma, incluso sin red: código y pruebas locales; máximo físico ≤ 1 s: No verificado |
| RF22 | Encender/apagar láser y consultar barrera desde Alexa: handlers implementados; respuesta física ≤ 3 s: No verificado |

Objetivos medibles del plan: estabilidad integrada ≥ 60 min, 0 falsos cortes en
10 min, 0 identificadores faltantes o duplicados, reacción Edge ≤ 1 s, voz ≤ 3 s
y actualidad de reportes ≤ 60 s con consulta cada 30 s. Los tiempos requieren
10 repeticiones, media y máximo; los valores medidos se incorporan desde los
CSV de la sesión física del martes 8. Ningún objetivo se presenta aquí como
medido solo por compilar o pasar pruebas con dobles.

## 2. Análisis y diseño

### Arquitectura y asignación de lógica

```mermaid
flowchart LR
    AX[Alexa] --> SK[Lambda skill]
    SK --> VI[(Vinculaciones)]
    SK --> SH[(Device Shadow)]
    OI[ESP32: PIR, LDR, servo, buzzer y laser] <--> SH
    SH --> RI[IoT Rules]
    RI --> AL[Lambda almacenamiento]
    AL --> HI[(DynamoDB historico)]
    RI --> LO[Lambda logica]
    LO --> HI
    LO --> SH
    HI -. acceso solo lectura previsto .-> RE[Reportes de Ruben]
    PC[Portal WiFi de Alejandro] -. integracion por verificar .-> OI
```

El bloqueo por barrera usa datos locales y se ejecuta en el Edge. La regla
de la Nube permanece vinculada a detecciones del PIR, no al contador de cortes.
La arquitectura propuesta de portal y reportes debe contrastarse con los
componentes efectivamente desplegados antes de la entrega.

### Shadow, estados y secuencias

El [aporte de Luciana](APORTE_LUCIANA_FINAL.md) contiene la tabla por modo, la
especificación de `laser`, `barrera`, `cortes`, `ultimo_corte` y `seq`, el diagrama
de estados y la secuencia del corte con y sin conexión. El diseño previo de
sensores, actuadores, clases y vinculación está en P4; la evidencia del circuito
ampliado y del arranque con portal corresponde al trabajo de Alejandro.

La prioridad local se implementa manteniendo una limpieza pendiente de
`desired.modo`, `puerta`, `alarma` y `origen`. Los deltas antiguos no pisan esas
claves antes de enviar la sincronización. Otros ajustes siguen siendo aplicables.

### Modelo de datos y patrones de acceso

Partición: `thingName`. Ordenación: `tipo_ts`. TTL: `expira`.

| Tipo | Clave nueva | Propósito |
|---|---|---|
| Lectura con seq | `lectura#<fecha UTC ms>#<seq de 20 digitos>` | Cruzar cada publicación y evitar colisiones del mismo milisegundo |
| Corte | `corte#<fecha UTC>#<numero de 7 digitos>` | Conservar cada número de un incremento agregado |
| Láser | `laser#<fecha UTC>` | Historial de encendido/apagado; mantiene resolución anterior |

Las claves históricas conservan su formato. Las consultas por prefijo de tipo,
mes y día siguen siendo válidas. Para un rango inclusivo se agrega `~` a la cota
superior y se incluyen así los sufijos. Los patrones están en [AWS](../aws/README.md).
Un grupo de cortes reconstruido conserva números, pero comparte la hora y el
estado final del documento: no representa una serie de tiempos individuales.

## 3. Desarrollo e implementación

Luciana implementó `LaserTripRule`, el filtro de settings pendientes, la
reconstrucción de cortes y `seq` por publicación. `seq` comienza en 1 por arranque;
un envío que devuelve fallo no lo consume. `publishUpdate()` confirma aceptación
por el transporte, no persistencia en AWS.

El almacenamiento valida tipos y rangos antes de escribir. Los cortes se recorren
con un iterador: no se aplica el truncamiento de los primeros números del ejemplo
del plan. Solo el resumen devuelto contiene hasta 50 claves. Los errores de DynamoDB
se propagan; reintentar el mismo evento usa las mismas claves.
El máximo incremento previsto debe ensayarse contra el timeout configurado de Lambda.

La implementación de `BeamSensor` ya existe desde `6fbfc74` y pertenece a Rubén.
Las funciones y políticas exportadas permanecen en sus carpetas; comprobar las
configuraciones efectivas, los roles IAM y los despliegues corresponde a Alejandro.
La nueva Lambda no se ha desplegado mediante este trabajo.

El portal cautivo y el acceso a reportes son frentes separados. El plan asigna a
Rubén la Lambda de consultas y los dashboards y a Alejandro su despliegue.
La verificación debe confirmar acceso de solo lectura y ausencia de claves AWS
en el navegador. Su implementación efectiva y sus permisos están No verificado
en esta versión de integración.

## 4. Pruebas y validaciones

### Pruebas locales

Las seis suites de `test/luciana/run.ps1` verifican firmware, hardware simulado,
cierre Edge, alarma, integración del emisor y regla de Luciana. Se añadieron
aserciones de seq inicial, secuencia tras un fallo y secuencia al reconectar.
La prueba de tamaño del reporte incluye un seq uint64 máximo; el JSON ocupa
453 bytes en el caso ensayado, dentro del búfer de 1024 bytes.

La suite de almacenamiento contiene 28 pruebas y la del cruce 4, además de
52 subcasos de validación. Casos nuevos: dos cortes del mismo segundo, incremento
+2, 125 cortes sin truncamiento, reintento idempotente y fallo parcial de DynamoDB;
lecturas del mismo milisegundo separadas por seq; tipos inválidos y máximo uint64.
La lógica de Nube dispone de 15 pruebas de regresión.

Las salidas locales se conservan en `anexos/final/`. La compilación de firmware
se realiza con la plantilla de secretos; no equivale a cargar la placa ni a
demostrar la cuenta AWS. La prueba C++ específica del sensor físico permanece
asignada a Rubén según el plan; los dobles de Luciana aíslan su propia regla.

### Medición física y cruce

El plan completo y la tabla de Luciana están en [APORTE_LUCIANA_FINAL.md](APORTE_LUCIANA_FINAL.md).
La plantilla ampliada contiene 10 filas por escenario de tiempo y 20 cruces de
barrera, más estabilidad de 60 min, falsos cortes de 10 min y captura LU-03.
Todos figuran como **No verificado** hasta adjuntar evidencia física.

Se conservan el monitor serie completo y una exportación de la misma cohorte
DynamoDB por cada arranque. `tools/validar_integridad_final.py` cruza identificadores
uno a uno; comparar solo las cantidades no acredita integridad. Se registran
faltantes, inesperados y duplicados, incluso si los totales coinciden.
Los datos de ejemplo de tests no se utilizan como mediciones del prototipo.

## 5. Resultados

Se verificó localmente la corrección de colisiones y la reconstrucción de todos
los números en los casos de prueba indicados. Las lecturas conservan seq y el
cruce detecta huecos y duplicados. Los indicadores del dashboard con datos reales,
los resultados físicos de la barrera y las latencias están **No verificado**.
Rubén incorpora aquí los indicadores obtenidos del prototipo después de las
mediciones, incluyendo su interpretación para la decisión del usuario.

## 6. Atención de observaciones de la Práctica 4 — RF19

Esta matriz integra las diez observaciones del plan; una acción propuesta no se
presenta como realizada. Las evidencias históricas no sustituyen la validación final.

| # | Observación | Acción y responsable | Evidencia requerida | Estado al 5/12 |
|---|---|---|---|---|
| 1 | Buzzer conectado directamente al GPIO26 | Alejandro: montaje con transistor y resistencia de base, circuito y fotos | Circuito final y fotografía verificable | No verificado |
| 2 | Rol IAM de almacenamiento expresado con dudas | Alejandro: consultar el rol real de cada Lambda y documentar permisos concretos | Capturas de configuración y tabla IAM | No verificado |
| 3 | Segunda lengua de Alexa sin confirmar | Rubén: revisar Language Settings; quitarla o versionar el modelo correspondiente | Captura del build y JSON | No verificado |
| 4 | Insuficientes repeticiones Edge/Nube/reconexión | Alejandro: Edge; Rubén: Nube; Luciana: reconexión; 10 por escenario | CSV con muestras, media y máximo y logs/videos | Plantilla creada; medición No verificado |
| 5 | Voz durante corte de red, alarma sin red y apagado de voz a 30 s no ensayados | Rubén: voz y apagado; Luciana: funcionamiento sin red; 10 repeticiones | Logs, CSV y video | No verificado |
| 6 | P-A3 sin ejecutar; LU-03 sin captura | Alejandro: Thing de prueba; Luciana: recopilar captura LU-03 | Capturas DynamoDB y CloudWatch | No verificado |
| 7 | PIR y voz-servo tomados de P3 | Rubén: repetir en montaje final | CSV y evidencia del montaje | No verificado |
| 8 | Mediciones realizadas el día de entrega | Los tres: medir el martes 8; Luciana integra evidencia fechada | Logs, videos y fechas del repositorio | Planificado; ejecución No verificado |
| 9 | Commits desbalanceados | Rubén: reportes y prueba propia; cada integrante usa su cuenta | Historial real de GitHub | No verificado en la entrega final |
| 10 | Defensa debe cubrir todas las capas | Los tres: sesión cruzada el miércoles 9 | Ensayo y defensa individual | Planificado; ejecución No verificado |

## 7. Conclusiones

Separar sensor, regla local y almacenamiento permite verificar cada responsabilidad.
La corrección de `corte#` elimina las colisiones entre números de corte del mismo
segundo en los casos ensayados; seq facilita medir integridad de publicaciones.
El histórico reconstruido conserva identificadores y estado final, no las horas
individuales que el dispositivo no envió. Las conclusiones físicas y las decisiones
derivadas de reportes deben apoyarse en los ensayos y datos del prototipo.

## 8. Recomendaciones

Medir una sesión por arranque, conservar todos los identificadores y no sustituir
faltantes por estimaciones. Verificar el circuito del buzzer y la calibración antes
del ensayo prolongado. Revisar reintentos y timeout con el mayor salto de contador
esperado; la secuencia no sustituye una cola durable de eventos. Para preservar
horas individuales durante desconexiones, una evolución requiere eventos locales
persistentes, no solo el estado acumulado del Shadow.

### Costo ampliado

Registrar antes de la entrega los precios vigentes y el uso efectivo en us-east-2.
El costo medido está **No verificado** en esta versión. La ampliación de reportes
se calcula como: invocaciones de `vigilante-reportes` × precio por invocación,
más GB-segundo de ejecución × tarifa de cómputo, unidades de lectura de DynamoDB
× tarifa, transferencia de datos facturable y alojamiento de la página.
Un dashboard abierto con actualización cada 30 s realiza 120 ciclos por hora;
el número de consultas por ciclo y las páginas de DynamoDB determinan las operaciones reales.
Se debe medir el consumo y justificar las tarifas/créditos de la cuenta, evitando
declarar costo cero sin consultar facturación. Los cortes reconstruidos agregan
una escritura por identificador, incluso cuando llegan en un mismo reporte.

## 9. Anexos

- [Aporte técnico de Luciana y diagramas](APORTE_LUCIANA_FINAL.md).
- [Plantilla de mediciones ampliada](anexos/final/lu-plan-mediciones-final.csv).
- [Plantilla inicial de la barrera](anexos/final/lu-mediciones-laser.csv).
- [Pruebas de almacenamiento y cruce](anexos/final/lu-pruebas-almacenamiento.txt).
- [Prueba de la regla láser](anexos/final/lu-pruebas-laser-trip.txt).
- [Suites C++ con verificación de seq](anexos/final/lu-pruebas-firmware-seq.txt).
- [Código del cruce por identificador](../tools/validar_integridad_final.py).
- [Modelo de datos y políticas](../aws/README.md).

Mediciones previstas: martes 8 de diciembre. Revisión cruzada y congelamiento:
miércoles 9 a las 22:00, hora de Bolivia. La entrega final requiere reemplazar los
estados No verificado únicamente cuando existan evidencias y revisar los enlaces
de fotos, videos, reportes y configuraciones que agreguen los otros integrantes.
