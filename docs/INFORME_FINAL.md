# Informe técnico — Proyecto Final: Vigilante Inteligente

**Carrera:** Ingeniería de Sistemas · **Asignatura:** SIS-234 (Internet de las Cosas) · **Gestión:** 2-2026
**Actividad:** Diseño, construcción e integración de un Sistema IoT completo: objeto inteligente configurable mediante portal cautivo, AWS (IoT Core, IoT Rules, Lambda y DynamoDB), Alexa y reportes para la toma de decisiones
**Fecha de entrega:** jueves 7 de enero de 2027, 17:45
**Repositorio:** <https://github.com/Alous12/Practica_3_IOT>

El Proyecto Final extiende el sistema de las Prácticas 3 y 4. Sus informes se conservan sin cambios en [`INFORME_P3.md`](INFORME_P3.md) y [`INFORME_P4.md`](INFORME_P4.md). Este documento describe el **sistema final completo**: incluye, actualizado, todo lo que exige la Práctica 4 (§4.2) y los agregados del Proyecto Final (§3.2 del enunciado). Donde un tema no cambió desde la P3 o la P4, se resume aquí y se enlaza el detalle.

| Integrante | GitHub | Responsabilidad principal en el Proyecto Final | Secciones |
|---|---|---|---|
| Alejandro Machaca | `alous12` | Caso de uso ampliado, circuito final, emisor láser y `lockdown()`, portal cautivo (RF16), configuración de AWS e IAM, despliegue de `vigilante-reportes` | 1.1, 1.2 (RF16, RF20–RF22), 2.1, 2.3, 2.4.1, 2.7, 2.10, 3.1.1, 3.2, ALE-* |
| Rubén Cordero | `Ruben-Cordero` | Receptor de la barrera (`BeamSensor`), skill de Alexa (23 intents), Lambda `vigilante-reportes` y dashboard (RF17, RF18) | 2.4.2, 2.5 (voz y reportes), 2.11, 2.12, 3.1.2, 3.3, 3.4, 5.2, RU-* |
| Luciana Leaño | `lucianaaaaaaa` | Requerimientos no funcionales, regla `LaserTripRule`, protección de ajustes al reconectar, `seq`, almacenamiento de `corte#`/`laser#`, integridad por identificador, plan de pruebas y tabla RF19 | 1.3, 2.2, 2.4.3, 2.6, 2.8, 2.9, 4, 6, LU-* |

Las secciones 4 (plan de pruebas), 5, 7 y 8 son compartidas: cada integrante mide y redacta lo de su capa, y los tres revisan el documento completo.

**Datos de la implementación final**

| Dato | Valor |
|---|---|
| Región de AWS | `us-east-2` (Ohio) |
| Objeto inteligente | Un ESP32 DevKit por sala: PIR HC-SR501 (GPIO 27), módulo LDR con LM393 (GPIO 34), servo MG90S (GPIO 25), buzzer activo (GPIO 26), láser KY-008 (GPIO 32) y LED de estado de la placa (GPIO 2) |
| Things | `vigilante-123456` (objeto real) y `vigilante-654321` (Thing de prueba, sin hardware) |
| Configuración de red | Portal cautivo con WiFiManager 2.0.17: punto de acceso `Vigilante-<código>` |
| Tablas de DynamoDB | `vigilante_vinculaciones` (P3) y `vigilante_historico` (P4, con TTL de 30 días) |
| Reglas de AWS IoT | `vigilante_lecturas`, `vigilante_eventos` (ampliada con `laser` y `cortes`) y `vigilante_deteccion` |
| Funciones Lambda | `vigilante-skill`, `vigilante-almacenamiento` y `vigilante-logica`; **`vigilante-reportes` creada manualmente el 9/12/2026**, con [código actualizado y estado Current](anexos/final/evidencias/Reportes-despliegue/codigo-actualizado.png); memoria 256 MB, timeout 10 s y rol `vigilante-reportes-role` confirmados; consulta real a DynamoDB validada con respuesta 200 y cortes 51–54; política IAM de Query en la tabla confirmada; Function URL y CORS verificados, y actualización del dashboard confirmada por la operadora en la sesión del 18/12/2026 |
| Skill | *Vigilante Inteligente* · invocación `vigilante inteligente` · `es-US` · **23 intents** (18 propios y 5 de Amazon) |
| Reportes | Dashboard orientado a vigilancia con 5 paneles: Protección, Aperturas a revisar (esperado: 0), Respuesta del vigilante, Barrera y exposición, y Calidad de datos. Filtros por dispositivo y fecha/hora; periodos sin lecturas identificados como sin evidencia. [Guía](../reportes/README.md), [25 comprobaciones locales](../reportes/tests/seguridad.test.cjs). Function URL y CORS verificados; capturas de las cinco pantallas en §5.2; actualidad medida en RU-R01: media 16,4 s y máximo 21 s (≤ 60 s) |

El ID de la cuenta de AWS, el Skill ID, la Function URL, los certificados y la contraseña del punto de acceso no se publican: en el repositorio aparecen como `<ACCOUNT_ID>` y la plantilla [`include/secrets.example.h`](../include/secrets.example.h). El endpoint de IoT tampoco está en el código ni en las configuraciones; solo figura en seis registros del monitor serie, que se conservan íntegros porque otros archivos verifican su huella SHA-256. No es una credencial: sin el certificado del *Thing* no permite conectarse.

**Cómo leer los resultados.** Un valor medido indica la fecha de la sesión y enlaza su evidencia en el repositorio. Las mediciones de la P4 se citan como **antecedente P4** y no se cuentan como verificación del sistema final, porque el montaje cambió. Un requerimiento que no se midió con el objeto físico figura como **No verificado**.

## Contenido

1. [Caso de uso y requerimientos](#1-caso-de-uso-y-requerimientos)
2. [Análisis y diseño](#2-análisis-y-diseño)
3. [Desarrollo e implementación](#3-desarrollo-e-implementación)
4. [Pruebas y validaciones](#4-pruebas-y-validaciones)
5. [Resultados](#5-resultados)
6. [Atención de observaciones de la Práctica 4 (RF19)](#6-atención-de-observaciones-de-la-práctica-4-rf19)
7. [Conclusiones](#7-conclusiones)
8. [Recomendaciones](#8-recomendaciones)
9. [Anexos](#9-anexos)

---

# 1. Caso de uso y requerimientos

## 1.1 Caso de uso final: una sala de museo con su vitrina

### Problema

Una sala de museo exhibe piezas de valor en vitrinas. El personal no puede vigilar cada sala todo el tiempo, y un guardia necesita saber tres cosas: si hay movimiento en la sala, si alguien cruza la entrada cuando está cerrada al público y cuándo ocurre más a menudo, para decidir dónde y a qué hora reforzar la vigilancia. El Vigilante Inteligente protege **una sala con su vitrina** y responde esas tres preguntas.

### Del sistema de la Práctica 4 al sistema final

En la P3 el objeto detectaba personas con un **PIR** y movía un **pestillo** (servo) solo por voz. En la P4 aprendió a decidir solo (modos `manual`, `automatico` y `bloqueo`), agregó un **buzzer** como alarma, la regla de la Nube que bloquea ante exceso de detecciones y el **histórico** en DynamoDB. El Proyecto Final completa el sistema con:

| Agregado | Para qué | Dónde corre | RF |
|---|---|---|---|
| **Láser KY-008** (actuador, emisor) | Armar o desarmar la barrera, también por voz | Firmware `LaserEmitter`; Shadow `laser` | RF22 |
| **Módulo LDR con LM393** (sensor, receptor) | Detectar y contar cada corte del haz en la entrada de la sala | Firmware `BeamSensor`; Shadow `barrera`, `cortes`, `ultimo_corte` | RF20 |
| **Regla del Edge `LaserTripRule`** | Un corte en `automatico` o `bloqueo` pasa a `bloqueo`, cierra la puerta de la sala y enciende la alarma, también sin Internet | Firmware | RF21 |
| **Portal cautivo con WiFiManager** y LED de estado | Configurar la red WiFi del museo sin reprogramar; el portal se reabre solo si la red guardada no responde al encender | Firmware `WifiPortal` | RF16 |
| **Identificador `seq` por publicación** y clave única de cada corte | Medir la integridad del almacenamiento por identificador, no por conteo | Firmware y `vigilante-almacenamiento` | RNF6 |
| **Lambda `vigilante-reportes` y dashboard** | Indicadores con datos reales para decidir; filtros por *Thing* y fechas | Nube + navegador | RF17, RF18 |

### Por qué dos sensores

Los dos sensores responden preguntas distintas, y ninguno reemplaza al otro:

- **PIR (movimiento).** Alguien se mueve dentro de la sala, cerca de la vitrina. En un museo abierto es normal; solo es sospechoso cuando se repite mucho en poco tiempo (regla de la Nube) o cuando la sala está en `bloqueo`.
- **Barrera láser (cruce de la entrada).** El haz va **directo del láser a la LDR, de un lado al otro de la entrada**. Cortarlo significa que alguien cruzó la puerta. En `manual` (sala abierta al público) solo se cuenta. En `automatico` o `bloqueo` (sala cerrada) nadie debería entrar: el objeto cierra la puerta y enciende la alarma desde el Edge, sin esperar a la Nube.

### Cantidad de objetos inteligentes

Se usa **un objeto inteligente por sala**. En la maqueta, todos los sensores y actuadores están alrededor de la misma sala, y la regla de la barrera necesita el modo, la puerta y el buzzer en el mismo ciclo del `loop()` para reaccionar en menos de 1 s y sin red. Dividirlo en dos ESP32 obligaría a coordinar el bloqueo a través de la Nube, que en la P4 tardó entre 0,525 y 0,603 s y no funciona sin Internet. Un museo con varias salas usa un *Thing* por sala con el mismo firmware: cada uno tiene su código de vinculación y el dashboard filtra por *Thing*.

### Sensores, actuadores y elementos locales

| Tipo | Componente | Cant. | Atributo del Shadow | Por qué este y no otro |
|---|---|:-:|---|---|
| Sensor | PIR HC-SR501 | 1 | `movimiento`, `detecciones`, `ultima_deteccion`, `sensor_listo` | Detecta personas a 3 m sin contacto y en un cono de ~110° (P3) |
| Sensor | Módulo LDR con comparador LM393 | 1 | `barrera`, `cortes`, `ultimo_corte` | Salida digital con umbral ajustable por potenciómetro: el ESP32 no calibra nada en software |
| Actuador | Servo MG90S | 1 | `puerta` | Mueve la puerta de la sala: el brazo del servo va unido a la hoja. Dos posiciones, abierta y cerrada |
| Actuador | Buzzer activo | 1 | `alarma` | Alarma audible intermitente, se apaga sola a los 30 s (P4) |
| Actuador | Láser KY-008 | 1 | `laser` | Emisor de la barrera; se arma y desarma por voz |
| Indicador local | LED azul de la placa | 1 | — | Estado de la red: portal abierto, sin red o conectado |

### Restricciones del enunciado

| Restricción | Cómo se cumple |
|---|---|
| LEDs no como únicos actuadores | Hay tres actuadores reales: servo, buzzer y láser. El LED de la placa es solo un indicador de estado |
| Ultrasónico solo si se justifica | No se usa: no se mide ninguna distancia ni nivel |
| Actuadores a ≤ 12 V DC | Servo y PIR a 6 V (4 × AA); buzzer, láser y LDR a 3,3 V. Nada se conecta a 220 V |
| Vinculación usuario ↔ *Thing* | Sin cambios desde la P3: código de 6 dígitos, tabla `vigilante_vinculaciones` (§2.11) |
| Toda interacción pasa por el Shadow | Alexa y la Nube solo escriben `desired`; el ESP32 solo escribe `reported` y borra claves de `desired` con `null` |

### Alternativas consideradas para la barrera

| Alternativa | Por qué no se eligió |
|---|---|
| Sensor ultrasónico en la entrada | La consigna lo restringe y mide distancia, no el cruce de una línea |
| Segundo PIR en la entrada | No distingue a quien cruza la puerta de quien pasa cerca, y tarda unos 6 s en rearmarse |
| Fotodiodo o LDR suelta en el ADC | Exige calibrar el umbral en el firmware y cambia con la luz de la sala; el LM393 lo resuelve con un potenciómetro |
| Barrera infrarroja comercial | Más cara y suele trabajar a 12 V con salida de relé; el láser visible además disuade y se alinea a simple vista |

## 1.2 Requerimientos funcionales

Se mantienen **RF1 a RF14** de las Prácticas 3 y 4, aplicados ahora a todos los sensores y actuadores. **RF15** (diseño de reportes) se reemplaza por **RF17**. **RF16 a RF19** son del enunciado y **RF20 a RF22** son propios del caso de uso. "Prueba automática" significa una prueba de código con dobles de hardware o de AWS; no acredita por sí sola el funcionamiento en el montaje.

| RF | Comportamiento requerido | Implementación | Verificación |
|---|---|---|---|
| RF1 | Capturar movimiento (PIR) | [`PirSensor`](../src/sensors/PirSensor.cpp): calentamiento de 60 s, filtro de 50 ms, conteo de flancos | `test_firmware.cpp`, `test_hardware.cpp`; RU-P01 |
| RF2 | Publicar en `reported` el estado de todos los sensores y actuadores, por evento y cada 60 s | [`SmartObject::collectState()` y `publishState()`](../src/app/SmartObject.cpp) | `test_firmware.cpp`, `test_laser.cpp` (tamaño del reporte); LU-I01 |
| RF3 | Aplicar el `delta` y confirmar en `reported` | `ShadowClient::handleMessage()`, `SmartObject::handleDelta()` | Pruebas C++ de delta y reconexión; LU-R01 |
| RF4 | Responder por voz sobre el movimiento del *Thing* vinculado | `MotionQueryHandler` | `test_skill.py`; guion del simulador (§4.5) |
| RF5 | Ejecutar por voz los comandos de puerta, alarma y láser mediante `desired` | `DoorCommandHandler`, `AlarmCommandHandler`, `LaserCommandHandler` | `test_skill.py`, `test_alarma.py`, `test_laser.py`; RU-V01, RU-V02 |
| RF6 | Consultar por voz puerta, alarma y barrera | `DoorStatusHandler`, `AlarmStatusHandler`, `BeamStatusHandler` | Pruebas de la skill; §4.5 |
| RF7 | Vincular un *Thing* y conservar la vinculación | `LinkRepository`, tabla `vigilante_vinculaciones` | `test_skill.py`; §4.5 |
| RF8 | Resolver el *Thing* en cada solicitud | `LinkedThingInterceptor` | `test_skill.py`, `test_guion_alexa.py` |
| RF9 | Verificar que el *Thing* exista; cambiar o eliminar el vínculo | `DeviceGateway.thing_exists()`, `LinkDeviceHandler`, `UnlinkDeviceHandler` | `test_skill.py`; §4.5 |
| RF10 | Reglas de AWS IoT que invoquen procesamiento y almacenamiento | [`aws/iot-rules/`](../aws/iot-rules/) | ALE-PA3, LU-I01 |
| RF11 | Validar, enriquecer y almacenar lecturas | `reading_records()`, `clean()`, `base_record()` | `test_storage.py`; LU-L07 |
| RF12 | Guardar los cambios de actuadores con su origen (`voz`, `edge`, `nube`, `inicio`) | `event_records()`: `puerta#`, `modo#`, `alarma#`, `laser#` con `anterior` y `origen` | `test_storage.py`; ALE-PA3 |
| RF13 | Control automático: Edge (`AutoLockRule`, `AlarmRule`, `LaserTripRule`) y Nube (`vigilante-logica`) | §2.6 | Pruebas C++; ALE-E01/E02, ALE-L01/L02, RU-N01 |
| RF14 | Modo y parámetros consultables y modificables por voz | `OperatingMode`, `IntSetting`, `SettingCommandHandler` | `test_modos.py`; §4.5 |
| **RF16** | Conectarse a una red WiFi elegida en un **portal cautivo** (WiFiManager). Sin red guardada, o si la guardada no responde al encender, el objeto abre el punto de acceso `Vigilante-<código>` con un portal para elegir SSID y contraseña. Las credenciales **persisten** en la NVS. Para **volver a abrir el portal sin reprogramar**, se apaga la red guardada (router o *hotspot*) y se reinicia el objeto: al no encontrarla, abre el portal. El portal muestra el código de vinculación (parámetro propio, solo lectura) | [`WifiPortal`](../src/net/WifiPortal.cpp) | ALE-W01 a ALE-W03 |
| **RF17** | **Reportes implementados con datos reales** de DynamoDB, orientados a vigilancia, **filtro por Thing y rango de fecha y hora** | [`reportes/index.html`](../reportes/index.html): 5 pantallas (§2.12) | [25 comprobaciones del dashboard](../reportes/tests/seguridad.test.cjs), `test_reportes.py`; RU-R01 (media 16,4 s, máximo 21 s) y capturas con datos reales (§5.2) |
| **RF18** | **Flujo de datos documentado y automatizado** de DynamoDB a los reportes, con su frecuencia de actualización | [`vigilante-reportes`](../lambda-reportes/lambda_function.py) (solo `Query`) + Function URL; el dashboard consulta **cada 30 s**. Plan B: [`exportar_reportes.py`](../lambda-reportes/exportar_reportes.py) | `test_reportes.py`; RU-R01 |
| **RF19** | Atender las observaciones de la revisión de la P4 | Tabla del §6 | §6 |
| **RF20** | Con el láser encendido, cada corte del haz de al menos **30 ms** se cuenta (`cortes` + 1), se fecha (`ultimo_corte`) y se reporta como evento (`barrera: cortada`) | [`BeamSensor`](../src/sensors/BeamSensor.cpp) | [`test_beam.cpp`](../test/ruben/test_beam.cpp); LU-L02, LU-L03, LU-L04 |
| **RF21** | En `automatico` o `bloqueo`, un corte pasa el objeto a `bloqueo`, cierra la puerta y enciende la alarma **desde el Edge en ≤ 1 s, también sin conexión**. En `manual` solo se registra | [`LaserTripRule`](../src/rules/LaserTripRule.cpp), [`OperatingMode::lockdown()`](../src/settings/OperatingMode.cpp) | [`test_laser_trip.cpp`](../test/luciana/test_laser_trip.cpp); ALE-L01, ALE-L02, LU-L05 |
| **RF22** | Desde Alexa se **enciende y apaga el láser** y se **consulta el estado de la barrera** (libre, cortada o inactiva; cuántos cortes y hace cuánto el último); la orden se confirma en ≤ 3 s | `TurnOnLaserHandler`, `TurnOffLaserHandler`, `BeamStatusHandler` | [`test_laser.py`](../lambda/tests/test_laser.py); RU-V01 |

## 1.3 Requerimientos no funcionales

Cada tiempo se mide **al menos 10 veces con el objeto físico** y se informan la **media y el máximo**. La integridad se mide **por identificador** (`seq` de cada publicación y número de cada corte). Las evidencias se suben a [`docs/anexos/final/`](anexos/final/).

| ID | Atributo y valor declarado | Método de medición | Prueba |
|---|---|---|---|
| RNF1 | **Estabilidad prolongada:** el sistema completo (objeto, reglas, skill, almacenamiento y dashboard) opera **≥ 60 min** sin reinicios ni bloqueos, y los datos de ese periodo se ven en los reportes | `uptime_s` creciente y `[Vigilante] Reinicio` una sola vez en el monitor serie; `seq` sin huecos; pantalla Calidad de datos del dashboard sin reinicios ni huecos en el rango | LU-L08 |
| RNF2 | Detección del PIR ≥ 95 % a 11 cm, el espacio disponible frente al sensor en la maqueta; 0 falsos positivos en 10 min | 20 pasadas a 11 cm en el montaje final; 10 min sin presencia | RU-P01 |
| RNF3 | Respuesta a la voz ≤ 3 s (puerta, alarma y láser) | `latencia_ms` de los logs `comando_*` de CloudWatch para el sondeo de confirmación Shadow; observación física de la operadora y monitor UART para verificar el cambio. El tiempo físico total de voz a efecto no se cuantifica con este método | RU-V01, RU-V02 |
| RNF4 | Reporte por evento ≤ 1 s; latido cada 60 ± 1 s | Monitor serie con marca de tiempo (`monitor_filters = time`) | LU-L08 |
| RNF5 | Reconexión ≤ 30 s desde que vuelve la red, con el `desired` pendiente aplicado | Desactivar la radio WiFi por USB al menos 60 s, dar una orden por voz durante el corte y restaurar la radio; router encendido | LU-R01 |
| RNF6 | Integridad del almacenamiento: ≥ 99 % de las publicaciones guardadas, cruzando `seq` uno a uno; **100 %** de los cortes (`corte#`) sin faltantes ni duplicados; 100 % de los valores inválidos descartados | [`tools/validar_integridad_final.py`](../tools/validar_integridad_final.py) sobre el monitor serie y la exportación de DynamoDB de la misma sesión | LU-I01, LU-L03, LU-L07 |
| RNF7 | Latencia de almacenamiento ≤ 5 s desde la publicación hasta el log `guardado` | `publicado_ms` UTC NTP del ESP32 frente a `@timestamp` del log posterior a `PutItem`, cruzados por seq y clave; incertidumbre de sincronización sin cuantificar | [LU-I01](anexos/final/evidencias/LU-I01-latencia-completa/README.md) |
| RNF8 | Respuesta del Edge ≤ 1 s: PIR → cierre o primer pitido; **corte del haz → primer pitido e inicio del giro del servo** | Monitor serie con la hora del PC en cada línea (milisegundos): del estímulo (`[Barrera] Corte detectado` o `[PIR] Movimiento detectado`) a la orden del firmware (`[Puerta] Cerrando` o `[Alarma] Encendida`). Mide el momento de la orden, no el recorrido físico del actuador | ALE-E01, ALE-E02, ALE-L01, ALE-L02 |
| RNF9 | Respuesta de la Nube ≤ 5 s de la detección que completa el umbral al primer pitido | Intervalo UART de tercera detección a orden de alarma, con atribución contrastada en CloudWatch; sonido confirmado por la operadora, tiempo acústico sin cuantificar | RU-N01 |
| RNF10 | **Operación sin conexión:** cierre, alarma, bloqueo por la barrera y apagado a los 30 s funcionan sin red; al volver se reporta el estado local con `origen: edge` | Desactivar la radio WiFi del ESP32 por USB con `w`, provocar cada efecto y restaurar con `r`; router encendido | LU-A01, LU-L05 |
| RNF11 | **Costo** < USD 1 al mes por objeto, **incluidos el acceso a datos y la herramienta de reportes** | Cálculo con precios de lista y captura de facturación (§4.6) | ALE-C01 |
| RNF12 | **Configuración de red:** red nueva configurada en ≤ 2 min; con contraseña incorrecta el portal sigue disponible; con la red guardada caída, el portal abre en ≤ 15 s y la barrera sigue contando los cortes; como el objeto arranca en `manual`, en ese estado no bloquea | Monitor serie con marca de tiempo: `[Portal] Abierto` → `[WiFi] Conectado` | ALE-W01 a ALE-W03 |
| RNF13 | **Actualidad de los reportes:** un dato es visible en el dashboard ≤ 60 s después de quedar en DynamoDB (refresco de 30 s + consulta) | `fecha` del registro frente a la hora "Actualizado …" en que aparece en pantalla | RU-R01 |
| RNF14 | **Barrera sin falsos cortes:** 0 cortes en 10 min sin cruzar, con la luz de la sala encendida; 20 de 20 cruces detectados, uno por cruce | Monitor serie | LU-L02, LU-L04 |

**Frecuencia de reporte y ubicación de la lógica.** Los cambios (movimiento, corte, actuadores) se publican al instante, con 500 ms mínimo entre publicaciones; el latido completo es cada 60 s. Un latido más frecuente multiplicaría el costo sin mejorar la respuesta, porque los eventos ya se publican al instante (§4.6). Lo que debe pasar ya y sin red (cerrar, sonar, bloquear por la barrera) corre en el Edge; lo que depende del histórico (exceso de detecciones en una ventana) corre en la Nube.

**Seguridad y calidad.** Certificados, clave privada y contraseña del portal fuera de Git; mínimo privilegio en la política del certificado, en el rol de cada Lambda y en el acceso de los reportes (§3.2.4). Firmware orientado a objetos; Lambdas funcionales y separadas por responsabilidad; integración continua en cada *push*.

---

# 2. Análisis y diseño

## 2.1 Diagrama de bloques del objeto inteligente

```mermaid
flowchart LR
    subgraph POW["Alimentación"]
        USB["USB<br/>5 V"]
        BAT["Porta pilas 4 × AA<br/>6 V"]
    end

    subgraph IN["Entradas"]
        PIR["PIR HC-SR501<br/>GPIO 27"]
        LDR["Módulo LDR + LM393 (DO)<br/>GPIO 34"]
    end

    subgraph ESP["ESP32 DevKit (firmware src/)"]
        direction TB
        SENS["PirSensor · BeamSensor"]
        ACT["DoorLock · Buzzer · LaserEmitter"]
        SET["OperatingMode · IntSetting × 2"]
        RULES["AutoLockRule · LaserTripRule · AlarmRule<br/>reglas del Edge"]
        SO["SmartObject<br/>orquestador"]
        NET["WifiPortal (WiFiManager) · ShadowClient · TimeSync"]
        SENS --> SO
        SO --> ACT
        SET --> SO
        RULES <--> SO
        SO <--> NET
    end

    subgraph OUT["Salidas"]
        SERVO["Servo MG90S<br/>GPIO 25"]
        BUZ["Buzzer activo<br/>GPIO 26"]
        LAS["Láser KY-008<br/>GPIO 32"]
        LED["LED de estado<br/>GPIO 2"]
    end

    CLOUD[("AWS IoT Core<br/>Device Shadow")]
    PHONE["Teléfono del usuario<br/>portal 192.168.4.1"]

    USB -->|"5 V"| ESP
    BAT -->|"6 V"| PIR
    BAT -->|"6 V"| SERVO
    PIR --> SENS
    LDR --> SENS
    ACT --> SERVO
    ACT --> BUZ
    ACT --> LAS
    NET --> LED
    LAS -. "haz directo en la entrada" .-> LDR
    NET <-->|"MQTT/TLS 8883"| CLOUD
    PHONE -. "WiFi del punto de acceso" .-> NET
```

*Figura 2.1.1 — Bloques del objeto inteligente final. El haz del láser cruza la entrada de la sala y llega directo a la LDR.*

| Bloque | Componentes | Responsabilidad |
|---|---|---|
| Alimentación | USB (5 V) y porta pilas 4 × AA (6 V), con tierra común | El USB alimenta el ESP32, que da 3,3 V a la LDR y, desde sus GPIO, al buzzer y al láser; las pilas alimentan el servo y el PIR, para que los picos del servo no reinicien el ESP32 |
| Sensado | `PirSensor`, `BeamSensor` | Convierten las señales digitales en `movimiento`/`detecciones` y en `barrera`/`cortes`, con filtro de rebote y espera de estabilización |
| Actuación | `DoorLock`, `Buzzer`, `LaserEmitter` | Cada uno es dueño de una clave del Shadow (`puerta`, `alarma`, `laser`), valida el `desired` y reporta su estado |
| Configuración | `OperatingMode`, `IntSetting` × 2 | `modo`, `max_detecciones`, `ventana_min`, con los mismos rangos que la skill |
| Lógica del Edge | `AutoLockRule`, `LaserTripRule`, `AlarmRule` | Cerrar, bloquear y hacer sonar o apagar la alarma **sin depender de la red** |
| Orquestación | `SmartObject` | En cada vuelta: actuadores → sensores → reglas → publicación por evento o por latido |
| Comunicación | `WifiPortal`, `HoldButton`, `ShadowClient`, `TimeSync` | Portal cautivo y reconexión WiFi, MQTT/TLS con el Shadow, hora NTP, LED de estado |

## 2.2 Arquitectura del sistema

```mermaid
flowchart LR
    U(["Usuario / guardia"])
    AX["Skill de Alexa<br/>(simulador de pruebas)"]
    SK["Lambda vigilante-skill"]
    V[("DynamoDB<br/>vigilante_vinculaciones")]
    subgraph IOT["AWS IoT Core"]
        SH[("Device Shadow<br/>desired / reported")]
        RL{{"vigilante_lecturas"}}
        RE{{"vigilante_eventos"}}
        RD{{"vigilante_deteccion"}}
    end
    AL["Lambda vigilante-almacenamiento"]
    LN["Lambda vigilante-logica"]
    H[("DynamoDB<br/>vigilante_historico")]
    RP["Lambda vigilante-reportes<br/>(solo Query)"]
    FU["Function URL<br/>CORS: solo GET"]
    DB["Dashboard<br/>reportes/index.html"]
    PC["Portal cautivo<br/>(WiFiManager)"]
    ESP["ESP32: PIR, LDR, servo, buzzer, láser<br/>reglas del Edge · MQTT/TLS"]

    U -- "voz / texto" --> AX
    AX -- "intent + userId" --> SK
    SK <--> V
    SK -- "Get / UpdateThingShadow" --> SH
    U -. "configura WiFi" .-> PC
    PC -. "SSID y contraseña" .-> ESP
    ESP -- "reported" --> SH
    SH -- "delta / get accepted" --> ESP
    SH -- "update/accepted" --> RL
    SH -- "update/documents" --> RE
    SH -- "update/documents" --> RD
    RL --> AL
    RE --> AL
    AL -- "PutItem" --> H
    RD --> LN
    LN -- "Query" --> H
    LN -- "desired (bloqueo)" --> SH
    H -- "Query" --> RP
    RP --> FU
    FU -- "JSON cada 30 s" --> DB
    U -- "consulta" --> DB
```

*Figura 2.2.1 — Arquitectura del sistema final, reconstruida a partir del firmware, el SQL de las reglas y las cuatro Lambdas del repositorio. Todos los recursos están en `us-east-2`.*

- **Toda interacción con el objeto pasa por el Shadow.** La skill y `vigilante-logica` escriben `desired`; el ESP32 escribe `reported`. Ninguna Lambda toca un GPIO.
- **Cuatro Lambdas, una responsabilidad cada una:** traducir voz (`vigilante-skill`), guardar (`vigilante-almacenamiento`), decidir el bloqueo por exceso de detecciones (`vigilante-logica`) y servir los reportes en solo lectura (`vigilante-reportes`). Cada una tiene solo los permisos de su tarea (§3.2.4).
- **Dos tablas:** `vigilante_vinculaciones` (a quién pertenece cada *Thing*) y `vigilante_historico` (lecturas y eventos por *Thing*, con TTL de 30 días).
- **El dashboard nunca ve credenciales de AWS:** solo conoce la Function URL, que responde JSON de solo lectura.

## 2.3 Diagrama de circuito

### Componentes

| Cant. | Componente | Especificación relevante |
|---|---|---|
| 1 | ESP32 DevKit (30 pines) | Lógica de 3,3 V; alimentado por USB |
| 1 | PIR HC-SR501 | 4,5–20 V; salida digital de 3,3 V; jumper en L; Tx al mínimo |
| 1 | Microservo posicional MG90S, etiqueta Tower Pro | Engranajes metálicos; 4,8–6 V según la [ficha del modelo](https://www.electronicoscaldas.com/datasheet/MG90S_Tower-Pro.pdf). Identificación por la etiqueta del componente fotografiado |
| 1 | Buzzer activo de dos terminales | Oscilador interno: suena con un nivel alto, directo desde el GPIO 26. Marca, modelo y voltaje nominal de la unidad fotografiada no legibles |
| 1 | Láser KY-008 (HW-493) | Módulo con su resistencia; pin S = alimentación del diodo |
| 1 | Módulo LDR con comparador LM393 | 3,3–5 V; salida DO digital; potenciómetro de umbral |
| 1 | Porta pilas 4 × AA | 6 V para el servo y el PIR |
| 1 | Protoboard de 830 puntos y cables Dupont | — |

Identificación fotográfica del 16/12/2026: en el [servo del montaje](anexos/final/evidencias/Identificacion-componentes/servo-MG90S.png) se lee **Tower Pro MG90S**. El [zumbador fotografiado](anexos/final/evidencias/Identificacion-componentes/zumbador-dos-terminales.png) tiene dos terminales y marca de polaridad positiva; su etiqueta no permite confirmar marca, modelo ni voltaje nominal. El tipo activo corresponde a la configuración `BUZZER_ACTIVE = 1` de [`include/config.h`](../include/config.h).

### Conexiones

| Componente | Terminal | Conexión |
|---|---|---|
| Porta pilas | + / − | Riel + (6 V) / riel − (GND común) |
| ESP32 | GND / USB | Riel − / cargador o computadora |
| PIR | VCC / OUT / GND | Riel + (6 V) / **GPIO 27** / riel − |
| Servo | Rojo / naranja / marrón | Riel + (6 V) / **GPIO 25** / riel − |
| Buzzer | + / − | **GPIO 26** / riel − |
| Láser KY-008 | S / − / pin del medio | **GPIO 32** / riel − / sin conectar |
| Módulo LDR | VCC / GND / DO | **3V3** (no 5 V) / riel − / **GPIO 34** |
| LED de estado | — | LED azul de la placa (GPIO 2), sin cableado |

Los pines están en [`include/config.h`](../include/config.h): `PIR_PIN 27`, `SERVO_PIN 25`, `BUZZER_PIN 26`, `LASER_PIN 32`, `BEAM_PIN 34` y `STATUS_LED_PIN 2`.

![Diagrama de conexiones del sistema final](anexos/final/circuito-final.png)

*Figura 2.3.1 — Diagrama de conexiones del sistema final, por terminal. Vista del montaje, pines del ESP32 y contenido de cada riel. [Versión vectorial (SVG)](anexos/final/circuito-final.svg).*

El diagrama indica a qué terminal va cada cable. En la maqueta, los cables Dupont llegan directo a los pines del ESP32.

### Maqueta construida

La maqueta representa un museo de arte a escala: una entrada con escalinata y puerta, una sala abierta por atrás con la vitrina en el centro y cuadros en las paredes, y un cuarto lateral techado que guarda la electrónica.

![Sala del museo con la vitrina, la puerta y el PIR](anexos/final/montaje-final.jpg)

*Figura 2.3.2 — Prototipo final: sala con la vitrina, la puerta al fondo y el PIR en la pared derecha. El cuarto de la derecha guarda la electrónica.*

| Parte | Foto | Qué se ve |
|---|---|---|
| Fachada | ![Fachada](anexos/final/maqueta-frente.jpg) | Entrada del museo con la puerta que mueve el servo; a la izquierda sale el cable USB del ESP32 |
| Costado | ![Costado](anexos/final/maqueta-lateral.jpg) | Cuarto lateral de la electrónica, con la salida del cable USB |
| Electrónica | ![Electrónica](anexos/final/maqueta-electronica.jpg) | Interior del cuarto lateral: porta pilas, protoboard, ESP32 y buzzer. La foto se tomó con el circuito apagado, por eso falta una de las 4 pilas |
| Puerta | ![Servo y puerta](anexos/final/maqueta-servo-puerta.jpg) | Brazo del servo unido a la hoja de la puerta |
| Receptor de la barrera | ![Módulo LDR](anexos/final/maqueta-barrera-ldr.jpg) | Módulo LDR fijado al piso detrás de la pared lateral, junto a la entrada, con sus tres cables (VCC, GND y DO) |
| Interior | ![Interior](anexos/final/maqueta-interior.jpg) | Vista desde arriba: vitrina, abertura de la LDR a ras del piso (arriba) y PIR montado detrás de la pared (abajo) |

Las luces de la sala y los autos son decoración: el ESP32 no controla las luces y no forman parte del circuito.

### Justificación de las conexiones nuevas

- **Buzzer directo al GPIO 26.** El buzzer activo lleva su propio oscilador: suena con un nivel alto continuo y se conecta sin componentes externos, + al GPIO 26 y − a GND. Es el mismo montaje de la P4 y funcionó en los ensayos del sistema final: diez alarmas sin red (LU-A01), diez por voz (RU-V03) y la sesión de una hora sin reinicios (LU-L08).
- **Láser en el GPIO 32.** Admite salida, no es pin de arranque (0, 2, 5, 12, 15) ni de la flash (6–11). En el KY-008 el pin S alimenta el diodo a través de la resistencia del módulo, así que el GPIO entrega la corriente del láser.
- **LDR en el GPIO 34, alimentada a 3V3.** El GPIO 34 es solo de entrada y no tiene pull-up interno; el módulo trae el suyo. Alimentado a 3,3 V, el comparador entrega como máximo 3,3 V en DO, el nivel que tolera el ESP32: no hace falta divisor. A 5 V entregaría 5 V y dañaría el pin.
- **LED de la placa (GPIO 2).** Ya está soldado, así que indica el estado sin cables nuevos. El GPIO 2 es pin de arranque, pero solo se usa como salida después del arranque y no lleva nada conectado por fuera.
- **Recorrido del haz.** El láser y la LDR van enfrentados, uno a cada lado de la entrada de la sala, y el haz llega **directo**, sin espejos. Quien cruza la puerta lo corta. El potenciómetro se ajusta para que el LED DO del módulo se encienda con el láser y se apague al tapar el haz.
- **Seguridad.** Todo trabaja a 6 V como máximo, con tierra común. El láser KY-008 es de baja potencia, pero el haz se mantiene cerca del piso, en la entrada, por debajo de la altura de los ojos.

## 2.4 Diagramas de clases

### 2.4.1 Objeto inteligente (firmware)

El firmware ([`src/`](../src/)) se organiza en capas. Las interfaces del núcleo (`core/`) separan hardware, lógica y red, y `SmartObject` las une sin conocer ninguna clase concreta. Las clases del Proyecto Final entraron por las mismas interfaces: `LaserEmitter` es un `Actuator` más, `BeamSensor` un `Sensor` más y `LaserTripRule` una `ControlRule` más. `WifiPortal` reemplazó a `WifiConnection` y `HoldButton` es la entrada local nueva.

```mermaid
classDiagram
    direction LR
    class Sensor {
        <<interface>>
        +begin()*
        +update(nowMs)* bool
        +report(reported)*
    }
    class Actuator {
        <<interface>>
        +key()* const char*
        +begin()*
        +loop(nowMs)*
        +applyDesired(value)* bool
        +report(reported)*
    }
    class Setting {
        <<interface>>
        +key()* const char*
        +applyDesired(value)* bool
        +report(reported)*
    }
    class ControlRule {
        <<interface>>
        +evaluate(reported)* bool
        +clearDesired(desired)*
    }
    class ShadowPort {
        <<interface>>
        +connected()* bool
        +publicationPending() bool
        +publishUpdate(reported, desired) bool
        +onDelta(handler)*
        +onConnected(handler)*
    }
    class SmartObject {
        -sensors_ / actuators_ / settings_ / rules_
        -pendingDesired_ : JsonDocument
        -origin_ : String
        -nextSeq_ : uint64
        +addSensor() addActuator() addSetting() addRule()
        +begin()
        +loop(nowMs)
        -handleDelta(delta)
        -collectState(reported, nowMs)
        -publishState(nowMs)
    }
    class PirSensor {
        +motion() bool
        +motionStarted() bool
    }
    class BeamSensor {
        -debounceMs_ = 30
        -settleMs_ = 200
        +cutStarted() bool
        +cuts() uint32
    }
    class DoorLock {
        +isClosed() bool
        +close() bool
    }
    class Buzzer {
        +turnOn() bool
        +turnOff() bool
        +isOn() bool
        +onSinceMs()
    }
    class LaserEmitter {
        +turnOn() bool
        +turnOff() bool
        +isOn() bool
        +onSinceMs()
    }
    class OperatingMode {
        +value() const char*
        +autoLockEnabled() bool
        +lockdown() bool
    }
    class IntSetting
    class AutoLockRule
    class AlarmRule
    class LaserTripRule
    class UsbDoorRule {
        +submit(command)
    }
    class PendingPublication {
        +begin(token, payload) bool
        +due(now, retryMs) bool
        +accept(token) bool
        +reject(token, code) bool
    }
    class WifiPortal {
        +begin(forcePortal)
        +ensure(nowMs) bool
        +justConnected() bool
        +portalActive() bool
    }
    class HoldButton {
        +begin()
        +pressed() bool
        +update(nowMs) bool
    }
    class WiFiManager
    class ShadowClient
    class TimeSync
    class AwsShadowPort
    class LocalShadowPort

    Sensor <|.. PirSensor
    Sensor <|.. BeamSensor
    Actuator <|.. DoorLock
    Actuator <|.. Buzzer
    Actuator <|.. LaserEmitter
    Setting <|.. OperatingMode
    Setting <|.. IntSetting
    ControlRule <|.. AutoLockRule
    ControlRule <|.. AlarmRule
    ControlRule <|.. LaserTripRule
    ControlRule <|.. UsbDoorRule
    ShadowPort <|.. AwsShadowPort
    ShadowPort <|.. LocalShadowPort
    SmartObject o-- Sensor
    SmartObject o-- Actuator
    SmartObject o-- Setting
    SmartObject o-- ControlRule
    SmartObject --> ShadowPort
    AutoLockRule --> PirSensor
    AutoLockRule --> DoorLock
    AlarmRule --> PirSensor
    AlarmRule --> Buzzer
    LaserTripRule --> BeamSensor : cutStarted()
    LaserTripRule --> OperatingMode : lockdown()
    LaserTripRule --> DoorLock : close()
    LaserTripRule --> Buzzer : turnOn()
    BeamSensor --> LaserEmitter : isOn() y onSinceMs()
    BeamSensor ..> TimeSync : ultimo_corte
    UsbDoorRule --> DoorLock : applyDesired()
    AwsShadowPort --> ShadowClient
    ShadowClient *-- PendingPublication
    WifiPortal *-- WiFiManager
```

*Figura 2.4.1 — Clases del firmware final. `SmartObject` depende solo de las cinco interfaces.*

| Archivo | Clase | Responsabilidad | RF |
|---|---|---|---|
| [`core/*.h`](../src/core/) | `Sensor`, `Actuator`, `Setting`, `ControlRule`, `ShadowPort` | Contratos que desacoplan hardware, lógica y transporte | — |
| [`sensors/PirSensor.*`](../src/sensors/PirSensor.cpp) | `PirSensor` | Detecciones filtradas (50 ms) tras 60 s de calentamiento; `motionStarted()` marca el flanco del ciclo | RF1 |
| [`sensors/BeamSensor.*`](../src/sensors/BeamSensor.cpp) | `BeamSensor` | `barrera` = `inactiva` con el láser apagado; espera 200 ms tras encenderlo; filtro de 30 ms; solo `libre → cortada` cuenta un corte y sella `ultimo_corte` | RF20 |
| [`actuators/DoorLock.*`](../src/actuators/DoorLock.cpp) | `DoorLock` | Dueño de `puerta`; `close()` idempotente; retira el PWM a los 700 ms | RF3, RF13 |
| [`actuators/Buzzer.*`](../src/actuators/Buzzer.cpp) | `Buzzer` | Dueño de `alarma`; pitido intermitente de 500 ms sin `delay()`; `turnOn()` no reinicia el plazo si ya suena | RF3, RF13 |
| [`actuators/LaserEmitter.*`](../src/actuators/LaserEmitter.cpp) | `LaserEmitter` | Dueño de `laser`; arranca encendido; acepta solo `encendido`/`apagado`; `turnOn()` no reinicia `onSinceMs()` si ya estaba encendido | RF22 |
| [`settings/OperatingMode.*`](../src/settings/OperatingMode.cpp) | `OperatingMode` | `modo` ∈ {manual, automatico, bloqueo}; `lockdown()` pasa a bloqueo desde una regla local | RF14, RF21 |
| [`settings/IntSetting.*`](../src/settings/IntSetting.cpp) | `IntSetting` | `max_detecciones` (1–20) y `ventana_min` (1–120) | RF14 |
| [`rules/AutoLockRule.*`](../src/rules/AutoLockRule.cpp) | `AutoLockRule` | En `automatico` o `bloqueo`, un flanco del PIR cierra la puerta | RF13 |
| [`rules/LaserTripRule.*`](../src/rules/LaserTripRule.cpp) | `LaserTripRule` | En `automatico` o `bloqueo`, un corte pasa a `bloqueo`, cierra y enciende la alarma apagada; limpia `desired.modo/puerta/alarma/origen` | RF21 |
| [`rules/AlarmRule.*`](../src/rules/AlarmRule.cpp) | `AlarmRule` | En `bloqueo`, un flanco del PIR enciende la alarma; en cualquier modo, la apaga a los 30 s | RF13 |
| [`rules/UsbDoorRule.h`](../src/rules/UsbDoorRule.h) | `UsbDoorRule` | Diagnóstico por USB: `a` abre la puerta solo en `manual` y `c` la cierra, también sin red; limpia `desired.puerta/origen` | RF13 |
| [`app/SmartObject.*`](../src/app/SmartObject.cpp) | `SmartObject` | Reparte los deltas, evalúa las reglas **antes** de comprobar la red, unifica `origen`, numera cada publicación aceptada con `seq` y publica `reported` con la limpieza de `desired` | RF2, RF3, RF12 |
| [`net/ShadowClient.*`](../src/net/ShadowClient.cpp), [`net/PendingPublication.h`](../src/net/PendingPublication.h) | `ShadowClient`, `PendingPublication` | MQTT/TLS con el Shadow. Conserva una sola publicación, sin modificarla, hasta recibir `update/accepted` con su `clientToken`; la reenvía cada 5 s si no llega. Los sensores y las reglas siguen mientras tanto | RF2, RF3 |
| [`net/WifiPortal.*`](../src/net/WifiPortal.cpp) | `WifiPortal` | Portal cautivo **no bloqueante**, reintento de la red guardada cada 5 s y LED de estado | RF16 |
| [`input/HoldButton.*`](../src/input/HoldButton.cpp) | `HoldButton` | Segunda forma de abrir el portal, con un pulsador en el GPIO 33 mantenido 3 s; probada en código (`test_portal`). La maqueta usa la primera: apagar la red guardada y reiniciar. Sin rebotes y seguro ante el desborde de `millis()` | RF16 |
| [`main.cpp`](../src/main.cpp) | `AwsShadowPort`, `LocalShadowPort` | Composición: crea y registra los objetos; elige transporte AWS o diagnóstico por serie | — |

**Decisiones de diseño:**

- **Principio abierto/cerrado, confirmado por tercera vez.** El buzzer (P4) y ahora el láser, la LDR y su regla se agregaron con clases nuevas y líneas en `main.cpp`. Fuera de las clases nuevas cambiaron `OperatingMode` (se agregó `lockdown()`), `SmartObject` (el filtro de ajustes protegidos, ver abajo, y `seq`) y `ShadowClient` con `ShadowPort` (confirmación de cada publicación).
- **`BeamSensor` conoce al `LaserEmitter` y no al revés.** El receptor necesita saber si el emisor está encendido y desde cuándo; el emisor no necesita saber nada del receptor.
- **`lockdown()` es distinto de `applyDesired("bloqueo")`.** `applyDesired` representa una orden del Shadow (voz o Nube). `lockdown()` representa una decisión local: deja otro log (`[Modo] bloqueo por la barrera`) y la regla que lo llama limpia `desired.modo`, para que una orden vieja no deshaga el bloqueo al reconectar.
- **Protección de los ajustes al reconectar.** `handleDelta()` ya omitía las claves de actuadores con limpieza pendiente; ahora aplica el mismo filtro a los ajustes. Sin esto, al reconectarse el `get/accepted` traía un `desired.modo: automatico` viejo y deshacía el bloqueo que el Edge había aplicado sin red.
- **Orden de las reglas: `AutoLockRule` → `LaserTripRule` → `AlarmRule` → `UsbDoorRule`** (esta última, solo en el firmware AWS). El corte enciende la alarma y, en el mismo ciclo, `AlarmRule` solo empieza a contar sus 30 s. Si una regla actúa, `SmartObject` rehace la foto del estado antes de evaluar la siguiente.
- **`HoldButton` es lógica pura** (no conoce la red ni WiFiManager), por eso se prueba en la PC. `WifiPortal` depende de WiFiManager y se prueba con el objeto físico.

### 2.4.2 Funciones Lambda `vigilante-skill`, `vigilante-logica` y `vigilante-reportes`

#### `vigilante-skill`

Paquete [`lambda/vigilante/`](../lambda/vigilante/) en Python 3.13 con el ASK SDK, **una responsabilidad por módulo**: `config.py` (claves del Shadow y rangos, el contrato con `config.h`), `link_repository.py` (DynamoDB de vinculaciones), `device_gateway.py` (IoT Core), `device_state.py` (vista de solo lectura del Shadow), `handlers.py` (un manejador por intent), `speech.py` (frases) y `skill.py` (registro con dependencias inyectadas). Para el Proyecto Final se agregaron las constantes del láser en `config.py`, las propiedades `laser`, `desired_laser`, `laser_pending`, `beam`, `cuts` y `last_cut` en `DeviceState`, y tres manejadores.

```mermaid
classDiagram
    direction LR
    class AbstractRequestHandler {
        <<ASK SDK>>
        +can_handle(handler_input)* bool
        +handle(handler_input)* Response
    }
    class LinkedThingInterceptor {
        +process(handler_input)
    }
    class LinkRepository {
        +get_thing(user_id) str
        +save(user_id, thing_name)
        +delete(user_id)
    }
    class DeviceGateway {
        +thing_exists(thing) bool
        +get_state(thing) DeviceState
        +request_desired(thing, attributes)
        +wait_for(thing, key, value, timeout_s)
    }
    class DeviceState {
        <<dataclass>>
        +door / alarm / mode / target_mode
        +laser / desired_laser / laser_pending
        +beam / cuts / last_cut
        +is_pending(key) bool
    }
    class LinkedDeviceHandler {
        <<abstract>>
        +handle_linked(thing, handler_input)* str
    }
    class DoorCommandHandler
    class OpenDoorHandler
    class CloseDoorHandler
    class AlarmCommandHandler
    class TurnOnAlarmHandler
    class TurnOffAlarmHandler
    class LaserCommandHandler {
        +target : str
        +verb : str
    }
    class TurnOnLaserHandler
    class TurnOffLaserHandler
    class BeamStatusHandler
    class SettingCommandHandler {
        <<abstract>>
        +parse(handler_input)*
        +extra_desired(value) dict
    }
    class ChangeModeHandler
    class ChangeMaxDetectionsHandler
    class ChangeWindowHandler
    class MotionQueryHandler
    class DoorStatusHandler
    class AlarmStatusHandler
    class ModeQueryHandler
    class ParametersQueryHandler
    class LinkDeviceHandler
    class LinkStatusHandler
    class UnlinkDeviceHandler

    AbstractRequestHandler <|-- LinkedDeviceHandler
    AbstractRequestHandler <|-- LinkDeviceHandler
    AbstractRequestHandler <|-- LinkStatusHandler
    AbstractRequestHandler <|-- UnlinkDeviceHandler
    LinkedDeviceHandler <|-- MotionQueryHandler
    LinkedDeviceHandler <|-- DoorStatusHandler
    LinkedDeviceHandler <|-- DoorCommandHandler
    DoorCommandHandler <|-- OpenDoorHandler
    DoorCommandHandler <|-- CloseDoorHandler
    LinkedDeviceHandler <|-- AlarmCommandHandler
    AlarmCommandHandler <|-- TurnOnAlarmHandler
    AlarmCommandHandler <|-- TurnOffAlarmHandler
    LinkedDeviceHandler <|-- AlarmStatusHandler
    LinkedDeviceHandler <|-- LaserCommandHandler
    LaserCommandHandler <|-- TurnOnLaserHandler
    LaserCommandHandler <|-- TurnOffLaserHandler
    LinkedDeviceHandler <|-- BeamStatusHandler
    LinkedDeviceHandler <|-- SettingCommandHandler
    SettingCommandHandler <|-- ChangeModeHandler
    SettingCommandHandler <|-- ChangeMaxDetectionsHandler
    SettingCommandHandler <|-- ChangeWindowHandler
    LinkedDeviceHandler <|-- ModeQueryHandler
    LinkedDeviceHandler <|-- ParametersQueryHandler
    LinkedThingInterceptor --> LinkRepository
    LinkDeviceHandler --> LinkRepository
    LinkDeviceHandler --> DeviceGateway
    LinkedDeviceHandler --> DeviceGateway
    DeviceGateway ..> DeviceState : crea
```

*Figura 2.4.2 — Clases de `vigilante-skill`. También existen `LaunchRequestHandler`, `HelpIntentHandler`, `CancelOrStopIntentHandler`, `FallbackIntentHandler`, `SessionEndedRequestHandler` y `CatchAllExceptionHandler`, sin cambios desde la P3.*

- **Inyección de dependencias:** `build_skill(repository, gateway, settings, now)` recibe los objetos que hablan con AWS; en las pruebas se pasan dobles en memoria, así que toda la skill se prueba sin cuenta de AWS.
- **Método plantilla:** `LinkedDeviceHandler.handle()` resuelve el *Thing* y traduce los errores; cada subclase implementa solo `handle_linked()`. Ningún intent de dispositivo puede olvidar la vinculación (RF8).
- **Herencia por actuador:** `LaserCommandHandler` sigue el patrón de `AlarmCommandHandler`: escribe `desired.laser` con `origen: voz`, espera la confirmación en `reported` hasta 3 s y registra `comando_laser` con `latencia_ms`.

#### `vigilante-logica`

Módulo funcional y sin estado ([`lambda-logica/lambda_function.py`](../lambda-logica/lambda_function.py)), sin cambios desde la P4: `parse()` valida el mensaje de la regla, `count_previous_detections()` hace un `Query` con `Select: COUNT` y paginación sobre `deteccion#` en la ventana, y `lambda_handler()` escribe el bloqueo solo por `desired` (`modo: bloqueo`, `puerta: cerrada`, `alarma: encendida`, `origen: nube`). Detalle en la P4, §2.4.2.

#### `vigilante-reportes` (nueva)

```mermaid
classDiagram
    direction LR
    class ReportsModule {
        <<module>>
        +TYPES = lectura, deteccion, puerta, modo, alarma, laser, corte
        +MAX_DAYS = 31
        +MAX_ITEMS = 5000
        +lambda_handler(event, context) dict
        +parse_params(params, now) dict
        +build_report(params, now) dict
        +query_type(thing, kind, since, until) list
        +last_reading(thing) dict
        +to_record(item) dict
        +response(status, body) dict
    }
    class BadRequest {
        <<ValueError>>
    }
    class DynamoDB {
        <<boto3>>
        +query()
    }
    ReportsModule ..> BadRequest : 400 sin consultar
    ReportsModule --> DynamoDB : solo Query
```

*Figura 2.4.3 — Organización de [`lambda-reportes/lambda_function.py`](../lambda-reportes/lambda_function.py). `ReportsModule` representa el módulo, no una clase del código.*

| Función | Qué hace |
|---|---|
| `parse_params()` | Valida `thing` (`vigilante-` + 6 dígitos), `desde`/`hasta` (ISO UTC, máximo 31 días) y `tipo`. Un error devuelve `400` sin tocar DynamoDB |
| `query_type()` | Un `Query` por tipo: `thingName = :t AND tipo_ts BETWEEN '<tipo>#<desde>' AND '<tipo>#<hasta>~'`, del más nuevo al más viejo, siguiendo `LastEvaluatedKey` hasta 5000 ítems |
| `last_reading()` | Última `lectura#` del *Thing* (`Limit 1`), aunque esté fuera del rango: dice si el objeto está fuera de línea |
| `to_record()` | Quita `thingName`, `tipo_ts` y `expira` y convierte los tipos de DynamoDB a JSON |
| `lambda_handler()` | Solo acepta `GET`; registra `consulta` o `rechazado` con `latencia_ms` |

### 2.4.3 Función Lambda `vigilante-almacenamiento`

Módulo funcional ([`lambda-almacenamiento/lambda_function.py`](../lambda-almacenamiento/lambda_function.py)) con `lambda_handler`, `reading_records`, `event_records`, `iter_cut_records`, `clean`, `validate_thing`, `validate_ts`, `base_record` y la excepción `InvalidMessage`. En el Proyecto Final:

- `FIELDS` valida también `laser` (`encendido`/`apagado`), `barrera` (`libre`/`cortada`/`inactiva`), `cortes`, `ultimo_corte` y `seq` (entero de 64 bits sin signo). Un valor inválido descarta **todo** el mensaje antes de escribir.
- `event_records()` compara también `laser` y genera `laser#` con `anterior` y `origen`.
- `iter_cut_records()` genera **una fila `corte#` por cada número** entre el contador anterior + 1 y el actual, aunque varios cortes lleguen en el mismo reporte (por ejemplo, tras un corte de red). Las filas reconstruidas llevan `reconstruido: true` y comparten la hora del reporte.
- La clave de lectura incluye `seq`: `lectura#<fecha con ms>#<seq de 20 dígitos>`, para que dos reportes del mismo milisegundo no se pisen y para cruzar cada publicación con su fila.

```mermaid
classDiagram
    class StorageModule {
        <<module>>
        +lambda_handler(event, context)
        +reading_records(message)
        +event_records(message)
        +iter_cut_records(thing, epoch, before, now)
        +clean(reported, required)
        +validate_thing(thing)
        +validate_ts(ts)
        +base_record(thing, kind, epoch, millis)
    }
    class InvalidMessage
    class ValueError
    class DynamoDBClient {
        +put_item(TableName, Item)
    }
    ValueError <|-- InvalidMessage
    StorageModule ..> InvalidMessage : valida y descarta
    StorageModule ..> DynamoDBClient : PutItem
```

*Figura 2.4.4 — Organización lógica de `vigilante-almacenamiento`.*

## 2.5 Diagramas de secuencia

| Diagrama | Qué muestra | Origen |
|---|---|---|
| 2.5.1 Vinculación | Vincular, rechazar, cambiar y desvincular (RF7–RF9) | P3, sin cambios |
| 2.5.2 Consulta | "¿hay movimiento?" (RF4) | P3, sin cambios |
| 2.5.3 Comando y reconexión | "abre la puerta", conectado o no, con el rechazo en `automatico`/`bloqueo` | P3/P4 |
| 2.5.4 Comando de modo | "cambia el modo a bloqueo" (RF14) | P4 |
| 2.5.5 Regla de la Nube | Bloqueo por exceso de detecciones (RF13) | P4 |
| 2.5.6 Almacenamiento | Objeto → reglas → Lambda → DynamoDB, con `seq`, `laser#` y `corte#` | Actualizado |
| 2.5.7 Edge con el PIR | Cierre y alarma locales, incluso sin conexión | P4 |
| **2.5.8 Corte de la barrera** | Corte → bloqueo en el Edge, con y sin conexión (RF21) | **Nuevo** |
| **2.5.9 Láser por voz** | "apaga el láser" y "cómo está la barrera" (RF22) | **Nuevo** |
| **2.5.10 Portal cautivo** | Configuración de la red desde el teléfono (RF16) | **Nuevo** |
| **2.5.11 Reportes** | Dashboard → Function URL → `vigilante-reportes` → DynamoDB (RF17, RF18) | **Nuevo** |

### 2.5.1 Vinculación de un *Thing*

```mermaid
sequenceDiagram
    actor U as Usuario
    participant A as Alexa (simulador)
    participant L as vigilante-skill
    participant D as DynamoDB vinculaciones
    participant I as IoT Core (registro)
    U->>A: "vincula mi dispositivo con el código 111111" → "sí"
    A->>L: VincularDispositivoIntent {codigo} + userId
    L->>D: GetItem(userId)
    L->>I: DescribeThing("vigilante-111111")
    I-->>L: ResourceNotFoundException
    L-->>A: "No encontré ningún dispositivo con el código 1 1 1 1 1 1"
    U->>A: "vincula mi dispositivo con el código 123456" → "sí"
    A->>L: VincularDispositivoIntent {codigo} + userId
    L->>I: DescribeThing("vigilante-123456") → OK
    L->>D: PutItem(userId, "vigilante-123456", fecha)
    L-->>A: "Listo, vinculé tu dispositivo 1 2 3 4 5 6"
    U->>A: "desvincula mi dispositivo" → "sí"
    A->>L: DesvincularDispositivoIntent (CONFIRMED)
    L->>D: DeleteItem(userId)
    L-->>A: "Listo, desvinculé tu dispositivo"
```

### 2.5.2 Consulta del sensor: "¿hay movimiento?"

```mermaid
sequenceDiagram
    actor U as Usuario
    participant A as Alexa
    participant L as vigilante-skill
    participant D as DynamoDB vinculaciones
    participant S as Device Shadow
    participant E as ESP32
    E->>S: update reported.movimiento=true, detecciones
    U->>A: hay movimiento
    A->>L: ConsultarMovimientoIntent + userId
    L->>D: GetItem(userId) → vigilante-123456
    L->>S: GetThingShadow
    S-->>L: reported y metadata
    L-->>A: "¡Atención! Se está detectando movimiento…"
```

Si el último reporte tiene más de 150 s, la respuesta agrega "puede estar desconectado"; durante el minuto de calentamiento del PIR responde "el sensor se está calibrando".

### 2.5.3 Comando y reconexión: "abre la puerta"

```mermaid
sequenceDiagram
    actor U as Usuario
    participant A as Alexa
    participant L as vigilante-skill
    participant S as Shadow
    participant E as ESP32
    U->>A: abre la puerta
    A->>L: AbrirPuertaIntent + userId
    L->>S: GetThingShadow (modo reportado y pedido)
    alt modo automatico o bloqueo (reportado o pendiente)
        L-->>A: rechazo: "primero di: cambia el modo a manual"
    else modo manual
        L->>S: UpdateThingShadow desired.puerta=abierta, origen=voz
        alt ESP32 conectado
            S->>E: update/delta
        else ESP32 desconectado
            L-->>A: "Envié la orden… aún no la confirmó"
            E->>S: al reconectar, shadow/get
            S-->>E: get/accepted con el delta pendiente
        end
        E->>E: servo a la posición abierta
        E->>S: reported.puerta=abierta, origen=voz
        L->>S: sondeo cada 250 ms hasta 3 s
        L-->>A: "Listo, la puerta quedó abierta"
    end
```

### 2.5.4 Comando de modo: "cambia el modo a bloqueo"

```mermaid
sequenceDiagram
    actor U as Usuario
    participant A as Alexa
    participant L as vigilante-skill
    participant S as Device Shadow
    participant E as ESP32
    U->>A: cambia el modo a bloqueo
    A->>L: CambiarModoIntent {modo=bloqueo} + userId
    L->>S: GetThingShadow
    L->>S: desired modo=bloqueo, puerta=cerrada, origen=voz
    S->>E: update/delta
    E->>E: OperatingMode=bloqueo, DoorLock cierra
    E->>S: reported modo=bloqueo, puerta=cerrada, origen=voz
    L-->>A: "Listo, cambié al modo bloqueo. También envié la orden de cerrar la puerta"
```

### 2.5.5 Regla de la Nube: bloqueo por exceso de detecciones

```mermaid
sequenceDiagram
    participant E as ESP32
    participant S as Device Shadow
    participant RE as vigilante_eventos
    participant RD as vigilante_deteccion
    participant LA as vigilante-almacenamiento
    participant LL as vigilante-logica
    participant H as vigilante_historico
    E->>S: reported.detecciones +1 (modo automatico)
    par almacenamiento
        S->>RE: update/documents
        RE->>LA: tipo cambio
        LA->>H: PutItem deteccion#35;fecha
    and lógica de negocio
        S->>RD: update/documents
        RD->>LL: thingName, ts, max_detecciones, ventana_min
        LL->>H: Query deteccion#35; entre ts−ventana y ts−1 (COUNT)
        LL->>LL: total = Count + 1
    end
    alt total ≥ max_detecciones
        LL->>S: desired modo=bloqueo, puerta=cerrada, alarma=encendida, origen=nube
        S->>E: update/delta
        E->>E: bloqueo, cierra, enciende el buzzer
        E->>S: reported origen=nube
    else total < max_detecciones
        LL->>LL: log sin_accion
    end
```

La consulta termina en `ts − 1` porque la detección actual se guarda al mismo tiempo; contar solo las anteriores y sumar 1 da el mismo resultado en los dos órdenes posibles.

### 2.5.6 Almacenamiento de lecturas y eventos

```mermaid
sequenceDiagram
    participant O as ESP32
    participant S as IoT Shadow
    participant R as IoT Rules
    participant L as vigilante-almacenamiento
    participant D as vigilante_historico
    O->>S: update state.reported (con seq)
    par Lectura
        S-->>R: update/accepted
        R->>L: tipo lectura, thingName, ts ms, reported
    and Cambios
        S-->>R: update/documents (anterior y actual)
        R->>L: tipo cambio (puerta, modo, alarma, laser, detecciones, cortes)
    end
    L->>L: validar Thing, tiempo, tipos y rangos (incluidos laser, barrera, cortes, seq)
    alt mensaje inválido
        L-->>L: log descartado, 0 escrituras
    else mensaje válido
        L->>L: lectura#35;fecha#35;seq · puerta#35; · modo#35; · alarma#35; · laser#35; · deteccion#35;
        L->>L: una fila corte#35;fecha#35;número por cada corte nuevo
        loop por registro
            L->>D: PutItem
            L-->>L: log guardado (tipo_ts, seq)
        end
    end
```

*Figura 2.5.6 — Las dos invocaciones pueden correr en paralelo; no forman una transacción. Reintentar el mismo mensaje genera las mismas claves, así que no duplica filas.*

### 2.5.7 Cierre y alarma locales por el PIR, incluso sin conexión

```mermaid
sequenceDiagram
    participant A as SmartObject
    participant P as PirSensor
    participant C as AutoLockRule
    participant R as AlarmRule
    participant B as DoorLock y Buzzer
    participant S as ShadowPort
    A->>P: update(nowMs)
    P-->>A: motionStarted
    A->>C: evaluate(estado)
    opt flanco en automatico o bloqueo y puerta abierta
        C->>B: close()
    end
    A->>R: evaluate(estado actualizado)
    alt alarma encendida y 30 s cumplidos
        R->>B: turnOff()
    else bloqueo, flanco y alarma apagada
        R->>B: turnOn()
    end
    alt transporte conectado
        A->>S: publishUpdate(reported, desired con null)
    else sin conexión
        A->>A: conservar estado y limpieza pendiente
    end
```

### 2.5.8 Corte de la barrera: bloqueo en el Edge, con y sin conexión (RF21)

```mermaid
sequenceDiagram
    participant B as BeamSensor
    participant O as SmartObject
    participant R as LaserTripRule
    participant M as OperatingMode
    participant A as DoorLock / Buzzer
    participant S as Device Shadow
    participant D as Reglas + Lambda + DynamoDB
    O->>B: update(nowMs)
    B->>B: DO en HIGH ≥ 30 ms → cortada, cortes + 1, ultimo_corte = hora NTP
    B-->>O: cutStarted() = true (un ciclo)
    O->>R: evaluate(estado)
    alt modo automatico o bloqueo
        R->>M: lockdown()
        R->>A: close(), turnOn() solo si estaba apagada
        R-->>O: true, limpiar desired modo/puerta/alarma/origen
        O->>O: origen = edge
    else modo manual
        R-->>O: false (solo se cuenta el corte)
    end
    alt conectado
        O->>S: un update: cortes, barrera, modo, puerta, alarma, origen + desired null
        S->>D: lectura#35;, corte#35; (bloqueo true), modo#35;, puerta#35;, alarma#35;
    else sin conexión
        O->>O: el bloqueo ya se aplicó, conservar la limpieza pendiente
        Note over O,S: al volver la red
        S-->>O: get/accepted con un desired.modo viejo
        O->>O: handleDelta omite modo/puerta/alarma protegidos
        O->>S: publicar estado local + limpieza
        S->>D: corte#35; por cada número acumulado (reconstruido)
    end
```

*Figura 2.5.8 — El bloqueo no espera a la red: la regla se evalúa antes de comprobar la conexión. `vigilante_deteccion` y `vigilante-logica` no intervienen, porque solo cuentan detecciones del PIR.*

### 2.5.9 Láser por voz: "apaga el láser" y "cómo está la barrera" (RF22)

```mermaid
sequenceDiagram
    actor U as Usuario
    participant A as Alexa
    participant L as vigilante-skill
    participant S as Device Shadow
    participant E as ESP32
    U->>A: apaga el láser
    A->>L: ApagarLaserIntent + userId
    L->>S: GetThingShadow
    alt ya estaba apagado
        L-->>A: "El láser ya está apagado"
    else
        L->>S: desired laser=apagado, origen=voz
        S->>E: update/delta
        E->>E: LaserEmitter.turnOff(), barrera = inactiva
        E->>S: reported laser=apagado, barrera=inactiva, origen=voz
        L->>S: sondeo hasta 3 s
        L-->>A: "Listo, el láser quedó apagado" (log comando_laser con latencia_ms)
    end
    U->>A: cómo está la barrera
    A->>L: EstadoBarreraIntent
    L->>S: GetThingShadow
    L-->>A: "El láser está apagado, así que la barrera no está vigilando…"
```

### 2.5.10 Configuración de la red con el portal cautivo (RF16)

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuario (teléfono)
    participant E as ESP32 (WifiPortal + WiFiManager)
    participant R as Router WiFi 2,4 GHz
    participant A as AWS IoT Core
    E->>E: arranque sin red guardada o con la red guardada caída
    E-->>U: red "Vigilante-<código>" (LED parpadeo rápido)
    U->>E: conectarse con la contraseña del punto de acceso
    U->>E: abrir 192.168.4.1, elegir red y escribir su contraseña
    Note over E: el portal muestra el código de vinculación para Alexa
    E->>R: conectar como estación
    alt contraseña correcta
        R-->>E: dirección IP
        E->>E: guardar la red en la NVS, cerrar el portal (LED fijo)
        E->>A: MQTT/TLS con el certificado, shadow/get
        A-->>E: get/accepted con el delta pendiente
        E->>A: reported completo
    else contraseña incorrecta
        E-->>U: el portal sigue abierto para reintentar
    end
```

### 2.5.11 Consulta de los reportes (RF17, RF18)

```mermaid
sequenceDiagram
    actor G as Guardia
    participant W as Dashboard (navegador)
    participant F as Function URL
    participant L as vigilante-reportes
    participant D as vigilante_historico
    G->>W: Thing, desde, hasta → Consultar
    loop cada 30 s si el rango incluye hoy
        W->>F: GET ?thing&desde&hasta&tipo
        F->>F: CORS: solo el origen del dashboard, solo GET
        F->>L: evento HTTP
        alt parámetros inválidos
            L-->>W: 400 (sin consultar DynamoDB)
        else válidos
            loop por tipo pedido
                L->>D: Query thingName + tipo_ts BETWEEN (paginado)
            end
            L->>D: Query última lectura (Limit 1)
            L-->>W: JSON: registros por tipo, truncado, ultima_lectura
        end
        W->>W: calcular indicadores y conclusiones, "Actualizado hh:mm:ss"
    end
```

## 2.6 Lógica de control: estados y ubicación de las reglas

### Modos de operación

```mermaid
stateDiagram-v2
    [*] --> Manual
    Manual --> Automatico: voz pide automatico
    Automatico --> Manual: voz pide manual (también apaga la alarma)
    Manual --> Bloqueo: voz pide bloqueo (y cierra la puerta)
    Bloqueo --> Manual: voz pide manual (también apaga la alarma)
    Bloqueo --> Automatico: voz pide automatico
    Automatico --> Bloqueo: voz, o umbral de la Nube (origen nube)
    Automatico --> Bloqueo: corte de la barrera en el Edge (origen edge)
    Bloqueo --> Bloqueo: corte / cierra y reenciende la alarma apagada
    Manual --> Manual: corte / solo se cuenta y se guarda corte#35;
    note right of Automatico
        PIR: cierra la puerta
        Nube: cuenta detecciones en la ventana
        Barrera: pasa a bloqueo
    end note
    note right of Bloqueo
        PIR: cierra y enciende la alarma
        Barrera: cierra y enciende la alarma
        "abre la puerta" se rechaza
    end note
```

*Figura 2.6.1 — Modo inicial `manual`. El bloqueo de la Nube se aplica cuando el ESP32 recibe el `delta`; el de la barrera, en el mismo ciclo del `loop()`.*

### Estado de la alarma

```mermaid
stateDiagram-v2
    [*] --> Apagada
    Apagada --> Encendida: bloqueo y flanco del PIR (Edge)
    Apagada --> Encendida: corte de la barrera en automatico o bloqueo (Edge)
    Apagada --> Encendida: desired encendida (voz o Nube)
    Encendida --> Apagada: 30 s cumplidos (Edge, cualquier origen)
    Encendida --> Apagada: desired apagada o paso a manual
    Encendida --> Encendida: otro flanco o corte no reinicia el plazo
```

*Figura 2.6.2 — El apagado por tiempo no cambia el modo: el objeto sigue en `bloqueo`.*

### Estado de la barrera

```mermaid
stateDiagram-v2
    [*] --> Libre: láser encendido al arrancar (LASER_DEFAULT_ON)
    Libre --> Cortada: DO en HIGH ≥ 30 ms / cortes + 1, ultimo_corte, cutStarted
    Cortada --> Libre: DO en LOW ≥ 30 ms
    Libre --> Inactiva: láser apagado (voz)
    Cortada --> Inactiva: láser apagado (voz)
    Inactiva --> Estabilizando: láser encendido (voz)
    Estabilizando --> Libre: 200 ms y haz recibido
    Estabilizando --> Cortada: 200 ms y haz tapado (no cuenta como corte)
```

*Figura 2.6.3 — Solo la transición `Libre → Cortada` cuenta un corte. Armar la barrera con el haz tapado se reporta como `cortada`, pero no suma.*

### Ubicación de cada regla

| Regla | Dónde | Por qué ahí | Convivencia con la voz |
|---|---|---|---|
| Cerrar ante un flanco del PIR en `automatico` o `bloqueo` | Edge: `AutoLockRule` | Respuesta inmediata y sin red | "abre la puerta" se rechaza en esos modos: la regla la volvería a cerrar |
| Encender la alarma ante un flanco en `bloqueo` | Edge: `AlarmRule` | Intrusión: respuesta inmediata | La voz puede apagarla; el modo sigue en `bloqueo` |
| **Corte de la barrera en `automatico` o `bloqueo` → `bloqueo`, cerrar y encender la alarma** | **Edge: `LaserTripRule`** | **Debe reaccionar en milisegundos y sin Internet, y solo necesita el modo y el sensor, que están en el ESP32** | La regla limpia `desired.modo/puerta/alarma/origen` para que una orden vieja no deshaga el bloqueo; para volver a la normalidad: "cambia el modo a manual" |
| Apagar la alarma a los 30 s, sea cual sea su origen | Edge: `AlarmRule` | Evita que suene sin fin aunque se pierda la red | — |
| Bloqueo por `max_detecciones` en `ventana_min` | Nube: `vigilante-logica` | Necesita el histórico de detecciones, que el ESP32 pierde al reiniciar; el umbral se cambia por voz | Escribe solo `desired` con `origen: nube` |
| Abrir por voz solo en `manual` | Skill: `OpenDoorHandler` | La skill conoce el modo reportado y el pedido | Considera también un modo pedido que el objeto aún no aplicó |

El origen (`inicio`, `voz`, `edge`, `nube`) es un atributo único del **último cambio** reportado, no uno por actuador: si dos actuadores cambian en el mismo reporte, ambos eventos llevan el mismo origen.

## 2.7 Arranque y configuración de red (portal cautivo)

El portal **no bloquea el `loop()`**: mientras está abierto, el ESP32 sigue leyendo el PIR y la LDR y ejecutando las reglas del Edge. El portal solo se abre al encender, y el objeto siempre arranca en `manual`: en ese estado la barrera cuenta los cortes, pero no bloquea, no cierra la puerta ni enciende la alarma. El bloqueo local vuelve a actuar cuando el objeto se conecta y recibe el modo `automatico` o `bloqueo`. Una caída de red después de conectarse **no** abre el portal ni cambia el modo (LU-L05): el objeto reintenta la red guardada cada 5 s, para no interrumpir la reconexión que mide RNF5.

```mermaid
stateDiagram-v2
    state "¿Red guardada en la NVS?" as Guardada
    state "Conectando a la red guardada (hasta 10 s)" as Conectando
    state "Portal abierto, se cierra a los 180 s · LED rápido" as Portal
    state "Portal abierto sin límite · LED rápido" as PortalSinLimite
    state "Conectado: MQTT/TLS y get del Shadow · LED fijo" as Conectado
    state "Sin red: reintento cada 5 s · LED lento" as Reintentando

    [*] --> Guardada: encendido o botón EN
    Guardada --> Conectando: sí
    Guardada --> PortalSinLimite: no
    Conectando --> Conectado: la red responde
    Conectando --> Portal: no responde
    Portal --> Conectado: red válida (se guarda en la NVS)
    PortalSinLimite --> Conectado: red válida (se guarda en la NVS)
    Portal --> Portal: contraseña incorrecta
    PortalSinLimite --> PortalSinLimite: contraseña incorrecta
    Portal --> Reintentando: 180 s sin configurar
    Conectado --> Reintentando: se pierde la red
    Reintentando --> Conectado: vuelve la red
```

*Figura 2.7.1 — Arranque, configuración de red, reconexión y reapertura del portal. En todos los estados se siguen evaluando las reglas del Edge; con el portal abierto el modo es `manual`, así que un corte se cuenta pero no bloquea.*

| Decisión | Justificación |
|---|---|
| Portal no bloqueante (`setConfigPortalBlocking(false)` y `process()` en cada vuelta) | En modo bloqueante `autoConnect` no devuelve el control hasta que alguien configura la red: los sensores no se leerían ni se contarían los cortes mientras tanto |
| 10 s para la red guardada (`PORTAL_CONNECT_TIMEOUT_S`) | Un router entrega la IP en 2–5 s. Con 10 s no se abre el portal por un arranque lento, y con la red caída el portal aparece en unos 15 s |
| 180 s de portal si hay red guardada (`PORTAL_TIMEOUT_S`); sin límite si no la hay | Si el router se reinició más lento que el ESP32, el portal se cierra solo y el objeto vuelve a su red. Sin red guardada, el portal es la única forma de configurarlo |
| Parámetro propio: código de vinculación (solo lectura) | El usuario lo necesita para vincular el *Thing* en Alexa (RF7), y el portal es el primer momento en que tiene el objeto en la mano. No es editable porque forma parte del nombre del *Thing*, ligado a su certificado |
| Contraseña del punto de acceso en `secrets.h` | Sin contraseña, cualquiera en la sala podría cambiar la red del objeto |
| Endpoint, *Thing* y certificados **no** se configuran en el portal | El portal es una página HTTP sin cifrar: escribir allí la clave privada la expondría |
| LED de estado | Parpadeo rápido (150 ms) = portal abierto; lento (1 s) = sin red; fijo = conectado |

## 2.8 Especificación del documento Shadow

Shadow clásico de cada *Thing* `vigilante-<código>`. Ejemplo justo después de un corte de la barrera en modo `automatico`, cuando todavía quedaba un `desired.modo` anterior:

```json
{
  "state": {
    "desired": { "max_detecciones": 3, "ventana_min": 10, "laser": "encendido" },
    "reported": {
      "movimiento": false, "detecciones": 12, "ultima_deteccion": 1796741520, "sensor_listo": true,
      "puerta": "cerrada", "alarma": "encendida", "modo": "bloqueo",
      "max_detecciones": 3, "ventana_min": 10,
      "laser": "encendido", "barrera": "cortada", "cortes": 4, "ultimo_corte": 1796741982,
      "origen": "edge", "seq": 87, "uptime_s": 3604, "rssi": -61
    }
  }
}
```

En el mismo mensaje que reportó el corte, el ESP32 publicó `"desired": {"modo": null, "puerta": null, "alarma": null, "origen": null}`: por eso el `desired` ya no tiene esas claves y no hay `delta` que deshaga el bloqueo.

### Atributos

| Atributo | Sección | Tipo | Valores válidos | Escribe | Lee |
|---|---|---|---|---|---|
| `puerta` | desired / reported | string | `abierta`, `cerrada` (`null` para borrar) | Skill, `vigilante-logica`, ESP32 (`null`) / ESP32 | ESP32 / skill, reglas, almacenamiento |
| `alarma` | desired / reported | string | `encendida`, `apagada` | Skill, `vigilante-logica`, ESP32 (`null`) / ESP32 | ESP32 / skill, `vigilante_eventos` |
| `modo` | desired / reported | string | `manual`, `automatico`, `bloqueo`; `manual` al encender | Skill, `vigilante-logica`, ESP32 (`null`) / ESP32 | ESP32 / skill, reglas |
| `max_detecciones` | desired / reported | entero | 1–20; 3 por defecto | Skill / ESP32 | ESP32 / `vigilante_deteccion` |
| `ventana_min` | desired / reported | entero | 1–120 min; 10 por defecto | Skill / ESP32 | ESP32 / `vigilante_deteccion` |
| **`laser`** | desired / reported | string | `encendido`, `apagado`; `encendido` al arrancar | Skill (`origen: voz`) / ESP32 | ESP32 / skill, `vigilante_eventos`, reportes |
| **`barrera`** | reported | string | `libre`, `cortada`, `inactiva` (láser apagado) | ESP32 | Skill, reportes |
| **`cortes`** | reported | entero ≥ 0 | cortes desde el encendido; vuelve a 0 al reiniciar | ESP32 | `vigilante_eventos` (`>`), skill, integridad |
| **`ultimo_corte`** | reported | entero | epoch UTC en s; `0` = sin hora NTP | ESP32 | Skill ("hace cuánto fue") |
| **`seq`** | reported | entero de 64 bits | 1, 2, 3… por arranque; solo se consume cuando AWS confirma la publicación | ESP32 | Almacenamiento (clave), integridad |
| `origen` | desired / reported | string | `voz`, `nube` / `inicio`, `voz`, `edge`, `nube` | Skill, `vigilante-logica` / ESP32 | ESP32 / skill, almacenamiento |
| `movimiento`, `detecciones`, `ultima_deteccion`, `sensor_listo` | reported | bool / entero / epoch / bool | — | ESP32 | Skill, reglas |
| `uptime_s`, `rssi` | reported | entero | s desde el encendido / dBm | ESP32 | Dashboard (pantalla Calidad de datos), RNF1 |
| `publicado_ms` | reported | entero | epoch UTC en ms, fijado al construir el paquete y conservado en reintentos | ESP32 (NTP) | Clave idempotente y medición de latencia RNF7 |

Los valores válidos son los mismos en [`include/config.h`](../include/config.h), [`lambda/vigilante/config.py`](../lambda/vigilante/config.py), `vigilante-logica` y `vigilante-almacenamiento`; [`test_contratos.py`](../lambda/tests/test_contratos.py) compara `config.h` con `config.py` en cada *push*.

### Uso de `desired`, `reported`, `delta` y `null`

- **`desired` es una orden.** La escriben la skill (siempre con `origen: voz`) y `vigilante-logica` (siempre con `origen: nube`). Una sola escritura puede llevar varios atributos que deben aplicarse juntos (por ejemplo, el bloqueo de la Nube escribe `modo`, `puerta`, `alarma` y `origen`).
- **`reported` es el estado real.** Solo lo escribe el ESP32: por evento (500 ms mínimo entre publicaciones) y en un latido completo cada 60 s.
- **`delta`** lo calcula AWS IoT cuando `desired ≠ reported`. El ESP32 lo recibe en `update/delta` y, al reconectarse, en `get/accepted`.
- **`null` borra una clave de `desired`.** Cuando una regla del Edge actúa, el ESP32 publica en un mismo mensaje el nuevo `reported` y la limpieza de las claves de esa regla. El ESP32 **nunca** escribe un valor en `desired`: solo borra claves.

### Tópicos

| Tópico (`$aws/things/<thing>/shadow/…`) | Quién | Para qué |
|---|---|---|
| `update` | ESP32 publica | `reported` y limpieza de `desired`, con un `clientToken` por publicación |
| `get` | ESP32 publica | Pedir el documento al conectarse |
| `update/delta`, `get/accepted` | ESP32 se suscribe | Órdenes nuevas y pendientes |
| `update/accepted` | ESP32 se suscribe; regla `vigilante_lecturas` | Confirmar la publicación por `clientToken`; guardar cada `reported` aceptado |
| `update/rejected` | ESP32 se suscribe | Saber que AWS rechazó la publicación |
| `update/documents` | Reglas `vigilante_eventos` y `vigilante_deteccion` | Comparar el estado anterior con el actual |

La política del certificado no cambió: el ESP32 solo publica y se suscribe en `shadow/*` de **su propio** *Thing*.

## 2.9 Modelo de datos de DynamoDB

| Tabla | Para qué | Claves | Capacidad | TTL |
|---|---|---|---|---|
| `vigilante_vinculaciones` | `userId` de Alexa → *Thing* | Partición `userId` (S) | Bajo demanda | No |
| `vigilante_historico` | Lecturas y eventos de cada objeto | Partición `thingName` (S) · ordenación `tipo_ts` (S) | Bajo demanda | Sí, `expira` (30 días) |

Definiciones exportadas: [`aws/dynamodb-table.json`](../aws/dynamodb-table.json), [`aws/dynamodb-historico.json`](../aws/dynamodb-historico.json) y [`aws/dynamodb-historico-ttl.json`](../aws/dynamodb-historico-ttl.json).

**Clave de ordenación `tipo_ts = <tipo>#<fecha ISO UTC>[#identificador]`.** El prefijo separa los tipos y la fecha los ordena: un `Query` con `BETWEEN` o `begins_with` responde "registros de tipo X de este *Thing* entre dos fechas" sin `Scan` ni índices.

| Tipo | Ejemplo de `tipo_ts` | Atributos propios | Lo origina |
|---|---|---|---|
| `lectura` | `lectura#2026-12-08T14:59:41.250Z#00000000000000000087` | Todo el `reported` validado, incluido `seq` | `vigilante_lecturas` |
| `deteccion` | `deteccion#2026-12-08T10:15:42Z` | `detecciones`, `puerta`, `modo` | `vigilante_eventos` (sube `detecciones`) |
| `puerta`, `modo`, `alarma` | `alarma#2026-12-08T10:15:42Z` | valor nuevo, `anterior`, `origen` | `vigilante_eventos` |
| **`laser`** | `laser#2026-12-08T11:02:10Z` | `laser`, `anterior`, `origen` | `vigilante_eventos` (cambia `laser`) |
| **`corte`** | `corte#2026-12-08T10:20:05Z#0000004` | `cortes` (número), `bloqueo` (este corte pasó el objeto a bloqueo), `modo`, `puerta`, `alarma`, `origen`, `seq`; `reconstruido: true` si llegó junto con otros | `vigilante_eventos` (sube `cortes`) |

Atributos comunes: `thingName`, `tipo_ts`, `tipo`, `fecha`, `epoch` y `expira` (`epoch + 30 días`).

### Patrones de acceso

Todas las consultas son `Query` con `thingName = :t`:

| # | Pregunta | Condición sobre `tipo_ts` | Quién la usa |
|---|---|---|---|
| PA1 | Lecturas entre dos fechas | `BETWEEN 'lectura#<desde>' AND 'lectura#<hasta>~'` | Pantalla Calidad de datos; integridad por `seq` |
| PA2 | Detecciones en automático de la ventana | `BETWEEN 'deteccion#<ts − ventana>' AND 'deteccion#<ts − 1 s>'`, filtro `modo = automatico` | `vigilante-logica` |
| PA3 | Aperturas y cierres con su origen | `BETWEEN 'puerta#<desde>' AND 'puerta#<hasta>~'` | Pantalla Aperturas a revisar |
| PA4 | Historial de la alarma | `BETWEEN 'alarma#<desde>' AND 'alarma#<hasta>~'` | Pantalla Respuesta del vigilante |
| PA5 | Cambios de modo (bloqueos) | `BETWEEN 'modo#<desde>' AND 'modo#<hasta>~'` | Pantalla Respuesta del vigilante |
| PA6 | Detecciones por hora y por día | `BETWEEN 'deteccion#<desde>' AND 'deteccion#<hasta>~'` | Pantalla Protección |
| **PA7** | Cortes de la barrera de un día o un mes | `begins_with(tipo_ts, 'corte#2026-12')` o `BETWEEN` | Pantalla Barrera y exposición; integridad por número de corte |
| **PA8** | Encendidos y apagados del láser | `BETWEEN 'laser#<desde>' AND 'laser#<hasta>~'` | Pantalla Barrera y exposición (tiempo desarmada) |
| **PA9** | Última lectura del *Thing* | `begins_with(tipo_ts, 'lectura#')`, orden descendente, `Limit 1` | Estado actual del dashboard |

El `~` (0x7E) es mayor que `Z`, `.`, `#` y los dígitos: incluye en la cota superior los milisegundos de las lecturas y los sufijos `#seq` y `#número`.

### Decisiones de diseño

- **`thingName` como partición:** toda pregunta es sobre un objeto, y separa los datos de cada usuario. Un objeto escribe ~1 vez por minuto, lejos del límite de una partición.
- **Prefijo de tipo en la clave:** pedir "los cortes de hoy" lee solo las filas `corte#`, no las 1 440 lecturas del día.
- **Sin índices secundarios:** todos los patrones parten de un *Thing* y un tipo. Comparar varios *Things* en un mismo gráfico necesitaría un GSI, que hoy no se justifica: el dashboard filtra por *Thing*.
- **Unicidad:** las lecturas llevan milisegundos y `seq`; cada corte lleva su número. Así, dos reportes del mismo milisegundo o dos cortes del mismo segundo no se pisan, y reintentar un mensaje genera las mismas claves (idempotente). Los eventos `puerta#`, `modo#`, `alarma#` y `laser#` siguen con resolución de segundos: dos cambios del mismo actuador en el mismo segundo comparten clave (límite conocido, §8).
- **TTL de 30 días y bajo demanda:** los reportes cubren hasta 31 días; la tabla no crece sin límite; el tráfico es bajo e irregular.

## 2.10 Reglas de AWS IoT y funciones Lambda de la Nube

```mermaid
flowchart LR
    ESP["ESP32"] --> SH[("Device Shadow")]
    SH -->|"update/accepted"| R1{{"vigilante_lecturas"}}
    SH -->|"update/documents"| R2{{"vigilante_eventos"}}
    SH -->|"update/documents"| R3{{"vigilante_deteccion"}}
    R1 -->|"tipo = lectura"| LS["vigilante-almacenamiento"]
    R2 -->|"tipo = cambio"| LS
    LS -->|"PutItem"| DB[("vigilante_historico")]
    R3 --> LN["vigilante-logica"]
    LN -->|"Query"| DB
    LN -->|"UpdateThingShadow (desired)"| SH
    DB -->|"Query"| RP["vigilante-reportes"]
```

*Figura 2.10.1 — Tres reglas sobre el mismo Shadow y cuatro Lambdas con responsabilidades separadas.*

| Regla | Tópico | Condición | Acción |
|---|---|---|---|
| `vigilante_lecturas` | `update/accepted` | *Thing* `vigilante-*` y el mensaje trae `state.reported` | `vigilante-almacenamiento`, `tipo = lectura` |
| `vigilante_eventos` | `update/documents` | Cambió `puerta`, `modo`, `alarma` o **`laser`**, o subió `detecciones` o **`cortes`** | `vigilante-almacenamiento`, `tipo = cambio` |
| `vigilante_deteccion` | `update/documents` | Subió `detecciones` y `modo = automatico` | `vigilante-logica` |

SQL de `vigilante_eventos` (el de las tres reglas está en [`aws/iot-rules/`](../aws/iot-rules/)):

```sql
SELECT 'cambio' AS tipo, topic(3) AS thingName,
       current.metadata.reported.detecciones.timestamp AS ts,
       previous.state.reported AS anterior, current.state.reported AS actual
FROM '$aws/things/+/shadow/update/documents'
WHERE startswith(topic(3), 'vigilante-')
  AND (current.state.reported.puerta <> previous.state.reported.puerta
       OR current.state.reported.modo <> previous.state.reported.modo
       OR current.state.reported.alarma <> previous.state.reported.alarma
       OR current.state.reported.laser <> previous.state.reported.laser
       OR current.state.reported.detecciones > previous.state.reported.detecciones
       OR current.state.reported.cortes > previous.state.reported.cortes)
```

- `cortes` usa `>` y no `<>` por la misma razón que `detecciones`: al reiniciar, el contador vuelve a 0 y eso no es un corte.
- La hora se toma de la metadata de `detecciones` porque el ESP32 incluye `detecciones` en todos sus reportes.
- **Por qué tres reglas y no una:** cada una entrega a su Lambda un mensaje de forma fija; las lecturas salen de `update/accepted` y los cambios de `update/documents`; el SQL filtra antes de invocar (la lógica de la Nube corre solo con detecciones en automático) y cada Lambda tiene solo sus permisos.
- **Permisos de las reglas:** su única acción es invocar una Lambda. La consola agrega a cada Lambda una política basada en recursos con `lambda:InvokeFunction` solo para `iot.amazonaws.com` y el ARN de esa regla.

| Lambda | Responsabilidad | Disparador | Permisos mínimos (versionados) |
|---|---|---|---|
| `vigilante-skill` | Traducir voz en consultas y órdenes | Alexa Skills Kit (con verificación del Skill ID) | [`aws/lambda-role-policy.json`](../aws/lambda-role-policy.json): `Get/UpdateThingShadow`, `DescribeThing` sobre `thing/vigilante-*`; `Get/Put/DeleteItem` sobre `vigilante_vinculaciones` |
| `vigilante-almacenamiento` | Validar y guardar lecturas y eventos | `vigilante_lecturas`, `vigilante_eventos` | [`aws/almacenamiento-role-policy.json`](../aws/almacenamiento-role-policy.json): solo `PutItem` en `vigilante_historico` |
| `vigilante-logica` | Decidir el bloqueo por exceso de detecciones | `vigilante_deteccion` | [`lambda-logica/politica-rol.json`](../lambda-logica/politica-rol.json): `Query` en el histórico + `UpdateThingShadow` sobre `thing/vigilante-*` |
| `vigilante-reportes` | Servir los datos de los reportes en solo lectura | Function URL (HTTPS `GET`) | [`lambda-reportes/politica-rol.json`](../lambda-reportes/politica-rol.json): solo `Query` en el histórico |

## 2.11 Diseño de la skill de Alexa

| Parámetro | Valor |
|---|---|
| Nombre / invocación | Vigilante Inteligente / `vigilante inteligente` |
| Idioma | Spanish (US), `es-US` |
| Modelo | Custom, *Provision your own* (endpoint: ARN de `vigilante-skill` en `us-east-2`) |
| Archivo exportado | [`alexa/interaction-model.es-US.json`](../alexa/interaction-model.es-US.json): **23 intents** (18 propios y 5 de Amazon) y el tipo `TipoModo` |

### Intents

| Intent | Slot | Frases de ejemplo | Manejador | RF |
|---|---|---|---|---|
| `VincularDispositivoIntent` | `codigo` (`AMAZON.NUMBER`, con confirmación) | "vincula mi dispositivo con el código {codigo}", "cambia mi dispositivo al código {codigo}" | `LinkDeviceHandler` | RF7, RF9 |
| `ConsultarVinculacionIntent` | — | "qué dispositivo tengo vinculado" | `LinkStatusHandler` | RF8 |
| `DesvincularDispositivoIntent` | — (confirmación del intent) | "desvincula mi dispositivo" | `UnlinkDeviceHandler` | RF9 |
| `ConsultarMovimientoIntent` | — | "hay movimiento", "hay alguien cerca" | `MotionQueryHandler` | RF4 |
| `CerrarPuertaIntent` / `AbrirPuertaIntent` | — | "cierra la puerta" / "abre la puerta" | `CloseDoorHandler` / `OpenDoorHandler` | RF5 |
| `EstadoPuertaIntent` | — | "cómo está la puerta" | `DoorStatusHandler` | RF6 |
| `CambiarModoIntent` | `modo` (`TipoModo`) | "cambia el modo a {modo}" | `ChangeModeHandler` | RF14 |
| `ConsultarModoIntent` | — | "en qué modo está" | `ModeQueryHandler` | RF14 |
| `CambiarMaxDeteccionesIntent` | `numero` (1–20) | "cambia el máximo de detecciones a {numero}" | `ChangeMaxDetectionsHandler` | RF14 |
| `CambiarVentanaIntent` | `minutos` (1–120) | "cambia la ventana a {minutos} minutos" | `ChangeWindowHandler` | RF14 |
| `ConsultarParametrosIntent` | — | "cuáles son los parámetros" | `ParametersQueryHandler` | RF14 |
| `EncenderAlarmaIntent` / `ApagarAlarmaIntent` | — | "enciende la alarma" / "apaga la alarma" | `TurnOnAlarmHandler` / `TurnOffAlarmHandler` | RF5 |
| `EstadoAlarmaIntent` | — | "está sonando la alarma" | `AlarmStatusHandler` | RF6 |
| **`EncenderLaserIntent`** | — | "enciende el láser", "activa el láser", "prende el láser", "arma la barrera", "activa la barrera láser", "enciende la barrera" | `TurnOnLaserHandler` | RF22 |
| **`ApagarLaserIntent`** | — | "apaga el láser", "desactiva el láser", "desarma la barrera", "apaga la barrera", "desactiva la barrera láser" | `TurnOffLaserHandler` | RF22 |
| **`EstadoBarreraIntent`** | — | "cómo está la barrera", "estado de la barrera", "está encendido el láser", "está cortado el láser", "alguien cruzó el láser", "cuántas veces se cortó el láser" | `BeamStatusHandler` | RF22 |
| `AMAZON.HelpIntent`, `CancelIntent`, `StopIntent`, `NavigateHomeIntent`, `FallbackIntent` | — | integradas | `HelpIntentHandler`, `CancelOrStopIntentHandler`, `FallbackIntentHandler` | — |

La correspondencia intent ↔ manejador se verifica automáticamente en las dos direcciones. El modelo de diálogo (`delegationStrategy: ALWAYS`) pide los slots que faltan y confirma el código de vinculación dígito por dígito; los tres intents del láser no tienen slots. La lista completa de frases, el tipo `TipoModo` y el mecanismo de vinculación están en la P4, §2.10, y no cambiaron.

### Respuestas nuevas

| Situación | Respuesta |
|---|---|
| Láser encendido o apagado | "Listo, el láser quedó apagado." / "El láser ya está encendido." |
| Sin confirmación en 3 s | "Envié la orden de apagar el láser, pero el dispositivo aún no la confirmó…" |
| Barrera con el láser apagado | "El láser está apagado, así que la barrera no está vigilando. Para activarla di: enciende el láser." |
| Barrera cortada | "¡Atención! La barrera está cortada ahora mismo." (y si está en bloqueo, lo dice) |
| Barrera libre con cortes | "La barrera está activa y libre. Se cortó 3 veces desde que se encendió el dispositivo. El último corte fue hace 5 minutos." |
| En modo manual | Agrega: "En modo manual un corte solo se registra: no cierra la puerta…" |

### Convivencia de la voz con la lógica automática

| Situación | Comportamiento |
|---|---|
| "abre la puerta" en `automatico` o `bloqueo` | Se rechaza con una explicación, sin escribir `desired` |
| "cambia el modo a bloqueo" | `desired = {modo: bloqueo, puerta: cerrada, origen: voz}` |
| "cambia el modo a manual" | `desired = {modo: manual, alarma: apagada, origen: voz}`: es la forma de salir del bloqueo de la barrera |
| "apaga el láser" en cualquier modo | Se ejecuta: con la barrera `inactiva`, `LaserTripRule` no actúa |
| La puerta la cerró el Edge o la alarma la activó la Nube | Las consultas dicen quién actuó (leen `reported.origen`) |

## 2.12 Diseño de los reportes y dashboards (RF17, RF18)

### Herramienta elegida

| Opción | Evaluación |
|---|---|
| Amazon QuickSight | Requiere su propia suscripción y no lee DynamoDB sin un paso intermedio (Athena/S3). La cuenta del curso no permite asumir ese costo |
| Grafana (Cloud o Managed) | Hay que operar o pagar un servicio aparte y entregarle credenciales de AWS |
| Power BI / Tableau | Necesitan un conector a DynamoDB o exportaciones manuales, y un archivo que no se versiona |
| **Página estática + Lambda de solo lectura con Function URL** | **Elegida.** Un archivo HTML sin dependencias, versionado en Git, y una función que solo hace `Query`. El navegador nunca ve claves de AWS, el costo es de fracciones de centavo y la misma consulta funciona sin la Function URL (plan B con `exportar_reportes.py`) |

### Flujo de datos (RF18)

```mermaid
flowchart LR
    ESP["ESP32"] --> SH[("Shadow")]
    SH --> R{{"IoT Rules"}}
    R --> LA["vigilante-almacenamiento"]
    LA -->|"PutItem"| T[("vigilante_historico")]
    T -->|"Query por tipo y fechas"| L["vigilante-reportes<br/>solo dynamodb:Query"]
    L --> U["Function URL<br/>CORS: origen del dashboard, GET"]
    U -->|"JSON cada 30 s"| D["reportes/index.html"]
    T -.->|"mismas consultas, credenciales locales"| E["exportar_reportes.py --cada 30<br/>(plan B)"]
    E -.->|"datos.json"| D
```

*Figura 2.12.1 — De DynamoDB al dashboard. Frecuencia de actualización: el dashboard vuelve a consultar cada 30 s mientras el rango incluye hoy; el objetivo es que un dato aparezca en ≤60 s desde que queda guardado; RU-R01 midió una media de 16,4 s y un máximo de 21 s (§4.4).*

### Pantallas, indicadores y decisión que apoya cada uno

El criterio de vigilancia es **puerta cerrada; se esperan cero aperturas**. Cada apertura reportada requiere revisión, incluso si su origen es voz. Los cinco paneles comparten dispositivo y rango de **fecha y hora locales**, con conversión a UTC, rangos rápidos y límite de 31 días. La barra superior presenta el **último estado recibido** y distingue una lectura reciente de un estado físico actual sin confirmar.

| Pantalla | Indicador | Consulta | Decisión que apoya |
|---|---|---|---|
| Protección | Aperturas a revisar, condiciones de vigilancia automática observadas, cobertura temporal, contexto de movimiento PIR | PA1, PA3, PA6, PA7 | Localizar periodos y eventos que requieren revisión antes de concluir sobre la protección |
| Aperturas a revisar | Eventos de apertura (esperado: 0), tiempo abierto observado, origen y siguiente cierre registrado | PA3 | Investigar cada apertura; una orden de voz no demuestra autorización |
| Respuesta del vigilante | Bloqueo, puerta cerrada y alarma reportados por corte evaluable; manuales y reconstruidos separados; cronología de alarmas | PA4, PA5, PA7 | Revisar respuestas incompletas y contrastarlas con las pruebas físicas |
| Barrera y exposición | Interrupciones por hora/día, tiempo observado con láser apagado, modo manual y cortes reconstruidos | PA7, PA8 | Identificar periodos de barrera desactivada e interrupciones que requieren contexto, sin equipararlas a intrusiones confirmadas |
| Calidad de datos | Última lectura, cobertura, huecos de seq, repeticiones, orden dudoso, posibles reinicios, RSSI y uptime | PA1, PA9 | Establecer los límites de las conclusiones del historial y priorizar la revisión de comunicación/registro |

**Cálculo y alcance.** Los tiempos se obtienen de lecturas del rango separadas como máximo 150 s; los intervalos mayores y los extremos sin lecturas quedan sin evidencia. No se extrapola `ultima_lectura` desde fuera del periodo ni se convierte un campo ausente en cero. Vigilancia automática observada requiere puerta cerrada, láser encendido, barrera libre, sensor listo y modo automatico/bloqueo. El gráfico reparte cada intervalo en una categoria; los tiempos individuales de condiciones simultaneas no se suman.

La respuesta por corte se evalúa solo con campos suficientes y modo automático o bloqueo. Los cortes manuales y reconstruidos se presentan por separado. Una alarma apagada pronto no se clasifica automáticamente como falsa alarma, ni un bloqueo levantado por voz demuestra que el umbral sea correcto. Los tiempos entre eventos no son tiempos físicos del actuador.

Las secuencias se analizan entre extremos observados de cada posible arranque. Con truncamiento, campos ausentes u orden dudoso, el porcentaje no se certifica automáticamente; el cruce UART → AWS de LU-I01 es la referencia de RNF6. El estado reportado del mecanismo de puerta no es una medición independiente de apertura física. Las cinco rutas anteriores se conservan para mantener los enlaces existentes.

---

# 3. Desarrollo e implementación

## 3.1 Estructura del código

| Carpeta | Contenido |
|---|---|
| [`src/`](../src/), [`include/`](../include/) | Firmware del ESP32 (C++ con Arduino y PlatformIO): `core/`, `sensors/`, `actuators/`, `settings/`, `rules/`, `app/`, `net/`, `input/` y `main.cpp` |
| [`lambda/`](../lambda/) | `vigilante-skill`: paquete `vigilante/`, 20 eventos de prueba, 169 pruebas y scripts de empaquetado |
| [`lambda-almacenamiento/`](../lambda-almacenamiento/), [`lambda-logica/`](../lambda-logica/), [`lambda-reportes/`](../lambda-reportes/) | Una carpeta por Lambda: código, eventos, pruebas y política del rol |
| [`reportes/`](../reportes/) | Dashboard estático `index.html` y su guía |
| [`aws/`](../aws/), [`alexa/`](../alexa/) | Configuraciones exportadas: SQL de las reglas, políticas, tablas y modelo de interacción |
| [`test/`](../test/) | Pruebas C++ del firmware con dobles de hardware, por integrante |
| [`tools/`](../tools/) | Validación de integridad, análisis de mediciones, banco de pruebas del hardware y generador de mockups |
| [`.github/workflows/pruebas.yml`](../.github/workflows/pruebas.yml) | Integración continua: pruebas de las cuatro Lambdas, compilación de los dos entornos del firmware y diez de los trece programas de prueba C++ |

### 3.1.1 Firmware del objeto inteligente

| Módulo | Función y fragmento clave |
|---|---|
| [`LaserEmitter`](../src/actuators/LaserEmitter.cpp) | `applyDesired()` compara el texto exacto con `LASER_ON`/`LASER_OFF` (rechaza `Encendido` u `on` y lo registra en el log). Un valor válido devuelve `true` aunque ya estuviera en ese estado, para que `SmartObject` confirme el `reported` y la skill reciba la confirmación |
| [`BeamSensor`](../src/sensors/BeamSensor.cpp) | `update()`: con el láser apagado, `inactiva`; durante 200 ms tras encenderlo, no lee; si no, filtra DO 30 ms. Solo `libre → cortada` suma `cortes`, sella `ultimo_corte` (0 sin NTP) y activa `cutStarted()` un ciclo. Todas las comparaciones de tiempo son restas sin signo, válidas al desbordar `millis()` |
| [`LaserTripRule`](../src/rules/LaserTripRule.cpp) | Consume `cutStarted()`; en `automatico` o `bloqueo` llama a `lockdown()`, `close()` y, si la alarma está apagada, `turnOn()`, **sin cortocircuito** (evalúa los tres efectos por separado). `clearDesired()` pone `modo`, `puerta`, `alarma` y `origen` en `null` |
| [`OperatingMode::lockdown()`](../src/settings/OperatingMode.cpp) | Pasa a `bloqueo` desde una regla local y devuelve `true` solo si cambió |
| [`SmartObject`](../src/app/SmartObject.cpp) | Evalúa las reglas antes de comprobar la red; `handleDelta()` omite actuadores **y ajustes** con limpieza pendiente; asigna `seq` y solo lo consume cuando el transporte acepta la publicación (un fallo conserva el número para el reintento) |
| [`WifiPortal`](../src/net/WifiPortal.cpp) | Portal no bloqueante con WiFiManager (fragmento abajo); `ensure()` atiende el portal, detecta conexión o pérdida, reintenta cada 5 s y actualiza el LED |
| [`HoldButton`](../src/input/HoldButton.cpp) | Lógica del pulsador que también puede abrir el portal: se activa exactamente una vez a los 3 s de pulsación continua |
| [`main.cpp`](../src/main.cpp) | Registra los sensores, actuadores, ajustes y reglas (`AutoLockRule` → `LaserTripRule` → `AlarmRule`); en el entorno local agrega comandos por serie (`a`/`c` puerta, `l` láser, `u`/`n` modo) |

**Portal cautivo (RF16).**

```cpp
wm_.addParameter(&codeInfo_);                       // código de vinculación, solo lectura
wm_.setConfigPortalBlocking(false);                 // las reglas del Edge siguen corriendo
wm_.setConnectTimeout(PORTAL_CONNECT_TIMEOUT_S);    // 10 s con la red guardada
const bool saved = wm_.getWiFiIsSaved();
wm_.setConfigPortalTimeout(saved ? PORTAL_TIMEOUT_S : 0);  // sin red guardada: sin límite
if (forcePortal) { openPortal("pulsador mantenido al encender"); return; }
if (!wm_.autoConnect(apName_.c_str(), apPassword_)) { /* portal abierto, no bloquea */ }
```

Las credenciales las guarda el ESP32 en su NVS al conectarse: persisten entre reinicios y entre cargas de firmware. WiFiManager se fija a la versión `tzapu/WiFiManager@2.0.17` en [`platformio.ini`](../platformio.ini).

**Tamaños.** En la compilación del 5 de diciembre, el firmware de la demo ocupa el 81,2 % de la flash (1 063 921 de 1 310 720 bytes) y el 14,7 % de la RAM; WiFiManager agrega unos 120 KB. El peor caso del `update` publicado (atributos del láser, `seq` máximo y la limpieza de `desired` de `LaserTripRule`) ocupa 535 B de los 1024 B del búfer de serialización, verificado por una prueba automática.

**Orden de ejecución y recuperación.** En `SmartObject::loop()` se actualizan actuadores y sensores, luego las reglas y al final se comprueba la conexión: la falta de red impide publicar, no decidir. La limpieza de `desired` se acumula entre reglas y se conserva en RAM hasta que una publicación se acepte. No hay cola persistente de lecturas sin red: al reconectar se publica el estado actual, y los cortes acumulados se reconstruyen en la Nube por su número.

### 3.1.2 Funciones Lambda

| Lambda | Archivos | Fragmentos clave |
|---|---|---|
| `vigilante-skill` | [`lambda/vigilante/`](../lambda/vigilante/), eventos `01`–`20` | `DeviceGateway.request_desired()` agrega siempre `origen: voz`; `wait_for()` espera hasta 3 s consultando cada 250 ms; `LaserCommandHandler` registra `comando_laser` con `latencia_ms`; `BeamStatusHandler` arma la respuesta con `speech.beam_status()` y el conteo de cortes |
| `vigilante-almacenamiento` | [`lambda_function.py`](../lambda-almacenamiento/lambda_function.py), eventos `01`–`07` | `FIELDS` valida los atributos nuevos; `iter_cut_records()` recorre todos los números nuevos con un iterador (sin truncar); un error de DynamoDB se propaga para que se reintente el evento completo |
| `vigilante-logica` | [`lambda_function.py`](../lambda-logica/lambda_function.py) | Sin cambios desde la P4 |
| `vigilante-reportes` | [`lambda_function.py`](../lambda-reportes/lambda_function.py), [`exportar_reportes.py`](../lambda-reportes/exportar_reportes.py), eventos `01`–`03` | `parse_params()` rechaza con `400` sin consultar; `query_type()` pagina hasta `MAX_ITEMS` y conserva los más recientes si llega al tope (`truncado`) |

La skill se empaqueta con [`build.ps1`](../lambda/build.ps1) o [`build.sh`](../lambda/build.sh) (`ask-sdk-core` y `python-dateutil < 3`, sin `boto3`). Las otras tres Lambdas solo usan la biblioteca estándar y `boto3`: se despliegan pegando el archivo en la consola.

### 3.1.3 Dashboard de reportes

[`reportes/index.html`](../reportes/index.html) es un solo archivo (HTML, CSS y JavaScript, sin bibliotecas externas). Al abrirlo se pega la Function URL (queda en el navegador, no en el repositorio), se elige el *Thing* y el rango, y se pulsa **Consultar**. Si el extremo Hasta aún no ha pasado (por ejemplo, Hoy hasta las 23:59:59), consulta cada 30 s. Un rango histórico cerrado no se refresca automáticamente. Muestra la hora de la última consulta y su duración; estas cifras no acreditan por sí solas la actualidad de los datos. Con `?demo=1` dibuja datos generados en el navegador, marcados en cada pantalla como "DATOS DE EJEMPLO": sirven para revisar el diseño, no como evidencia. Los colores por origen son los mismos en todas las pantallas (voz azul, edge naranja, nube verde agua, inicio amarillo), con paleta validada para daltonismo; cada gráfico tiene tabla y tooltip accesible con el teclado. Guía completa: [`reportes/README.md`](../reportes/README.md).

## 3.2 Configuraciones en AWS

Todos los recursos están en **`us-east-2`**. Los JSON de [`aws/`](../aws/) usan `<ACCOUNT_ID>`; en las capturas se tapan el ID de cuenta, el endpoint, el Skill ID y la Function URL.

### 3.2.1 AWS IoT Core

| Recurso | Configuración | Cambio en el Proyecto Final |
|---|---|---|
| *Thing* `vigilante-123456` | Shadow clásico; certificado X.509 activo con `vigilante-device-policy` | Reporta `laser`, `barrera`, `cortes`, `ultimo_corte` y `seq` |
| *Thing* `vigilante-654321` | Sin certificado: se usa para probar las reglas editando su Sombra clásica (ALE-PA3) | — |
| Política `vigilante-device-policy` | [`aws/iot-policy.json`](../aws/iot-policy.json): `Connect` solo con client ID = nombre del *Thing*; publicar y suscribirse solo en su propio `shadow/*` | Sin cambios |
| Reglas | §2.10; SQL versión `2016-03-23` | `vigilante_eventos`: la consola indica creación el 5/12/2026; el 9/12/2026 su SQL vigente incluye `laser` y `cortes` ([captura](anexos/final/evidencias/AWS-regla-eventos/regla-eventos-sql.png)). La consola no muestra la fecha de la última edición |

### 3.2.2 Amazon DynamoDB

| Parámetro | `vigilante_vinculaciones` | `vigilante_historico` |
|---|---|---|
| Claves | `userId` (S) | `thingName` (S) + `tipo_ts` (S) |
| Capacidad | Bajo demanda | Bajo demanda |
| TTL | No | Activado en `expira` |
| Índices | Ninguno | Ninguno |

No hubo cambios de tabla en el Proyecto Final: `corte#` y `laser#` son solo prefijos nuevos de `tipo_ts`.

### 3.2.3 Funciones Lambda

| Función | Runtime / memoria / espera | Disparador | Variables de entorno | Rol asignado en la cuenta |
|---|---|---|---|---|
| `vigilante-skill` | Python 3.13 / 256 MB / 10 s | Alexa Skills Kit con verificación del Skill ID | `IOT_ENDPOINT`, `LINKS_TABLE` | `vigilante-lambda-role` (`AWSLambdaBasicExecutionRole` + `vigilante-lambda-minimo`), [rol confirmado en consola](anexos/final/evidencias/IAM-skill/lambda-configuracion-permisos.png) |
| `vigilante-almacenamiento` | Python 3.13 / 128 MB / 10 s | Reglas `vigilante_lecturas` y `vigilante_eventos` | Opcionales: `HISTORY_TABLE`, `THING_PREFIX`, `TTL_DAYS` | `vigilante-almacenamiento-role`, [leído en Configuración › Permisos](anexos/final/evidencias/IAM-almacenamiento/lambda-configuracion-permisos.png) |
| `vigilante-logica` | Python 3.13 / 128 MB / 10 s | Regla `vigilante_deteccion` | `IOT_ENDPOINT` | `vigilante-logica-role` desde el 29/12/2026 ([verificación](anexos/final/evidencias/IAM-logica/README.md)); antes, `PowerUserRole` |
| `vigilante-reportes` | Creada y código actualizado el 9/12/2026; 256 MB y 10 s confirmados en [Configuración general](anexos/final/evidencias/Reportes-despliegue/configuracion-general.png). Runtime Python 3.15, leído de la configuración de la función el 29/12/2026 | Function URL creada, Auth NONE, modo BUFFERED; CORS permite `http://localhost:8000`, solo GET, credenciales false y max age 300. [Configuración transcrita sin URL](anexos/final/evidencias/Reportes-function-url-intento01/configuracion-transcrita-sin-url.json), [GET público 200](anexos/final/evidencias/Reportes-function-url-intento01/resultado-http.json) | Opcionales: `HISTORY_TABLE`, `MAX_DAYS`, `MAX_ITEMS` | `vigilante-reportes-role` con `AWSLambdaBasicExecutionRole` + `vigilante-reportes-rolePolicy` (administrada por el cliente), [Query limitado a la tabla confirmado](anexos/final/evidencias/IAM-reportes/validacion-politicas.json) |

Estado observado antes de actualizar, el 9/12/2026: DynamoDB conserva los 20 cortes de LU-L02 con claves `corte#<fecha>` sin sufijo de número ([exportación original](anexos/final/evidencias/LU-L03-intento01/dynamodb-cortes.csv)). Después, la operadora pegó el archivo actualizado y realizó el Deploy manual de `vigilante-almacenamiento`; la [captura posterior](anexos/final/evidencias/AWS-actualizacion-manual/lambda-codigo-current.png) muestra `Current`, el iterador de cortes y el sufijo `#{:07d}`. [Registro y límites de la evidencia](anexos/final/evidencias/AWS-actualizacion-manual/validacion-despliegue.json). Después de actualizar se observó una lectura persistida de `vigilante-123456` con `seq: 124` y clave `lectura#2026-12-09T07:30:28.762Z#00000000000000000124`; [captura de clave y fecha](anexos/final/evidencias/AWS-lectura-seq124/lectura-clave-y-fecha.png), [captura de seq y uptime](anexos/final/evidencias/AWS-lectura-seq124/lectura-seq-y-uptime.png). Esto acredita el formato de una lectura nueva, no la integridad de una sesión completa. Una captura posterior del ESP32 registra los cortes 51–54: la operadora confirmó una interrupción de preparación antes de los tres cruces de ensayo, correspondientes al grupo 52–54. [Registro completo y aclaración](anexos/final/evidencias/LU-L03-postdeploy-intento02/validacion-operadora.json). La exportación posterior confirma los cuatro eventos 51–54 sin faltantes, inesperados ni duplicados; todos usan `corte#<fecha>#<número de 7 dígitos>` y sus `seq` 135, 137, 139 y 141 coinciden con las publicaciones de corte del monitor. [Cruce por identificador](anexos/final/evidencias/LU-L03-postdeploy-intento02/cruce-cortes.json), [exportación original](anexos/final/evidencias/LU-L03-postdeploy-intento02/dynamodb-cortes.csv). El [cruce completo de esta cohorte](anexos/final/evidencias/LU-L03-postdeploy-intento02/cruce-seq.json), con la [exportación original de lecturas](anexos/final/evidencias/LU-L03-postdeploy-intento02/dynamodb-lecturas.csv), confirma las nueve publicaciones `seq` 134–142 guardadas una vez cada una y sus atributos coincidentes: 9/9 (100 %), más los cuatro cortes 51–54, sin faltantes, inesperados ni duplicados. LU-L07 se ejecutó en la Lambda desplegada: un mensaje con `barrera: rota` fue descartado, con `guardados: 0`; respuesta y log coinciden en el RequestId `2771f01d-d74c-4564-bf67-76b6ff743f3f`, el 9/12/2026 a las 13:22:38.508 UTC. [Log capturado](anexos/final/evidencias/LU-L07-intento02/log-descartado.png), [validación y alcance](anexos/final/evidencias/LU-L07-intento02/validacion-final.json). La medición final de latencia de almacenamiento, incluido el tramo ESP32 → IoT, se documenta en la serie LU-I01 del 18/12/2026: 31/31 muestras dentro de 5 s, media 367,742 ms y máximo 660 ms, con relojes NTP/AWS y su alcance indicado en el [protocolo](anexos/final/evidencias/LU-I01-latencia-completa/README.md). La prueba sintética `LU-dos-cortes`, ejecutada en la Lambda desplegada para `vigilante-654321`, reconstruyó el salto 0 → 2 y conservó dos filas en el mismo segundo: `corte#2026-12-09T14:37:25Z#0000001` y `corte#2026-12-09T14:37:25Z#0000002`, ambas con `reconstruido: true` y `seq: 2`. [Validación en DynamoDB](anexos/final/evidencias/LU-colisiones-intento01/validacion-dynamodb.json), [CSV original](anexos/final/evidencias/LU-colisiones-intento01/dynamodb-dos-cortes.csv). Este ensayo verifica el almacenamiento de cortes agregados; no sustituye las pruebas físicas ni la ruta de Shadow y reglas. Después de la actualización manual indicada de `vigilante-skill` el 9/12/2026, la [consulta de barrera en US responde correctamente](anexos/final/evidencias/Alexa-barrera-US-intento02/consulta-barrera-correcta-US.png), con advertencia de estado antiguo; no se capturó pantalla de carga ni hash del código en AWS. `vigilante-reportes` fue creada manualmente el 9/12/2026 ([creación](anexos/final/evidencias/Reportes-despliegue/funcion-creada.png)) y código cargado con estado Current ([confirmación](anexos/final/evidencias/Reportes-despliegue/codigo-actualizado.png)); memoria 256 MB y timeout 10 s [confirmados](anexos/final/evidencias/Reportes-despliegue/configuracion-general.png), con rol [vigilante-reportes-role](anexos/final/evidencias/IAM-reportes/lambda-configuracion-permisos.png). La invocación Test del evento GET sobre `vigilante-123456`, rango 07:41:15–07:42:30 UTC del 9/12/2026, devuelve 200 y los cuatro cortes 51–54 con los mismos atributos que la exportación de DynamoDB, sin truncamiento. [Respuesta transcrita](anexos/final/evidencias/Reportes-consulta-real-intento01/respuesta-transcrita.json), [log](anexos/final/evidencias/Reportes-consulta-real-intento01/log-consulta.png), [validación](anexos/final/evidencias/Reportes-consulta-real-intento01/validacion-consulta.json). El backend registra 171 ms en esta consulta (una muestra). La política IAM de reportes [ya fue contrastada con la prevista](anexos/final/evidencias/IAM-reportes/validacion-politicas.json): Query solo en la tabla del histórico. La operadora eligió una Function URL pública de solo lectura para la demo ([decisión](anexos/final/evidencias/Reportes-despliegue/decision-acceso-dashboard.json)). La Function URL ya fue configurada con Auth NONE, modo BUFFERED y CORS para `http://localhost:8000` (GET, sin credenciales, max age 300). Un cliente HTTP sin credenciales obtuvo 200 y los cuatro cortes 51–54, con atributos coincidentes con DynamoDB y cabecera Access-Control-Allow-Origin correcta. [Configuración sin URL](anexos/final/evidencias/Reportes-function-url-intento01/configuracion-transcrita-sin-url.json), [resultado HTTP](anexos/final/evidencias/Reportes-function-url-intento01/resultado-http.json), [respuesta](anexos/final/evidencias/Reportes-function-url-intento01/respuesta-http.txt). El GET de este cliente duró 1488,175 ms (n = 1); es una medición de consulta de reportes, no del almacenamiento. La visualización se acredita con las capturas del §5.2 y la actualidad de los datos, con RU-R01. La URL y la captura original que la muestra se conservan solo fuera del repositorio. Capturas en [`anexos/final/`](anexos/final/).

### 3.2.4 Seguridad y mínimo privilegio

| Componente | Permisos mínimos documentados | Qué tiene en la cuenta del curso | Justificación si es más amplio |
|---|---|---|---|
| Certificado del ESP32 | Solo su propio Shadow | La misma política mínima | — |
| Reglas de IoT | `lambda:InvokeFunction` para `iot.amazonaws.com`, limitado al ARN de cada regla | Lo mismo (lo agrega la consola) | — |
| `vigilante-skill` | `GetThingShadow`, `UpdateThingShadow`, `DescribeThing` sobre `thing/vigilante-*`; `GetItem`, `PutItem`, `DeleteItem` sobre `vigilante_vinculaciones` | Rol `vigilante-lambda-role`: `vigilante-lambda-minimo` coincide exactamente con `aws/lambda-role-policy.json` al completar la cuenta; además `AWSLambdaBasicExecutionRole` para logs | Alcance funcional esperado confirmado. [Lista IAM](anexos/final/evidencias/IAM-skill/iam-lista-politicas.png), [JSON](anexos/final/evidencias/IAM-skill/iam-politica-funcional.png), [comparación y alcance](anexos/final/evidencias/IAM-skill/validacion-politicas.json). La política básica de logs conserva el alcance observado para todos los recursos. |
| `vigilante-almacenamiento` | Solo `dynamodb:PutItem` en `vigilante_historico` | Rol `vigilante-almacenamiento-role`; política en línea `vigilante-almacenamiento-minimo`: `Allow dynamodb:PutItem` sobre `arn:aws:dynamodb:us-east-2:<ACCOUNT_ID>:table/vigilante_historico`. También `AWSLambdaBasicExecutionRole` para CloudWatch Logs | El alcance DynamoDB mostrado coincide con el requerido. [Rol](anexos/final/evidencias/IAM-almacenamiento/lambda-configuracion-permisos.png), [lista de políticas](anexos/final/evidencias/IAM-almacenamiento/iam-lista-politicas.png), [JSON](anexos/final/evidencias/IAM-almacenamiento/iam-politica-dynamodb.png), [validación y alcance](anexos/final/evidencias/IAM-almacenamiento/validacion-politicas.json). La política básica de logs conserva el alcance observado para todos los recursos. |
| `vigilante-logica` | `dynamodb:Query` en `vigilante_historico` + `iot:UpdateThingShadow` sobre `thing/vigilante-*` | Rol `vigilante-logica-role`: `AWSLambdaBasicExecutionRole` para logs + política en línea `vigilante-logica-minimo`, igual a [`politica-rol.json`](../lambda-logica/politica-rol.json) al completar la cuenta | Coincide con lo requerido. Hasta el 29/12/2026 usó `PowerUserRole` (`PowerUserAccess`), más amplio de lo necesario; RU-N01 se midió con ese rol. Tras el cambio se invocó la función desplegada sobre el *Thing* de prueba: con el umbral sin cumplir no actuó y con el umbral cumplido escribió el bloqueo en `desired`. [Configuración, pruebas y alcance](anexos/final/evidencias/IAM-logica/README.md) |
| `vigilante-reportes` | Solo `dynamodb:Query` en `vigilante_historico`, además de logs | Rol `vigilante-reportes-role`: `AWSLambdaBasicExecutionRole` + política administrada por el cliente `vigilante-reportes-rolePolicy`, con Allow Query solo sobre `arn:aws:dynamodb:us-east-2:<ACCOUNT_ID>:table/vigilante_historico` | Coincide con la [política prevista](../lambda-reportes/politica-rol.json). [Rol](anexos/final/evidencias/IAM-reportes/lambda-configuracion-permisos.png), [lista](anexos/final/evidencias/IAM-reportes/iam-lista-politicas.png), [JSON](anexos/final/evidencias/IAM-reportes/iam-politica-query-json.png), [validación](anexos/final/evidencias/IAM-reportes/validacion-politicas.json). Logs conservan el alcance observado para todos los recursos. |
| Dashboard | Solo conoce la Function URL; no recibe claves | — | Auth `NONE`: quien conozca la URL y el nombre del *Thing* puede **leer** el historial, pero no escribir. Para un uso real: `AWS_IAM` detrás de CloudFront o Cognito (§8) |

- **Sin access keys en ningún componente:** el ESP32 usa su certificado X.509 (TLS mutuo) y las Lambdas, las credenciales temporales de su rol.
- **Secretos fuera de Git:** `include/secrets.h` (endpoint, *Thing*, certificados y `PORTAL_AP_PASSWORD`) está en `.gitignore`; solo se versiona [`secrets.example.h`](../include/secrets.example.h). La Function URL tampoco se versiona.
- **Verificación automática:** [`test_contratos.py`](../lambda/tests/test_contratos.py) falla si se versiona un secreto, una access key `AKIA…`, un ID de cuenta real o un permiso de más en el rol de la skill; [`test_reportes.py`](../lambda-reportes/tests/test_reportes.py) falla si la política de reportes incluye una acción de escritura.

## 3.3 Configuración en Alexa

| Paso | Dónde | Estado |
|---|---|---|
| Agregar `EncenderLaserIntent`, `ApagarLaserIntent` y `EstadoBarreraIntent` (o pegar el JSON del repositorio en el *JSON Editor*) | *Build › Interaction Model* | Hecho: la captura del 9/12/2026 lista 23 intents, con `EncenderLaserIntent`, `ApagarLaserIntent` y `EstadoBarreraIntent` y el último build correcto del 9/12/2026 a las 12:22 (zona horaria no indicada). [Captura](anexos/final/evidencias/Alexa-intents-laser/intents-laser-23.png). La operadora confirmó que es-MX y es-US tienen la misma lista; la captura no muestra el idioma |
| *Build skill* con 23 intents, 0 errores | *Build* | es-MX: compilación correcta visible el 9/12/2026 a las 12:19 (zona horaria no indicada), 23 intents, 0 errores y 0 advertencias. [Captura](anexos/final/evidencias/Alexa-idiomas/build-MX-correcto.png), [validación](anexos/final/evidencias/Alexa-idiomas/validacion-build-MX.json). es-US: compilación correcta visible el 9/12/2026 a las 12:22, 23 intents, 0 errores y 0 advertencias ([captura](anexos/final/evidencias/Alexa-idiomas/build-US-correcto.png), [validación](anexos/final/evidencias/Alexa-idiomas/validacion-build-US.json)). Las horas se conservan tal como aparecen en consola. |
| Idiomas del build (observación 3 de la P4) | *Build › Language Settings* | Configurados `es-MX` y `es-US`, con Sync Locales desactivado ([lista](anexos/final/evidencias/Alexa-idiomas/lista-idiomas.png)). El modelo exportado de MX tiene 12 intents; el modelo final versionado tiene 23. Se preparó [`interaction-model.es-MX.json`](../alexa/interaction-model.es-MX.json), conservando los 12 intents, diálogos y prompts originales; 23 solicitudes es-MX verificadas localmente con dobles de AWS. MX ya fue guardado y compilado en consola: 23 intents, último build correcto visible el 9/12/2026 a las 12:19, con 0 errores y 0 advertencias ([captura](anexos/final/evidencias/Alexa-idiomas/build-MX-correcto.png), [validación](anexos/final/evidencias/Alexa-idiomas/validacion-build-MX.json)). es-US también tiene build correcto visible el 9/12/2026 a las 12:22, con 23 intents y cero errores/advertencias ([captura](anexos/final/evidencias/Alexa-idiomas/build-US-correcto.png)). Configuración de idiomas y builds documentados; las pruebas de reconocimiento y funcionamiento se evaluan por separado. [Comparación y alcance](anexos/final/evidencias/Alexa-idiomas/comparacion-modelo-MX.json). |
| Subir el `.zip` nuevo a `vigilante-skill` | Lambda › *Code* › *Upload from .zip* | Actualización manual indicada el 9/12/2026. La consulta posterior en US ya responde sobre la barrera ([captura](anexos/final/evidencias/Alexa-barrera-US-intento02/consulta-barrera-correcta-US.png)). Evidencia funcional del manejador; no se obtuvo captura de carga ni hash de AWS. |
| Simulador en *Development* con *Skill I/O* | *Test* | Apertura y consulta "cómo está la barrera" correctas en Spanish (US) y Spanish (MX), el 9/12/2026 ([US](anexos/final/evidencias/Alexa-barrera-US-reconexion/consulta-US-sin-aviso-desconexion.png), [MX](anexos/final/evidencias/Alexa-barrera-MX-intento01/apertura-y-consulta-barrera-MX.png), [alcance MX](anexos/final/evidencias/Alexa-barrera-MX-intento01/validacion-consulta-MX.json)). El error inicial de despacho se corrigió tras actualizar el backend ([diagnóstico previo](anexos/final/evidencias/Alexa-error-barrera-US-intento01/diagnostico-cloudwatch.json)); una lectura reciente en AWS confirma comunicación del objeto ([validación](anexos/final/evidencias/Alexa-barrera-US-reconexion/validacion-reconexion.json)). Paquete local comprobado con 169 pruebas de fuente y 46 solicitudes desde el ZIP ([detalle](anexos/final/evidencias/Alexa-paquete-final/validacion-paquete.json)). No acredita reconocimiento de audio ni tiempos físicos de actuación. |

El endpoint, el Skill ID y la verificación del Skill ID en el disparador no cambian. El segundo usuario de Alexa se demuestra como en la P3 (§3.3 de la P4).

## 3.4 Configuración del acceso a datos de los reportes

| Dato | Valor |
|---|---|
| Función | `vigilante-reportes`, handler `lambda_function.lambda_handler` |
| Function URL | Auth `NONE`; la URL no se versiona |
| CORS | *Allow origin*: `http://localhost:8000` · *Allow methods*: `GET` · *Max age*: 300 |
| Frecuencia de actualización | El dashboard consulta cada 30 s mientras el rango incluye hoy |
| Logs | `/aws/lambda/vigilante-reportes`: una línea JSON por petición (`consulta` con registros y `latencia_ms`, o `rechazado`) |
| Plan B | `python lambda-reportes/exportar_reportes.py vigilante-123456 --cada 30` escribe `reportes/datos.json`; en el dashboard, **Abrir JSON** |

Pasos detallados: [`lambda-reportes/README.md`](../lambda-reportes/README.md#configuración-en-aws-alejandro).

---

# 4. Pruebas y validaciones

## 4.1 Condiciones de las mediciones

Las pruebas siguen las condiciones del §2.2 del enunciado, aprendidas de la revisión de la P4:

1. **Objeto físico.** Todas las mediciones de §4.3 a §4.6 se hacen con `vigilante-123456` y el montaje final, con el firmware `esp32dev-aws` cargado, el `.zip` nuevo de la skill, las Lambdas desplegadas y la LDR calibrada. El *Thing* de prueba solo se usa para ALE-PA3.
2. **Al menos 10 repeticiones** por tiempo medido; se informan la **media y el máximo**. Una sola corrida no verifica un requerimiento.
3. **Integridad por identificador:** cada publicación lleva `seq` y cada corte su número; se cruzan uno a uno con las filas de DynamoDB de la misma sesión, con [`tools/validar_integridad_final.py`](../tools/validar_integridad_final.py), que informa faltantes, inesperados y duplicados aunque los totales coincidan.
4. **Evidencias en el repositorio:** monitor serie completo con marca de tiempo (`monitor_filters = time`), exportaciones de CloudWatch y DynamoDB y fotos de la maqueta final en [`docs/anexos/final/`](anexos/final/) (o enlazados desde allí con acceso verificado).
5. **Sesiones fechadas:** las mediciones se hicieron el 9, 16, 17, 18, 28 y 29 de diciembre de 2026; cada registro anota fecha, hora, *Thing*, sesión (arranque) y versión del firmware.
6. Lo que no se mida se declara **No verificado**, nunca "Aprobado".

**Cómo medir con el monitor serie.** El monitor de PlatformIO antepone a cada línea la hora del PC (`time`), con milisegundos. El tiempo es la hora de la línea de la acción menos la de la línea del estímulo, ambas del mismo reloj. Mide el momento en que el firmware da la orden, no el movimiento físico del actuador. El retardo propio del PIR se informa aparte del tiempo de reacción del firmware.

## 4.2 Pruebas automáticas

No necesitan cuenta de AWS ni hardware. La integración continua ([`.github/workflows/pruebas.yml`](../.github/workflows/pruebas.yml)) las ejecuta en cada *push*, compila los dos entornos del firmware y el banco de pruebas del hardware. Resultados de la ejecución local del **28 de diciembre de 2026** sobre el commit `4146e3c` ([salida](anexos/final/pruebas-automaticas-20261228.txt)):

| Suite | Pruebas | Qué cubre | Resultado |
|---|---:|---|---|
| Skill [`lambda/tests/`](../lambda/tests/) | 169 | RF4–RF9, modos, parámetros, alarma, **láser y barrera** (`test_laser.py`, 23), guion del simulador y contratos entre capas con los 23 intents | ✅ 169/169 |
| Lógica [`lambda-logica/tests/`](../lambda-logica/tests/) | 15 | Ventana, borde, paginación, modo manual, mensajes inválidos | ✅ 15/15 |
| Almacenamiento [`lambda-almacenamiento/tests/`](../lambda-almacenamiento/tests/) | 34 (+ 52 subcasos) | Validación de los atributos nuevos; `corte#` con `bloqueo` verdadero y falso; dos cortes del mismo segundo; incremento +2; 125 cortes sin truncar; reintento idempotente; fallo parcial de DynamoDB; lecturas del mismo milisegundo separadas por `seq`; `barrera: "rota"` descartada; cruce por identificador | ✅ 34/34 |
| Reportes [`lambda-reportes/tests/`](../lambda-reportes/tests/) | 23 | Parámetros inválidos sin consultar, solo `GET`, filtros por *Thing*/tipo/fecha, `corte#` y `laser#`, paginación, tope con los más recientes, última lectura fuera del rango, política con solo `Query`, ítems generados con el código real del almacenamiento | ✅ 23/23 |
| **Total Python** | **241** | | ✅ |

**Dashboard, 9 de diciembre de 2026.** El rediseño de RF17 se verificó con **25/25 comprobaciones Node** de criterios y construcción de las cinco pantallas en un DOM mínimo, sin acceso al navegador ([suite](../reportes/tests/seguridad.test.cjs)). El servidor local devuelve el HTML actualizado con HTTP 200. Estas comprobaciones no son pruebas de hardware. La revisión visual se hizo después con las capturas del §5.2, y la actualidad RU-R01 se midió el 28/12/2026 (§4.4).

| Programa C++ ([`test/`](../test/)) | Qué cubre | Resultado |
|---|---|---|
| `test_firmware` | PIR, servo y reportes: calentamiento, flancos, eventos, latido, reintento, reconexión, `seq` | ✅ |
| `test_hardware` | Filtro del PIR y calibración del servo | ✅ |
| `test_edge` | `AutoLockRule`: manual/automático/bloqueo, cierre sin red, delta antiguo, limpieza atómica | ✅ |
| `test_alarm` | `AlarmRule`: bloqueo, 30 s, voz/nube, desborde de `millis()`, sin red | ✅ |
| `test_laser_trip` | `LaserTripRule`: manual no actúa; automático → bloqueo + cierre + alarma; rearme en bloqueo; conserva el plazo de la alarma; sin red; un delta viejo de `modo` no deshace el bloqueo; reintento; ajustes no protegidos se siguen aplicando | ✅ |
| `test_laser` | `LaserEmitter`: arranca encendido, rechaza valores inválidos, no reinicia `onSinceMs()`; `lockdown()` cambia una vez; delta de voz del láser; tamaño del peor `update` (535 B < 1024 B) | ✅ |
| `test_portal` | `HoldButton`: se activa a los 3 s y una sola vez; un toque o un rebote no; desborde de `millis()`; arranque sin pulsador no espera | ✅ |
| `test_beam` | `BeamSensor`: espera de 200 ms, filtro de 30 ms (29 ms no cuenta), `cutStarted()` un ciclo, láser apagado no cuenta, armar con el haz tapado no cuenta, sin NTP `ultimo_corte = 0`, desborde de `millis()` | ✅ |
| `test_usb_door` | `UsbDoorRule`: puerta por USB sin red, apertura solo en `manual`, limpieza de `desired` | ✅ |
| `test_wifi_usb` | `WifiPortal`: pausa y restauración de la radio por USB; se rechaza con el portal abierto | ✅ |
| `test_pending_publication` | `PendingPublication`: paquete inmutable, reintento, ACK correspondiente, rechazo y desborde del reloj | ✅ |
| `test_async_report` | `SmartObject` mientras espera el ACK: las reglas del Edge siguen, `seq` no cambia y el estado nuevo se publica después | ✅ |
| `test_shadow_ack` | `ShadowClient`: reenvía la misma trama, reconecta y confirma por `clientToken` | ✅ (compilado aparte, sin `test/luciana/stubs`) |

La integración continua no ejecuta `test_pending_publication`, `test_async_report` ni `test_shadow_ack`. Salidas anteriores conservadas: [`lu-pruebas-almacenamiento.txt`](anexos/final/lu-pruebas-almacenamiento.txt), [`lu-pruebas-laser-trip.txt`](anexos/final/lu-pruebas-laser-trip.txt), [`lu-pruebas-firmware-seq.txt`](anexos/final/lu-pruebas-firmware-seq.txt). Compilación del firmware (Alejandro, 5 de diciembre): `pio run -e esp32dev` y `pio run -e esp32dev-aws` con la plantilla de secretos, sin advertencias en los archivos del proyecto; la integración continua repite ambas en cada *push*.

**Errores encontrados por las pruebas y corregidos en el Proyecto Final:**

| Hallazgo | Causa | Corrección |
|---|---|---|
| Al reconectar, el bloqueo hecho por la barrera sin red se deshacía | `handleDelta()` protegía los actuadores con limpieza pendiente, pero no los ajustes: el `get/accepted` traía un `desired.modo: automatico` viejo | Mismo filtro para los ajustes (`19717b2`); prueba en `test_laser_trip` |
| Dos cortes del mismo segundo se pisaban en DynamoDB | La clave `corte#<fecha al segundo>` no era única | Clave `corte#<fecha>#<número de 7 dígitos>` (`5f80326`) |
| Varios cortes acumulados sin red se guardaban como uno solo | Solo se comparaba el contador anterior con el actual | Una fila por cada número nuevo, marcada `reconstruido` (`5f80326`) |
| Dos lecturas del mismo milisegundo compartían clave, y no había forma de cruzar publicaciones por identificador | La clave de lectura era solo la fecha | `seq` por publicación y clave `lectura#<fecha>#<seq>` (`be3be75`) |
| La integración continua no ejecutaba las pruebas del láser y del portal | Faltaban los pasos en el *workflow* | Pasos nuevos para `test_laser`, `test_portal`, `test_laser_trip` y `test_beam` |

## 4.3 Plan de pruebas con el objeto físico

Registro de cada repetición: [`mediciones.csv`](anexos/final/mediciones.csv), una fila por repetición con el ID de la prueba en la columna `prueba`. Quien mide completa `fecha`, `thingName`, `sesion`, `valor_ms` o `valor_conteo`, `resultado` y `evidencia`, y cambia `estado` a `Medido`. [`tools/analizar_mediciones.py`](../tools/analizar_mediciones.py) calcula la media, el máximo y el estado de cada prueba.

| ID | RF / RNF | Procedimiento | Valor declarado | Resp. | Fila en el registro |
|---|---|---|---|---|---|
| ALE-L01 | RF21, RNF8 | `automatico`, la mano corta el haz; monitor serie, de `[Barrera] Corte detectado` a `[Alarma] Encendida`. 10 veces | ≤ 1 s | Alejandro | `ALE-L01` |
| ALE-L02 | RF21, RNF8 | Mismo registro del monitor serie, hasta `[Puerta] Cerrando`. 10 veces | ≤ 1 s | Alejandro | `ALE-L02` |
| ALE-E01 | RF13, RNF8 | `automatico`, pasada frente al PIR; monitor serie, de `[PIR] Movimiento detectado` a `[Puerta] Cerrando`. 10 veces | ≤ 1 s | Alejandro | `ALE-E01` |
| ALE-E02 | RF13, RNF8 | `bloqueo`, pasada frente al PIR; monitor serie, de `[PIR] Movimiento detectado` a `[Alarma] Encendida`. 10 veces | ≤ 1 s | Alejandro | `ALE-E02` |
| ALE-W01 | RF16, RNF12 | Red nueva desde el teléfono: `[Portal] Abierto` → `[WiFi] Conectado`. 10 veces | ≤ 2 min | Alejandro | `ALE-W01` |
| ALE-W02 | RF16, RNF12 | Contraseña incorrecta 3 veces; luego la correcta | El portal sigue disponible | Alejandro | `ALE-W02` |
| ALE-W03 | RF16, RNF12 | Hotspot apagado al encender: reinicio → `[Portal] Abierto`; cortar el haz con el portal abierto. 10 veces | ≤ 15 s; en `manual`, el corte se cuenta y no bloquea | Alejandro | `ALE-W03` |
| ALE-PA3 | RF10, RF12 | 4 documentos en la Sombra clásica de `vigilante-654321` (guía del láser, Parte 2.4) | `lectura#`; `corte#` con `bloqueo: true`; `laser#` con origen `voz`; `barrera: "rota"` descartada | Alejandro | `ALE-PA3` |
| ALE-C01 | RNF11 | Cálculo con precios de lista y captura de facturación del mes | < USD 1 / mes | Alejandro | `ALE-C01` |
| LU-L02 | RF20, RNF14 | 20 cruces de la mano a velocidad normal | 20 cortes; `cortes` sube de 1 en 1 | Luciana | `LU-L02` |
| LU-L03 | RNF6 | Cruzar los `cortes` del monitor serie con las filas `corte#`, por *Thing* y sesión | 0 faltantes, 0 duplicados | Luciana | `LU-L03` |
| LU-L04 | RNF14 | 10 min sin cruzar, luz de la sala encendida | 0 cortes | Luciana | `LU-L04` |
| LU-L05 | RF21, RNF10 | `automatico`, radio WiFi desconectada por USB con `w`; cortar el haz y reconectar con `r`. 10 veces; router encendido | Cierre, alarma y bloqueo sin WiFi; estado conservado al reconectar y reportes contrastados en el historial AWS | Luciana | `LU-L05` |
| LU-A01 | RNF10 | `bloqueo`, radio WiFi desconectada por USB con `w`; una pasada frente al PIR y esperar el apagado antes de reconectar con `r`. 10 veces; router encendido | La alarma suena y se apaga sola a los 30 ± 1 s, sin WiFi hasta el apagado | Luciana | `LU-A01` |
| LU-R01 | RF3, RNF5 | `manual`, puerta abierta; desactivar radio WiFi por USB con `w` al menos 60 s, decir "cierra la puerta" durante el corte y restaurar con `r`. 10 veces; router encendido | Delta pendiente aplicado y reported cerrado en ≤ 30 s; cierre físico observado sin repetir la orden | Luciana + Rubén | `LU-R01` |
| LU-I01 | RNF6, RNF7 | Sesión con red: cruzar cada `seq` publicado con `lectura#…#seq`; tramo regla → log `guardado` | ≥ 99 % guardado; latencia ≤ 5 s | Luciana | `LU-I01` |
| LU-L07 | RF11, RNF6 | Enviar `barrera: "rota"` (Lambda desplegada) | `descartado`, ninguna escritura | Luciana | `LU-L07` |
| LU-L08 | RNF1, RNF4 | Sistema completo ≥ 60 min: guion de voz, cortes y pasadas cada 5 min; dashboard abierto | 0 reinicios; datos del periodo en los reportes; latido 60 ± 1 s; evento ≤ 1 s | Luciana | `LU-L08` |
| RU-V01 | RF22, RNF3 | "enciende el láser" y "apaga el láser", 10 veces cada una; `latencia_ms` de `comando_laser` | ≤ 3 s | Rubén | `RU-V01` |
| RU-V02 | RF5, RNF3 | En `manual`, 10 ciclos de "abre la puerta" y "cierra la puerta". Esperar cada respuesta y movimiento; verificar observación física, monitor UART y logs `comando_puerta`, sin video | ≤ 3 s de sondeo de confirmación Shadow; cambio físico observado | Rubén | `RU-V02` |
| RU-V03 | RF13 | "enciende la alarma" y esperar el apagado automático. 10 veces | 30 ± 1 s | Rubén | `RU-V03` |
| RU-N01 | RF13, RNF9 | `automatico`, `max_detecciones = 3`, `ventana_min = 1`; 3 pasadas; 3.ª detección → `[Alarma] Encendida`. 10 veces, más una prueba negativa con 2 detecciones | ≤ 5 s; con 2 detecciones, `sin_accion` | Rubén | `RU-N01` |
| RU-P01 | RF1, RNF2 | 20 pasadas a 11 cm en el montaje final; 10 min sin presencia | ≥ 95 %; 0 falsos positivos | Rubén | `RU-P01` |
| RU-R01 | RF17, RNF13 | Provocar un evento; `fecha` del registro en DynamoDB frente a la hora "Actualizado" en que aparece. 10 veces | ≤ 60 s | Rubén | `RU-R01` |

## 4.4 Resultados de las pruebas con el objeto físico

Sesiones de medición: 9, 16, 17, 18, 28 y 29 de diciembre de 2026 (UTC−04:00); las horas de cada ensayo están en su evidencia. El monitor serie se conserva completo y por separado en la carpeta de cada prueba, dentro de [`evidencias/`](anexos/final/evidencias/). No se registró el commit del firmware cargado en cada sesión; para ALE-L01 y ALE-L02 se guardaron las huellas de las fuentes y del binario ([detalle](anexos/final/evidencias/ALE-L01-L02-intento01/README.md)). La liberación del servo en `DoorLock` se corrigió el 28/12/2026, después de las mediciones de puerta y barrera; el movimiento de la puerta con esa versión se comprobó en el guion del 29/12 (§4.5).

### Barrera láser y reglas del Edge

| ID | n | Media | Máximo | Valor declarado | Estado | Evidencia |
|---|---:|---:|---:|---|---|---|
| ALE-L01 corte registrado → orden de alarma | 10 | 13,3 ms | 16,0 ms | ≤ 1 s | 10/10 órdenes registradas dentro del umbral; sonido confirmado por la operadora | [Monitor, análisis y alcance](anexos/final/evidencias/ALE-L01-L02-intento01/README.md) |
| ALE-L02 corte registrado → orden de cierre | 10 | 9,2 ms | 10,7 ms | ≤ 1 s | 10/10 órdenes registradas dentro del umbral; cierre físico confirmado por la operadora | [Monitor y diez muestras](anexos/final/evidencias/ALE-L01-L02-intento01/analisis-final.json) |
| ALE-E01 PIR registrado → orden de cierre | 10 | 5,8 ms | 7,6 ms | ≤ 1 s | 10/10 órdenes registradas dentro del umbral; cierre físico confirmado por la operadora | [Monitor y muestras](anexos/final/evidencias/ALE-E01-PIR-cierre-intento01/README.md) |
| ALE-E02 PIR registrado → orden de alarma | 10 | 4,9 ms | 7,6 ms | ≤ 1 s | 10/10 órdenes registradas dentro del umbral; sonido confirmado por la operadora | [Monitor y muestras](anexos/final/evidencias/ALE-E02-PIR-alarma-intento01/README.md) |
| LU-L02 20 cruces | 20 | — | — | 20 cortes de 1 en 1 | Medido: 20/20 | [Monitor serie](anexos/final/evidencias/LU-L02-intento01/monitor-serie.log), [validación](anexos/final/evidencias/LU-L02-intento01/validacion-operadora.json); contador 23 → 43, 9/12/2026 |
| LU-L04 10 min sin cruzar | 1 | — | — | 0 cortes | Medido: 0 en 600 s | [Monitor serie](anexos/final/evidencias/LU-L04-intento01/monitor-serie.log), [validación y criterio temporal](anexos/final/evidencias/LU-L04-intento01/validacion-operadora.json); contador 50 → 50, `uptime_s` 321 → 921; condiciones confirmadas por la operadora, 9/12/2026 |
| LU-L05 corte sin red | 10 | — | — | Bloquea; `origen: edge` al reconectar | Medido: 10/10 cierres y alarmas sin WiFi, 10/10 bloqueos conservados y reportes posteriores persistidos | [Método, monitor y cruce AWS](anexos/final/evidencias/LU-L05-radio-usb-intento02/README.md) |
| LU-A01 alarma sin red | 10 | 29,996 s | 29,998 s | Suena y se apaga a los 30 ± 1 s | Medido: 10/10 sonidos y apagados automáticos confirmados sin WiFi; duración entre líneas UART | [Diez muestras, monitores y confirmaciones](anexos/final/evidencias/LU-A01-radio-usb-10-ensayos/README.md) |


**Sesión de barrera del 16/12/2026 (UTC−04:00).** ALE-L01 y ALE-L02 comparten diez cortes físicos, contadores 6–15, con la puerta abierta, alarma apagada y modo automático antes de cada corte. Los diez pasaron a bloqueo con `origen: edge`, orden de cierre y orden de alarma; la operadora confirmó los diez cierres y sonidos. Se restaron las marcas UTC de recepción de las líneas del monitor en el mismo PC. Los intervalos incluyen transporte USB y planificación del PC; no cuantifican el giro completo del servo ni el instante físico del primer sonido. Las detecciones PIR cercanas registradas ocurrieron después de ambas órdenes, como se detalla en la revisión de causalidad por ensayo. [Evidencias y método](anexos/final/evidencias/ALE-L01-L02-intento01/README.md).

**ALE-E01, 2026-12-16 (UTC−04:00).** Diez detecciones con las condiciones iniciales del protocolo y diez órdenes de cierre registradas en ≤ 1 s. La operadora confirmó los diez efectos físicos. No hubo corte de barrera ni delta durante el intervalo de respuesta. Los tiempos se obtienen de las marcas UTC de recepción UART del PC y no incluyen una medición del retardo del PIR desde la pasada física ni de la actuación física completa. [Trazabilidad, eventos adicionales y límites](anexos/final/evidencias/ALE-E01-PIR-cierre-intento01/README.md).

**ALE-E02, 2026-12-17 (UTC−04:00).** Diez detecciones con las condiciones iniciales del protocolo y diez órdenes de alarma registradas en ≤ 1 s. La operadora confirmó los diez efectos físicos. No hubo corte de barrera ni delta durante el intervalo de respuesta. Los tiempos se obtienen de las marcas UTC de recepción UART del PC y no incluyen una medición del retardo del PIR desde la pasada física ni de la actuación física completa. [Trazabilidad, eventos adicionales y límites](anexos/final/evidencias/ALE-E02-PIR-alarma-intento01/README.md).


**LU-L05, 17/12/2026.** Diez desconexiones reales de la radio WiFi por USB, manteniendo el ESP32 alimentado y el router encendido. Antes de cada una se prepararon modo automático, puerta abierta, alarma apagada y barrera libre. La operadora confirmó los diez cierres y sonidos durante la desconexión. Al restaurar la radio, los diez reportes conservaron `modo: bloqueo`, `puerta: cerrada` y `origen: edge`; sus `seq`, `uptime_s`, cortes y estados coinciden con diez lecturas recuperadas de DynamoDB por la Function URL de solo lectura. En la primera desconexión hubo un corte adicional, conservado en el monitor y en el historial: once interrupciones en diez ensayos, no once repeticiones. El diagnóstico previo y los ajustes con WiFi activo quedan separados de las muestras. Este procedimiento verifica la falta de WiFi mediante control USB, no el apagado físico del punto de acceso, y no sustituye LU-A01 ni LU-R01. [Evidencias y límites](anexos/final/evidencias/LU-L05-radio-usb-intento02/README.md).


**LU-A01, 17/12/2026 (UTC−04:00).** Diez activaciones de la alarma por PIR en modo bloqueo, con la radio WiFi del ESP32 desactivada por USB durante todo el intervalo de encendido. La operadora confirmó el sonido y apagado automático en las diez. La duración media entre las líneas UART `Encendida` y `Apagada` fue 29,995713 s, con mínimo 29,992211 s y máximo 29,997542 s: las diez están dentro de 30 ± 1 s. No se registró reconexión, delta ni reinicio entre la desconexión y el apagado de cada ensayo. Después se restauró la radio y se comprobaron diez reportes UART con modo bloqueo, puerta cerrada, alarma apagada y origen `edge`. Se conservan las dos sesiones originales, de tres y siete ensayos, con sus confirmaciones y huellas SHA-256. Los tiempos incluyen transporte USB y planificación del PC; la observación auditiva se registra por separado. El router permaneció encendido y esta serie no verifica una orden de voz pendiente al reconectar (LU-R01). [Evidencias y alcance](anexos/final/evidencias/LU-A01-radio-usb-10-ensayos/README.md).

### Configuración de red (portal cautivo)

| ID | n | Media | Máximo | Valor declarado | Estado | Evidencia |
|---|---:|---:|---:|---|---|---|
| ALE-W01 red nueva | 10 | 30,5 s | 38,8 s | ≤ 2 min | Aprobado | [monitor y análisis](anexos/final/evidencias/ALE-W01-W03-intento01/README.md) |
| ALE-W02 contraseña incorrecta | 3 | — | — | El portal sigue disponible | Aprobado | [monitor y análisis](anexos/final/evidencias/ALE-W02-intento01/README.md) |
| ALE-W03 red guardada caída | 10 | 12,0 s | 12,1 s | ≤ 15 s; el corte se cuenta y no bloquea | Aprobado | [monitor y análisis](anexos/final/evidencias/ALE-W01-W03-intento01/README.md) |

**ALE-W01 y ALE-W03, 28/12/2026 (UTC−04:00).** En cada ciclo se apagó el *hotspot* guardado, se reinició el objeto y, desde un teléfono, se eligió otra red en el portal, alternando dos *hotspots*. ALE-W01 reúne nueve conexiones de esa sesión y una del 9/12/2026 ([monitor serie](anexos/final/evidencias/RU-V01-laser-intento03/monitor-serie.log)); el tiempo incluye lo que tarda la persona en elegir la red y escribir la contraseña. Hubo además un intento sin conexión el 28/12 a las 17:59, de causa no determinada, que no se incluye en los tiempos. ALE-W03 se mide desde el mensaje de reinicio del ESP32 (`rst:`). En una sesión aparte del mismo día, con el portal abierto y el objeto en `manual`, el monitor registró los cortes #1 a #14 sin saltos en la numeración y ninguna orden de puerta, alarma o cambio de modo.

**ALE-W02, 28/12/2026 (UTC−04:00).** En un solo ciclo, sin reiniciar el objeto, se escribieron tres contraseñas incorrectas a propósito, según confirmó el operador. Las tres conexiones fallaron y después de cada una el portal aceptó otro intento. El objeto quedó conectado a las 18:31:28, tras otros tres envíos.

### Voz y Nube

| ID | n | Media | Máximo | Valor declarado | Estado | Evidencia |
|---|---:|---:|---:|---|---|---|
| RU-V01 encender láser | 10 | 602,7 ms de sondeo | 852 ms | ≤ 3 s de confirmación | 10/10 confirmados en Shadow y cambios físicos confirmados por la operadora | [CSV original](anexos/final/evidencias/RU-V01-laser-intento03/cloudwatch-original.csv), [análisis y cruce](anexos/final/evidencias/RU-V01-laser-intento03/analisis-cloudwatch.json), [confirmación física](anexos/final/evidencias/RU-V01-laser-intento03/confirmacion-fisica-operadora.json). Serie del 9/12/2026, 20:38–20:43 UTC; entrada por texto en simulador. |
| RU-V01 apagar láser | 10 | 741,9 ms de sondeo | 2694 ms | ≤ 3 s de confirmación | 10/10 confirmados en Shadow y cambios físicos confirmados por la operadora | [CSV original](anexos/final/evidencias/RU-V01-laser-intento03/cloudwatch-original.csv), [análisis y cruce](anexos/final/evidencias/RU-V01-laser-intento03/analisis-cloudwatch.json), [monitor UART](anexos/final/evidencias/RU-V01-laser-intento03/monitor-serie.log). Sin esperas agotadas en estas veinte órdenes. |
| RU-V02 abrir puerta | 10 | 1091,3 ms de sondeo | 1397 ms | ≤ 3 s de sondeo de confirmación Shadow | Medido: 10/10 confirmados; aperturas físicas observadas por la operadora | [CSV original](anexos/final/evidencias/RU-V02-puerta-intento01/cloudwatch-original.csv), [análisis y cruce](anexos/final/evidencias/RU-V02-puerta-intento01/analisis-cloudwatch.json), [observación física](anexos/final/evidencias/RU-V02-puerta-intento01/confirmacion-operadora.json) |
| RU-V02 cerrar puerta | 10 | 1239,1 ms de sondeo | 2430 ms | ≤ 3 s de sondeo de confirmación Shadow | Medido: 10/10 confirmados; cierres físicos observados por la operadora | [Monitor UART](anexos/final/evidencias/RU-V02-puerta-intento01/monitor-serie.log), [análisis y cruce](anexos/final/evidencias/RU-V02-puerta-intento01/analisis-cloudwatch.json), [protocolo](anexos/final/evidencias/RU-V02-puerta-intento01/README.md) |
| RU-V03 apagado de la alarma encendida por voz | 10 | 29,995 s | 29,996 s | 30 ± 1 s | Medido: 10/10 dentro de ± 1 s, sin orden de apagado; la operadora escuchó bien el buzzer | [Ciclos, 10 órdenes en CloudWatch y alcance](anexos/final/evidencias/RU-V03-alarma-intento01/README.md) |
| RU-N01 regla de la Nube | 10 | 627,625 ms UART | 762,064 ms UART | ≤ 5 s | Medido: 10/10 órdenes dentro del límite, diez bloqueo_activado y respuestas con origen nube; sonido confirmado; primer pitido físico sin cronometrar | [Protocolo y diez muestras](anexos/final/evidencias/RU-N01-regla-nube/README.md), [cruce](anexos/final/evidencias/RU-N01-regla-nube/analisis-final.json) |
| RU-N01 prueba negativa | 1 | — | — | sin_accion con 2 detecciones | Medido: dos decisiones sin_accion con totales 1 y 2; sin bloqueo ni sonido | [CSV original](anexos/final/evidencias/RU-N01-regla-nube/cloudwatch-original.csv), [confirmación](anexos/final/evidencias/RU-N01-regla-nube/confirmacion-operadora.json) |
| RU-P01 PIR a 11 cm | 20 | — | — | ≥ 95 %; 0 falsos positivos | Medido: 20 de 20 pasadas detectadas (100 %) a 11 cm, el espacio de la maqueta; conteo anotado y cruzado con el monitor serie | [Conteo, monitor y alcance](anexos/final/evidencias/RU-P01-deteccion-intento01/README.md), [`deteccion-final.csv`](anexos/final/evidencias/RU-P01-deteccion-intento01/deteccion-final.csv) |
| LU-R01 orden pendiente al reconectar | 10 | 3,659 s | 3,735 s | ≤ 30 s | Medido: 10/10 cierres físicos sin repetir la orden; tiempo desde reactivar la radio hasta reported cerrado por UART | [Monitor, diez muestras y confirmaciones](anexos/final/evidencias/LU-R01-radio-usb-10-ensayos/README.md) |

RU-V01 presenta la serie de veinte órdenes del 9/12/2026, consultada en CloudWatch entre 20:38 y 20:43 UTC (16:38–16:43 UTC-04). Las diez órdenes de cada tipo alternaron apagado y encendido. El CSV contiene veinte RequestId distintos, todos con `confirmado: true`; media de sondeo 672,3 ms y máximo 2694 ms. El monitor registra los veinte cambios en modo manual y la operadora confirma haberlos observado físicamente. La operadora percibió el apagado y encendido como inmediatos al enviar la orden; esta apreciación visual es cualitativa y no añade un tiempo físico numérico. Durante el intervalo de órdenes no aparecen reinicios ni reconexiones MQTT; el RSSI de los reportes de cambio está entre −56 y −51 dBm. El reinicio, el portal y el guardado de red que precedieron al primer apagado pertenecen a la preparación. `latencia_ms` mide el sondeo de `reported` después de enviar `desired`; excluye el reconocimiento de voz y la escritura previa del Shadow. El umbral de confirmación se cumple en esta serie. El tiempo físico total de voz a efecto no está cuantificado. [Protocolo, datos y alcance](anexos/final/evidencias/RU-V01-laser-intento03/README.md).

RU-V02 comprende diez ciclos de apertura y cierre (veinte órdenes) en modo manual el 9/12/2026, con rango consultado 20:59–21:05 UTC (16:59–17:05 UTC-04). Los veinte logs `comando_puerta` tienen `confirmado: true` y veinte RequestId distintos. El monitor registra los veinte cambios alternados y la operadora confirma que la puerta abrió y cerró correctamente en todos. No aparecen reinicios ni reconexiones MQTT durante los ciclos. La media general del sondeo es 1165,2 ms y el máximo 2430 ms. Cada orden ocupa una fila en `mediciones.csv`: diez ciclos generan veinte mediciones individuales. `reported.puerta` representa el estado del actuador y no un sensor de contacto independiente; el cambio físico se acredita con la observación de la operadora. Los tiempos son de confirmación Shadow, sin cuantificar el recorrido físico total de voz a efecto. [Fuentes y alcance](anexos/final/evidencias/RU-V02-puerta-intento01/README.md).


**LU-R01, 18/12/2026 (UTC−04:00).** Diez ensayos con modo manual, puerta abierta y radio WiFi del ESP32 apagada por USB. Durante cada desconexión, la operadora envió "cierra la puerta" por Alexa, comunicó que la orden quedó sin confirmar y observó que la puerta seguía abierta. Se restauró la radio después de al menos 60 s: las desconexiones registradas duraron entre 71,406 y 100,766 s. En los diez ensayos se observó la secuencia WiFi conectado, delta pendiente, orden de cierre y reported cerrado con origen `voz`; la operadora confirmó el cierre físico sin repetir la orden. La media desde el reconocimiento UART de `r` hasta reported cerrado fue 3,6593 s y el máximo 3,735 s. Desde WiFi conectado, la media fue 3,1765 s y el máximo 3,422 s. Las duraciones usan el reloj monótono de recepción del PC, incluyen transporte USB y no cuantifican el giro completo del servo ni el tiempo total voz al efecto. El router permaneció encendido y esta variante no ensaya el apagado físico del hotspot ni el portal de configuración. [Monitor completo, trazabilidad y límites](anexos/final/evidencias/LU-R01-radio-usb-10-ensayos/README.md).

### PIR: detección en la maqueta y reposo

**Cambio de alcance (28/12/2026).** El plan pedía 20 pasadas a 1, 2 y 3 m. La maqueta es un museo a escala y el espacio frente al PIR es de **11 cm**, así que esas distancias no existen dentro de ella. La prueba pasó a ser de 20 pasadas a 11 cm con el montaje final, con el mismo límite (≥ 95 %, es decir, 19 de 20). Este resultado **no verifica** el montaje final a 1, 2 ni 3 m. La detección a 3 m se midió solo en la P3, con otro montaje (98,3 %), y se cita como antecedente.

| Distancia | Pasadas | Pasadas detectadas | Porcentaje | Estado |
|---|---:|---:|---:|---|
| 11 cm | 20 | 20 | 100 % | Cumple (≥ 95 %) |

**Pasadas a 11 cm, 28/12/2026.** Entre 19:48:34,619 y 19:50:29,439 (UTC−04), Rubén pasó la mano 20 veces frente al PIR y Alejandro anotó cada resultado. Los dos informaron 20 detecciones de 20. En el monitor serie hay 21 líneas `[PIR] Movimiento detectado` después de `[PIR] Calentamiento terminado`. La primera salió 50 ms después de terminar el calentamiento, con el sensor ya activo, y no se cuenta como pasada. Las otras 20 coinciden en hora con las pasadas anotadas. El monitor no distingue una pasada de otro movimiento, así que esa correspondencia se deduce de las horas. Que no hubo pasadas perdidas se apoya en el conteo de quien anotó. El objeto estaba sin red y en `manual`, por lo que la evidencia es el monitor serie y no DynamoDB. [Conteo, monitor y alcance](anexos/final/evidencias/RU-P01-deteccion-intento01/README.md).

Reposo sin presencia, 18/12/2026: **600,063 s y cero detecciones**, entre 14:49:13,522 y 14:59:13,580 (UTC−04). Sin reinicios ni fallos observados; la operadora confirmó ausencia de personas y mascotas y montaje inmóvil. Objetivo de cero falsos positivos en 10 min: **verificado en esta sesión**. [Fuentes y alcance](anexos/final/evidencias/RU-P01-reposo-10min/README.md).

### Almacenamiento, estabilidad y reportes

| ID | Resultado | Valor declarado | Estado | Evidencia |
|---|---|---|---|---|
| LU-I01 integridad por `seq` | 183/183 lecturas (100 %), seq 17–199; 0 faltantes, 0 duplicados y atributos coincidentes | ≥ 99 % | Medido en la sesión de una hora con estímulos del 18/12/2026 | [Análisis y alcance](anexos/final/evidencias/LU-L08-hora-estimulos/README.md), [cruce](anexos/final/evidencias/LU-L08-hora-estimulos/cruce-historial-nuevo.json) |
| LU-I01 latencia de almacenamiento | 31 muestras, seq 4–34: mínimo 290 ms, media 367,742 ms, mediana 346 ms y máximo 660 ms | ≤ 5 s | Medido: 31/31 dentro del límite con relojes NTP/AWS; sin faltantes ni duplicados | [Método y límites](anexos/final/evidencias/LU-I01-latencia-completa/README.md), [31 muestras](anexos/final/evidencias/LU-I01-latencia-completa/analisis-final.json), [CSV original](anexos/final/evidencias/LU-I01-latencia-completa/cloudwatch-original.csv) |
| LU-L03 integridad de cortes | Antes de actualizar: 20/20 (24–43). Después de actualizar: 4/4 (51–54, incluido el 51 de preparación). Ambos cruces: 0 faltantes, 0 inesperados, 0 duplicados | 0 / 0 | Medido en ambas sesiones | [Cruce previo](anexos/final/evidencias/LU-L03-intento01/cruce-cortes.json), [cruce posterior](anexos/final/evidencias/LU-L03-postdeploy-intento02/cruce-cortes.json), [CSV posterior](anexos/final/evidencias/LU-L03-postdeploy-intento02/dynamodb-cortes.csv). El ensayo posterior confirma el sufijo de número y seq; no evalúa colisiones en el mismo segundo ni LU-I01. |
| LU-colisiones: incremento +2 | 2/2 filas del mismo segundo, cortes 1 y 2 con claves distintas; sin faltantes ni duplicados | Conservar ambos cortes | Medido en Lambda desplegada y DynamoDB | [Respuesta](anexos/final/evidencias/LU-colisiones-intento01/respuesta-lambda.png), [CSV](anexos/final/evidencias/LU-colisiones-intento01/dynamodb-dos-cortes.csv), [validación](anexos/final/evidencias/LU-colisiones-intento01/validacion-dynamodb.json). Evento sintético de `vigilante-654321`. |
| LU-L07 valor inválido | Un mensaje con `barrera: rota` rechazado; `guardados: 0`, `descartado: true`; respuesta y log con el mismo RequestId `2771f01d-d74c-4564-bf67-76b6ff743f3f` | Descartado, 0 escrituras | Medido: 1/1 inválido descartado | [Respuesta](anexos/final/evidencias/LU-L07-intento02/respuesta-lambda.png), [log](anexos/final/evidencias/LU-L07-intento02/log-descartado.png), [validación](anexos/final/evidencias/LU-L07-intento02/validacion-final.json). Se conserva aparte el intento anterior con un evento diferente. |
| ALE-PA3 *Thing* de prueba | 4/4 casos: lectura 1001; corte 2 con bloqueo true y seq1002; láser apagado con origen voz y lectura 1003; lectura inválida 1004 descartada y ausente del histórico | Ver §4.3 | Verificado por documentos, consultas del histórico y CSV de CloudWatch; sin hardware | [Protocolo e incidencia inicial](anexos/final/evidencias/ALE-PA3-thing-prueba/README.md), [cruce](anexos/final/evidencias/ALE-PA3-thing-prueba/analisis-final.json), [CSV original](anexos/final/evidencias/ALE-PA3-thing-prueba/cloudwatch-original.csv) |
| LU-L08 estabilidad | 3605,485 s (60 min 5,485 s); uptime +3605 s; 11 ciclos; 0 reinicios y 0 reconexiones MQTT | ≥ 60 min, 0 reinicios | Medido; efectos físicos y actualización del dashboard confirmados por la operadora; capturas de ese rango en §5.2 | [Sesión](anexos/final/evidencias/LU-L08-hora-estimulos/README.md), [confirmación](anexos/final/evidencias/LU-L08-hora-estimulos/confirmacion-operadora.json) |
| LU-L08 latido / evento | 40 latidos aislados: 59,984–60,016 s (media 60,000025 s). 191 cambios a siguiente reporte: media 83,057 ms, máximo 478,548 ms | 60 ± 1 s; ≤ 1 s | Cumple según recepción UART; no mide latencia de almacenamiento ni actuación física | [191 eventos y 40 latidos](anexos/final/evidencias/LU-L08-hora-estimulos/frecuencia-reportes.json) |
| Reportes: consulta real desde Test | Respuesta 200; 4/4 cortes reales (51–54), atributos coincidentes y sin truncamiento; log backend 171 ms (n = 1) | Consultar datos del Thing y rango solicitados | Consulta de backend medida; el acceso por Function URL se documenta en la fila siguiente | [Validación y alcance](anexos/final/evidencias/Reportes-consulta-real-intento01/validacion-consulta.json), [respuesta](anexos/final/evidencias/Reportes-consulta-real-intento01/respuesta-transcrita.json), [log](anexos/final/evidencias/Reportes-consulta-real-intento01/log-consulta.png) |
| Reportes: Function URL y CORS | GET público devuelve 200 y los cuatro cortes 51–54; Origin localhost:8000 permitido; una consulta cliente de 1488,175 ms | Acceso de lectura desde el origen del dashboard | HTTP y CORS verificados; actualización del dashboard confirmada por la operadora el 18/12/2026 (LU-L08); capturas en §5.2 y actualidad en RU-R01 | [Resultado HTTP](anexos/final/evidencias/Reportes-function-url-intento01/resultado-http.json), [configuración sin URL](anexos/final/evidencias/Reportes-function-url-intento01/configuracion-transcrita-sin-url.json) |
| RU-R01 actualidad de los reportes | n = 10 cortes reales: media 16,4 s, mínimo 3 s y máximo 21 s, desde la `fecha` del `corte#` en DynamoDB hasta el `generado` de la primera consulta que lo muestra | ≤ 60 s | Medido: 10/10 dentro del límite, con precisión de 1 s; la hora de cada consulta se reconstruyó con los datos porque las capturas no muestran "Actualizado"; no incluye el tiempo de llegada y dibujo | [Método, límites y diez capturas](anexos/final/evidencias/RU-R01-actualidad-intento01/README.md), [mediciones](anexos/final/evidencias/RU-R01-actualidad-intento01/mediciones-dashboard.csv) |

Comandos para reproducir los cálculos:

```powershell
python tools/analizar_mediciones.py
python tools/validar_integridad_final.py `
  --serial docs/anexos/final/evidencias/LU-L03-postdeploy-intento02/monitor-serie.log `
  --dynamodb docs/anexos/final/evidencias/LU-L03-postdeploy-intento02/dynamodb-lecturas.csv `
  --thing vigilante-123456 --sesion LU-L03-postdeploy-intento02 --salida cruce-seq.json
```

El ejemplo cruza las lecturas; para los cortes se usa `dynamodb-cortes.csv` de la misma carpeta, porque cada CSV contiene un solo tipo de registro.

**Sesión de una hora con estímulos, 18/12/2026.** Entre 12:10:41,682 y 13:10:47,153 (UTC−04), el sistema permaneció activo durante 3605,485 s, con once ciclos programados cada cinco minutos. Se publicaron 183 lecturas (seq 17–199) y se recuperaron las 183 mediante consultas del histórico, sin faltantes, duplicados ni diferencias de atributos; los 24 cortes numerados también están presentes. No se registraron reinicios ni reconexiones MQTT, y las doce consultas periódicas devolvieron HTTP 200. La operadora confirmó los efectos físicos y la actualización del dashboard; las capturas de ese rango están en §5.2. [Protocolo, fuentes y límites](anexos/final/evidencias/LU-L08-hora-estimulos/README.md).

Para RNF4 se separaron 40 intervalos sin cambios ni eventos entre reportes: 59,984–60,016 s. Los 191 cambios registrados quedaron representados en el siguiente reporte, con media de 83,057 ms y máximo de 478,548 ms por recepción UART. Los eventos rápidos pueden compartir publicación; los intervalos interrumpidos por eventos no se califican como latidos. Esta medición no sustituye la latencia completa de almacenamiento RNF7. En el primer ciclo se volvió a manual antes del apagado automático; los diez restantes registran apagado a los 29,994–29,996 s. Se conservan todos los ciclos. El ensayo acredita estabilidad y frecuencia durante estímulos; no es una prueba de ausencia de falsos positivos del PIR.

**Latencia completa de almacenamiento, 18/12/2026.** En una captura separada de la hora con estímulos se emparejaron las 31 publicaciones seq 4–34 con sus 31 logs `guardado` de CloudWatch. La clave de cada lectura contiene exactamente el mismo `publicado_ms` registrado por el ESP32; el log se emite después de `PutItem`. Las diferencias `@timestamp − publicado_ms` fueron de 290–660 ms, media 367,742 ms y mediana 346 ms; 31/31 cumplen ≤5 s, sin faltantes, duplicados ni valores negativos. No se observaron reintentos ni fallos UART. Se usa la hora NTP del ESP32 y la de AWS; la incertidumbre de sincronización no se cuantificó independientemente. Una muestra tiene 16 ms entre la fecha INFO interna y `@timestamp`; se conservan ambas y se usa `@timestamp` de forma uniforme. El ACK del Shadow acredita aceptación del paquete, pero no se usa como instante de guardado. [Protocolo y fuentes](anexos/final/evidencias/LU-I01-latencia-completa/README.md), [análisis](anexos/final/evidencias/LU-I01-latencia-completa/analisis-final.json).

**Regla de la Nube RU-N01, 18/12/2026.** Con umbral 3 y ventana 1 min se realizaron una negativa de dos pasadas y diez positivos de tres, dejando expirar la ventana entre grupos. Láser apagado y puerta cerrada permitieron separar la activación de la alarma de las reglas locales. Los diez positivos registran respuesta con modo bloqueo y origen nube; la operadora confirmó el sonido después de la tercera detección en los diez. Los tiempos UART hasta la orden de alarma fueron 582,550–762,064 ms, media 627,625 ms. CloudWatch contiene 32 RequestId distintos: 22 sin_accion y 10 bloqueo_activado, todos emparejados con las 32 detecciones publicadas. En la negativa se registraron sin_accion con total 1 y 2, sin bloqueo ni sonido. El intervalo no cuantifica el tiempo acústico al primer pitido. [Fuentes, muestras y límites](anexos/final/evidencias/RU-N01-regla-nube/README.md).

**ALE-PA3, 18/12/2026.** Se aplicaron cuatro documentos a la Sombra clásica de vigilante-654321. Las lecturas 1001–1003 están presentes con atributos coincidentes; el incremento de cortes 1 a 2 produjo corte# con bloqueo true y origen edge, y el apagado del láser produjo laser# con origen voz. CloudWatch confirma el descarte de la lectura 1004 por barrera rota y el histórico no contiene esa lectura. Se conservan nueve logs: siete guardados y dos descartados; el descarte adicional corresponde al cambio desde el estado inicial inválido, no al caso 1004. Son documentos de ensayo sin hardware ni nuevas órdenes reales de Alexa. [Fuentes y límites](anexos/final/evidencias/ALE-PA3-thing-prueba/README.md).

## 4.5 Guion del simulador de Alexa

Condiciones: firmware final cargado, `.zip` nuevo en `vigilante-skill`, modelo de 23 intents compilado, `vigilante-123456` vinculado y en `manual`, simulador en *Development* con *Skill I/O*. Se esperan los 60 s del PIR. Cada paso se captura, tapando Skill ID y `userId`.

**Ejecución, 29/12/2026.** Entre las 16:00 y las 16:05 (UTC−04), Rubén escribió las órdenes en el simulador (Spanish US), sin tildes, y Alexa las reconoció. F-04 a F-06 se repitieron a las 16:10 porque en el primer recorrido no se hizo la pregunta de F-06. **Resultado: 11 de 11 pasos cumplidos**, con las notas de F-05 y F-06. No se guardó el monitor serie de esta sesión, así que cada efecto se respalda con las lecturas guardadas (`seq` 129–206 y 224–243) y con cuatro capturas que agrupan varios pasos. [Respuestas, lecturas y alcance](anexos/final/evidencias/Guion-Alexa-intento01/README.md).

| # | Se escribe / se hace | Respuesta esperada | Efecto en el objeto | RF | Resultado |
|---|---|---|---|---|---|
| F-01 | `cómo está la barrera` | "La barrera está activa y libre." | `laser: encendido`, `barrera: libre` | RF22 | Cumple. "La barrera está activa y libre. En modo manual un corte solo se registra: no cierra la puerta ni enciende la alarma." Láser encendido y barrera libre ([captura](anexos/final/evidencias/Guion-Alexa-intento01/F-01-a-F-02.png)) |
| F-02 | `cambia el modo a manual` · `abre la puerta` | "…manual…" · "Listo, la puerta quedó abierta." | Puerta abierta | RF14, RF5 | Cumple. Ya estaba en manual: "El dispositivo ya está en modo manual." · "Listo, la puerta quedó abierta." Puerta abierta a las 16:00:39, origen `voz` ([captura](anexos/final/evidencias/Guion-Alexa-intento01/F-01-a-F-02.png)) |
| F-03 | (pasar la mano por el haz) | — | Solo `cortes` + 1; `corte#` con `bloqueo: false`; nada se mueve | RF20 | Cumple. Corte #1 a las 16:00:59 con `bloqueo: false`; puerta abierta y alarma apagada, sin movimiento |
| F-04 | `cambia el modo a automático` | "Listo, cambié al modo automático…" | — | RF14 | Cumple. "Listo, cambié al modo automático: la puerta se cierra sola cuando el sensor detecta movimiento." Automático a las 16:01:29 ([captura](anexos/final/evidencias/Guion-Alexa-intento01/F-04-F-07-F-08.png)) |
| F-05 | (pasar la mano por el haz) | — | Bloqueo, puerta cerrada y alarma; `origen: edge`; `corte#` con `bloqueo: true` | RF21 | Cumple, con nota. Corte #2 a las 16:01:40: `bloqueo: true`, modo `bloqueo`, alarma encendida, origen `edge`. La puerta ya la había cerrado el PIR a las 16:01:36; el cierre causado por el corte se comprueba en ALE-L02 (10/10) |
| F-06 | `está sonando la alarma` | "La alarma está sonando…" | Se apaga sola a los 30 s; el modo sigue en `bloqueo` | RF6 | Cumple en la repetición (16:10). "La alarma está sonando. La activó la nube al superar el máximo de detecciones dentro de la ventana configurada." En la repetición la activó la nube (3 detecciones en 12 s), no el láser. Se apagó sola a los 30,0 s y siguió en `bloqueo`; en el primer recorrido, sin la pregunta, la alarma del corte también se apagó a los 30,0 s ([captura](anexos/final/evidencias/Guion-Alexa-intento01/F-06-repeticion.png)) |
| F-07 | `abre la puerta` | Rechazo: está en bloqueo | Nada | RF14 | Cumple. "No puedo abrir la puerta porque el dispositivo está en modo bloqueo: … Si quieres abrirla, primero di: cambia el modo a manual." Puerta cerrada durante todo el bloqueo ([captura](anexos/final/evidencias/Guion-Alexa-intento01/F-04-F-07-F-08.png)) |
| F-08 | `cambia el modo a manual` | "…manual… También envié la orden de apagar la alarma." (si aún sonaba) | Alarma apagada | RF14 | Cumple. "Listo, cambié al modo manual: la puerta solo se abre o se cierra cuando tú lo pides. También envié la orden de apagar la alarma." Manual y alarma apagada a las 16:02:50, origen `voz` ([captura](anexos/final/evidencias/Guion-Alexa-intento01/F-04-F-07-F-08.png)) |
| F-09 | `apaga el láser` · `cómo está la barrera` | "Listo, el láser quedó apagado." · "…la barrera no está vigilando…" | `laser: apagado`, `barrera: inactiva`; `laser#` con origen `voz` | RF22 | Cumple. "Listo, el láser quedó apagado." · "El láser está apagado, así que la barrera no está vigilando. … Se cortó 2 veces desde que se encendió el dispositivo. El último corte fue hace 1 minuto." `laser: apagado` y `barrera: inactiva` a las 16:03:22, origen `voz` ([captura](anexos/final/evidencias/Guion-Alexa-intento01/F-09-a-F-11.png)) |
| F-10 | (pasar la mano) | — | No cuenta | RF20 | Cumple. `cortes` siguió en 2 en todas las lecturas con el láser apagado |
| F-11 | `enciende el láser` | "Listo, el láser quedó encendido." | `barrera: libre` tras 0,2 s | RF22 | Cumple. "Listo, el láser quedó encendido." Láser encendido a las 16:04:26,815 y barrera libre 0,3 s después, según las horas de las lecturas ([captura](anexos/final/evidencias/Guion-Alexa-intento01/F-09-a-F-11.png)) |

La regresión de RF4–RF9 (16 frases de la P3) y de RF14 (S-01 a S-13 de la P4) se mantiene automatizada en [`test_guion_alexa.py`](../lambda/tests/test_guion_alexa.py) y se repite en el simulador durante LU-L08.

## 4.6 Costo mensual ampliado (ALE-C01)

Se parte de la estimación de la P4 (≈ USD 0,19 al mes por objeto, con latido de 60 s, 100 detecciones y 20 órdenes de voz por día) y se agregan la barrera y los reportes. Precios de lista de `us-east-2`: DynamoDB bajo demanda USD 0,625 por millón de escrituras y USD 0,125 por millón de lecturas; Lambda con 1 millón de invocaciones y 400 000 GB-s gratis al mes.

| Concepto agregado | Supuesto | Uso al mes | Costo |
|---|---|---|---|
| Reportes de cortes y cambios del láser | 50 cortes al día, cada uno con un reporte y sus eventos | ≈ 1 500 mensajes, 4 500 reglas evaluadas, 3 000 escrituras | ≈ USD 0,007 |
| Invocaciones de `vigilante-reportes` | Dashboard abierto 2 h al día, consulta cada 30 s | 7 200 | USD 0 (capa gratuita) |
| Cómputo de `vigilante-reportes` | 256 MB × 0,3 s por consulta | ≈ 540 GB-s | USD 0 (capa gratuita) |
| Lecturas de DynamoDB de los reportes | 8 `Query` por consulta; el peor caso es "Hoy" al final del día: 1 440 lecturas × ~0,45 KB ≈ 650 KB ≈ 81 unidades de lectura eventualmente consistentes, más ~9 de los eventos | ≈ 650 000 unidades | ≈ USD 0,08 |
| Function URL, transferencia y alojamiento del dashboard | Sin cargo propio; < 100 GB de salida; página local o GitHub Pages | — | USD 0 |
| **Total estimado** | | | **≈ USD 0,28 al mes** |

**Análisis.** El costo de los reportes lo dominan las **lecturas de las `lectura#` del día**, que el dashboard vuelve a pedir completas cada 30 s. Con el dashboard abierto las 24 h serían ~86 000 consultas y ~7,8 millones de unidades de lectura (≈ USD 0,97), y el total superaría USD 1 al mes. Por eso RNF11 se declara con un uso de 2 h al día, y §8 recomienda consultas incrementales (pedir solo lo nuevo desde la última respuesta), que llevan ese costo a casi cero sin cambiar la frecuencia de actualización. **Costo real de diciembre de 2026.** Al 28/12, la página de facturación muestra **USD 0,05** acumulados en el mes y una previsión de **USD 0,06** al cierre, para todo el proyecto de AWS ([captura](anexos/final/ale-facturacion-diciembre.png), con los datos de la tarjeta tapados). El importe a pagar es USD 0,00 porque lo cubren los créditos del plan gratuito. Este valor es menor que la estimación de USD 0,28, que supone un mes completo de uso continuo; el prototipo solo se encendió en sesiones de prueba, así que la captura confirma el gasto real, pero no sustituye a la estimación para uso continuo.

---

# 5. Resultados

## 5.1 Requerimientos no funcionales: valor declarado frente a obtenido

La columna "Antecedente P4" es la medición del montaje anterior (24/11/2026); se muestra para comparar, pero el estado depende solo de la medición final.

| RNF | Valor declarado | Antecedente P4 | Obtenido en el sistema final | Estado | Prueba |
|---|---|---|---|---|---|
| RNF1 Estabilidad prolongada | ≥ 60 min, 0 reinicios, datos visibles en los reportes | 1800 s sin reinicios | 3605,485 s, 0 reinicios; 11 ciclos y actualización visual confirmados por la operadora | Cumple; capturas del dashboard en §5.2 | [LU-L08](anexos/final/evidencias/LU-L08-hora-estimulos/README.md) |
| RNF2 Detección del PIR | ≥ 95 % a 11 cm (espacio frente al sensor en la maqueta); 0 falsos positivos | 98,3 % hasta 3 m (medición de la P3, con otro montaje) | 11 cm: 20 de 20 pasadas (100 %). Reposo: 600,063 s, cero detecciones, ausencia confirmada | Cumple a 11 cm, la distancia de la maqueta, y en reposo | [RU-P01 a 11 cm](anexos/final/evidencias/RU-P01-deteccion-intento01/README.md), [RU-P01 reposo](anexos/final/evidencias/RU-P01-reposo-10min/README.md) |
| RNF3 Respuesta a la voz | ≤ 3 s | Puerta: media 1,60 s, máx. 2,12 s (P3) | Láser: 20/20 confirmaciones Shadow, media 672,3 ms y máximo 2694 ms. Puerta: 20/20 confirmaciones en diez ciclos, media 1165,2 ms y máximo 2430 ms. Cambios físicos confirmados por la operadora | Cumple: 40 de 40 órdenes confirmadas en ≤ 3 s, medidas hasta la confirmación en el Shadow | [Láser](anexos/final/evidencias/RU-V01-laser-intento03/analisis-cloudwatch.json), [puerta](anexos/final/evidencias/RU-V02-puerta-intento01/analisis-cloudwatch.json) |
| RNF4 Frecuencia de reporte | Evento ≤ 1 s; latido 60 ± 1 s | Evento máx. 0,301 s; latido 59,995–60,001 s | 191 cambios: máximo 478,548 ms; 40 latidos aislados: 59,984–60,016 s | Cumple según el protocolo UART de esta sesión | [LU-L08](anexos/final/evidencias/LU-L08-hora-estimulos/frecuencia-reportes.json) |
| RNF5 Reconexión | ≤ 30 s con el `desired` pendiente aplicado | ≤ 8,2 s (1 corte; sin orden pendiente) | Diez órdenes dadas sin WiFi y aplicadas al reconectar: media 3,659 s y máximo 3,735 s desde reactivar la radio hasta reported cerrado; desde WiFi conectado, máximo 3,422 s. Diez cierres físicos confirmados sin repetir la orden | Cumple en diez ensayos con la radio WiFi desactivada por USB al menos 60 s y router encendido | [LU-R01](anexos/final/evidencias/LU-R01-radio-usb-10-ensayos/README.md) |
| RNF6 Integridad | ≥ 99 % por `seq`; 100 % de cortes; inválidos descartados | 132/132 (por atributos) | Sesión con estímulos: 183/183 lecturas (100 %), sin diferencias de atributos; 24/24 cortes, sin faltantes ni duplicados. Descarte de inválidos acreditado por LU-L07 en su ensayo separado | Cumple en los ensayos documentados | [Hora e integridad](anexos/final/evidencias/LU-L08-hora-estimulos/README.md), [inválido](anexos/final/evidencias/LU-L07-intento02/validacion-final.json) |
| RNF7 Latencia de almacenamiento | ≤ 5 s | Tramo AWS: media 161 ms, máx. 378 ms | ESP32 → IoT → log guardado tras PutItem: n = 31, media 367,742 ms y máximo 660 ms | Cumple: 31 de 31, con relojes NTP/AWS (alcance en §4.4) | [LU-I01](anexos/final/evidencias/LU-I01-latencia-completa/README.md) |
| RNF8 Respuesta del Edge | ≤ 1 s (PIR y barrera) | 0,002–0,003 s (4 muestras, monitor serie) | Barrera: cierre, media 9,2 ms y máximo 10,7 ms; alarma, media 13,3 ms y máximo 16,0 ms. PIR en automático: cierre, media 5,8 ms y máximo 7,6 ms. PIR en bloqueo: alarma, media 4,9 ms y máximo 7,6 ms. Diez muestras por caso; intervalos de recepción UART | Cumple en los cuatro casos, medido hasta la orden del firmware; efectos físicos confirmados por la operadora | [Barrera](anexos/final/evidencias/ALE-L01-L02-intento01/README.md), [PIR/cierre](anexos/final/evidencias/ALE-E01-PIR-cierre-intento01/README.md), [PIR/alarma](anexos/final/evidencias/ALE-E02-PIR-alarma-intento01/README.md) |
| RNF9 Respuesta de la Nube | ≤ 5 s | Media 0,574 s, máx. 0,603 s (3 ensayos) | Diez positivos: media 627,625 ms y máximo 762,064 ms de tercera detección a orden de alarma; diez bloqueo_activado; negativa con dos sin_accion | Cumple: 10 de 10, medido hasta la orden de alarma; sonido confirmado por la operadora | [RU-N01](anexos/final/evidencias/RU-N01-regla-nube/README.md) |
| RNF10 Sin conexión | Cierre, alarma, bloqueo por la barrera y apagado a los 30 s sin red | Cierre sin red; alarma sin red no ensayada | Barrera: 10/10 cierres y alarmas; bloqueo conservado al reconectar y diez reportes coincidentes en DynamoDB (LU-L05). PIR: 10/10 sonidos y apagados automáticos sin WiFi, media UART 29,996 s y máximo 29,998 s (LU-A01) | Cumple en los ensayos con radio WiFi desactivada por USB, router encendido y efectos físicos confirmados | [LU-L05](anexos/final/evidencias/LU-L05-radio-usb-intento02/README.md), [LU-A01](anexos/final/evidencias/LU-A01-radio-usb-10-ensayos/README.md) |
| RNF11 Costo | < USD 1 al mes por objeto, con reportes | ≈ USD 0,19 | ≈ USD 0,28 (estimación de uso continuo, §4.6); USD 0,05 reales al 28/12, con previsión de USD 0,06 para el mes | Cumple | ALE-C01 |
| RNF12 Configuración de red | ≤ 2 min; portal disponible con clave errónea; ≤ 15 s con la red caída | — | Red nueva: 38,8 s máx. Red caída: 12,1 s máx. Clave errónea: portal disponible en 3 de 3 | Cumple | ALE-W01 a W03 |
| RNF13 Actualidad de los reportes | ≤ 60 s | — | 10 cortes reales: media 16,4 s y máximo 21 s hasta la primera consulta que los muestra; precisión de 1 s | Cumple; no incluye el tiempo de llegada y dibujo de la respuesta (1,488 s en una consulta medida) | [RU-R01](anexos/final/evidencias/RU-R01-actualidad-intento01/README.md) |
| RNF14 Barrera sin falsos cortes | 0 en 10 min; 20/20 cruces | — | 0 en 600 s; 20/20 cruces | Cumple en los ensayos del 9/12/2026 | LU-L02, LU-L04; evidencias enlazadas en §4 |

## 5.2 Indicadores de los reportes con los datos del prototipo

Capturas del dashboard sobre `vigilante-123456` con los datos reales de la sesión de mediciones, incluidos los generados durante la demostración. Los indicadores se obtuvieron al aplicar la función de análisis del propio dashboard a las [lecturas y cortes recuperados de DynamoDB](anexos/final/evidencias/LU-L08-hora-estimulos/historial-nuevo-01.json) de la sesión de una hora del 18/12/2026 (12:10:41 a 13:10:47, UTC−04). Los conteos de puerta y alarma se derivan de los cambios entre lecturas consecutivas. Fue una sesión de ensayo con estímulos programados, no una jornada real de vigilancia. Las capturas con `?demo=1` no se usan como evidencia: la página las marca como datos de ejemplo.

Las capturas se tomaron el 29/12/2026 (consulta de las 16:22:39) con el rango de esa sesión, del 18/12/2026 de 12:10:41 a 13:10:47, y sus valores coinciden con la tabla. Hay dos aclaraciones. La cobertura aparece como "100.0 %" por redondeo: el valor es > 99,9 %. La franja superior ("En línea", `manual`, puerta cerrada) muestra el estado del 29/12, cuando se tomaron, no el de la sesión. Cada pantalla tiene una segunda captura, enlazada como "detalle", con sus gráficos y tablas.

| Pantalla | Captura | Indicador obtenido | Decisión que permite tomar |
|---|---|---|---|
| Protección | ![Protección](anexos/final/ru-dashboard-actividad.png) [detalle](anexos/final/ru-dashboard-actividad-detalle.png) | 11 aperturas a revisar; vigilancia automática observada 9 min 38 s (16 % del rango); cobertura temporal > 99,9 % | Revisar el uso del modo manual: el objeto estuvo en `manual` 49 min 31 s, sin respuesta automática |
| Aperturas a revisar | ![Aperturas a revisar](anexos/final/ru-dashboard-puerta-alarma.png) [detalle](anexos/final/ru-dashboard-puerta-alarma-detalle.png) | 11 aperturas (esperado en vigilancia: 0), todas con origen `voz`; puerta abierta 4 min 35 s en total; las 11 terminaron en un cierre con origen `edge` | Pedir explicación de cada apertura por voz. En esta sesión corresponden a los 11 ciclos del protocolo |
| Respuesta del vigilante | ![Respuesta del vigilante](anexos/final/ru-dashboard-bloqueos.png) [detalle](anexos/final/ru-dashboard-bloqueos-detalle.png) | 24 cortes: 12 en `manual` y 12 evaluables; 12 de 12 con bloqueo, cierre y alarma; 0 reconstruidos; 11 encendidos de la alarma | No hay respuestas incompletas que investigar; mantener la regla de la barrera en el Edge |
| Barrera y exposición | ![Barrera y exposición](anexos/final/ru-dashboard-barrera.png) [detalle](anexos/final/ru-dashboard-barrera-detalle.png) | 24 interrupciones; láser apagado 58 s en 11 periodos, todos por voz; haz interrumpido 11 s | Revisar quién desarma la barrera y por cuánto tiempo; aquí fueron apagados del protocolo |
| Calidad de datos | ![Calidad de datos](anexos/final/ru-dashboard-dispositivo.png) [detalle](anexos/final/ru-dashboard-dispositivo-detalle.png) | 183 de 183 `seq` (17–199); 0 ausentes, 0 repetidos, 0 reinicios, 0 lecturas fuera de orden; RSSI mediano −60 dBm (−68 a −56) | Los datos del rango son suficientes para interpretar los demás indicadores |

## 5.3 Datos almacenados en DynamoDB

En la sesión de una hora del 18/12/2026 se contrastaron lecturas y cortes mediante [consultas JSON del histórico](anexos/final/evidencias/LU-L08-hora-estimulos/historial-nuevo-01.json). Los demás conteos se derivan de los cambios entre lecturas consecutivas. El 29/12/2026 se contaron las filas de los siete tipos en `vigilante_historico` para el mismo rango, con un `Query` por tipo, y **los siete conteos coinciden** con la tabla ([consulta y resultado](anexos/final/evidencias/LU-L08-hora-estimulos-conteos/README.md)). El desglose por origen sigue siendo el derivado de las lecturas.

| Tipo de registro | Registros en la sesión | Observación |
|---|---:|---|
| `lectura#` | 183 | Seq 17–199 de la hora con estímulos; cruce uno a uno, 100 %, sin diferencias de atributos. [LU-I01](anexos/final/evidencias/LU-L08-hora-estimulos/cruce-historial-nuevo.json) |
| `deteccion#` | 11 | Derivado de las lecturas: incremento de `detecciones` |
| `corte#` | 24 | Números 1–24 de la hora con estímulos, sin faltantes ni duplicados; [análisis](anexos/final/evidencias/LU-L08-hora-estimulos/analisis-final.json). Las pruebas específicas LU-L03 se documentan por separado. |
| `laser#` | 22 | Derivado de las lecturas: 11 apagados y 11 encendidos, todos con origen `voz` |
| `puerta#` | 22 | Derivado de las lecturas: 11 aperturas (`voz`) y 11 cierres (`edge`) |
| `modo#` | 33 | Derivado de las lecturas: 11 a `automatico` (`voz`), 11 a `bloqueo` (`edge`) y 11 a `manual` (`voz`) |
| `alarma#` | 22 | Derivado de las lecturas: 11 encendidos (`edge`), 10 apagados por tiempo (`edge`) y 1 al volver a `manual` (`voz`) |

## 5.4 Análisis: Edge frente a Nube

| Criterio | Reglas del Edge (PIR y barrera) | Regla de la Nube (exceso de detecciones) |
|---|---|---|
| Latencia | Sin viaje de red. Antecedente P4: 0,002–0,003 s del flanco a la orden. Final, del corte registrado a la orden de alarma: media 13,3 ms y máximo 16,0 ms por recepción UART (ALE-L01, n = 10) | MQTT + regla + Lambda + `Query` + `delta`. Antecedente P4: 0,525–0,603 s. Final: n = 10, media 627,625 ms y máximo 762,064 ms de tercera detección a orden de alarma por UART; sonido confirmado sin cronometrar primer pitido. [RU-N01](anexos/final/evidencias/RU-N01-regla-nube/README.md) |
| Sin conexión | Barrera: diez cierres y alarmas locales con bloqueo conservado al reconectar (LU-L05). PIR en bloqueo: diez alarmas con apagado automático a los 30 ± 1 s (LU-A01). Radio WiFi desactivada por USB durante cada efecto | No funciona: depende de que el reporte llegue a AWS |
| Datos que necesita | Estado local: modo, flanco del PIR o corte del haz | Histórico de detecciones de una ventana, que el ESP32 pierde al reiniciar |
| Costo | Ningún mensaje adicional | Una invocación por detección en `automatico` |
| Mantenimiento | Cambiarla exige reprogramar el objeto | Umbral y ventana se ajustan por voz; la regla se cambia desplegando la Lambda |

La barrera confirmó el criterio de la P4: **lo que debe pasar ya y sin red va en el Edge; lo que depende de la historia va en la Nube.** Con la sala en `automatico` o `bloqueo`, un corte del haz indica que alguien cruzó la entrada y no necesita más contexto, así que poner su regla en la Nube habría sumado medio segundo de latencia y la habría hecho inútil sin Internet. La Nube solo guarda los cortes para los reportes, donde sí aportan: el dashboard permite comparar cuántos bloqueos vinieron de la barrera y cuántos de la regla de la Nube, y si estos últimos se levantan por voz enseguida (señal de un umbral demasiado sensible). En la sesión del 18/12/2026 los 11 bloqueos tuvieron origen `edge` y ninguno vino de la Nube. Los 11 se levantaron por voz en menos de 5 minutos (entre 20 s y 4 min 27 s) porque el protocolo volvía a `manual` en cada ciclo, así que ese dato no indica falsas alarmas. La regla de la Nube se evaluó aparte en RU-N01.

## 5.5 Decisiones que permiten tomar los reportes

| Pregunta del guardia | Pantalla e indicador | Decisión |
|---|---|---|
| ¿Qué eventos requieren revisión? | Protección y Barrera: aperturas e interrupciones registradas, con contexto PIR | Contrastar los eventos con lo sucedido en la sala; no equiparar conteos con intrusiones confirmadas |
| ¿Qué respuesta quedó registrada? | Respuesta del vigilante: bloqueo, cierre y alarma por corte evaluable | Revisar respuestas incompletas y contrastarlas con las pruebas físicas |
| ¿Hubo condiciones de vigilancia automática observadas? | Protección: estado de puerta, láser, barrera, sensor y modo, junto a cobertura | Revisar periodos de vigilancia manual o de evidencia incompleta antes de concluir sobre el rango |
| ¿Se observó la barrera desactivada? | Barrera y exposición: tiempo con láser apagado entre lecturas válidas | Revisar los apagados y el contexto de operación de cada periodo |
| ¿Se reportó una apertura durante la vigilancia? | Aperturas a revisar: esperado cero; origen y siguiente cierre | Investigar toda apertura reportada; el origen voz no acredita autorización |
| ¿Hasta dónde permite concluir el historial? | Calidad de datos: cobertura, seq ausentes/repetidos, posibles reinicios y última lectura | Revisar los límites de comunicación y registro; ausencia de eventos no equivale a ausencia de incidentes |

---

# 6. Atención de observaciones de la Práctica 4 (RF19)

Fuente: revisión del informe técnico de la P4 (15/16, commit `00a5f2b`), secciones 3 y 4. Una acción que todavía no tiene evidencia no se presenta como realizada.

| # | Observación de la revisión | Acción realizada | Evidencia | Estado |
|---|---|---|---|---|
| 1 | El buzzer se alimentaba directo del GPIO 26, cerca del límite del pin (§3.1 y recomendación 4) | Se evaluó y se mantuvo la conexión directa: el modelo usado es activo, con oscilador interno, y se maneja con un nivel alto del pin. En el sistema final sonó en los diez ensayos de LU-A01 y los diez de RU-V03, y no hubo reinicios en la hora de operación continua. La corriente del pin no se midió | §2.3; [LU-A01](anexos/final/evidencias/LU-A01-radio-usb-10-ensayos/README.md), [RU-V03](anexos/final/evidencias/RU-V03-alarma-intento01/README.md), [LU-L08](anexos/final/evidencias/LU-L08-hora-estimulos/README.md) | Evaluada; se mantiene el diseño, con justificación |
| 2 | El informe dudaba de qué rol IAM tenía `vigilante-almacenamiento` (§3.2) | Se identificaron los cuatro roles reales y se capturaron sus políticas. Los cuatro coinciden con sus permisos funcionales previstos. `vigilante-logica` usaba `PowerUserAccess` y el 29/12/2026 pasó a un rol propio con solo sus dos operaciones | §3.2.3 y §3.2.4; [almacenamiento](anexos/final/evidencias/IAM-almacenamiento/validacion-politicas.json), [lógica](anexos/final/evidencias/IAM-logica/README.md), [skill](anexos/final/evidencias/IAM-skill/validacion-politicas.json), [reportes](anexos/final/evidencias/IAM-reportes/validacion-politicas.json) | Atendida: roles identificados y mínimo privilegio aplicado en las cuatro Lambdas |
| 3 | Nota pendiente: "Falta comprobar qué segunda lengua incluye el build" (§3.2 y recomendación 3) | Se identificaron dos variantes: es-MX y es-US. MX tenía 12 intents; se respaldó el modelo exportado y se preparó el modelo final de 23 intents en `alexa/`, con los elementos anteriores preservados y verificación local es-MX | §3.3; [idiomas](anexos/final/evidencias/Alexa-idiomas/lista-idiomas.png), [comparación](anexos/final/evidencias/Alexa-idiomas/comparacion-modelo-MX.json) | Atendida en configuración, versionado y compilación: MX y US muestran 23 intents y cero errores/advertencias ([MX](anexos/final/evidencias/Alexa-idiomas/build-MX-correcto.png), [US](anexos/final/evidencias/Alexa-idiomas/build-US-correcto.png)). No sustituye pruebas de voz ni del montaje |
| 4 | Menos repeticiones que las planificadas: Edge 1 y 3, Nube 3, reconexión 1 (§3.3 y recomendación 1) | Diez repeticiones por caso del Edge, diez de reconexión con orden pendiente y diez de Nube, más una negativa de dos detecciones | §4.4: ALE-E01/E02, ALE-L01/L02, [LU-R01](anexos/final/evidencias/LU-R01-radio-usb-10-ensayos/README.md), [RU-N01](anexos/final/evidencias/RU-N01-regla-nube/README.md) | Atendida: series de diez con media y máximo; efectos físicos confirmados |
| 5 | Escenarios declarados no ensayados: orden de voz durante un corte, alarma sin red y apagado de una alarma encendida por voz (§3.3 y recomendación 2) | Alarma por PIR y apagado sin red: diez ensayos (LU-A01). Orden pendiente durante la desconexión: diez cierres sin repetir la orden (LU-R01). Apagado de alarma por voz documentado en RU-V03 | §4.4: [LU-A01](anexos/final/evidencias/LU-A01-radio-usb-10-ensayos/README.md), [LU-R01](anexos/final/evidencias/LU-R01-radio-usb-10-ensayos/README.md), [RU-V03](anexos/final/evidencias/RU-V03-alarma-intento01/README.md) | Atendida: los tres escenarios se ensayaron diez veces |
| 6 | P-A3 con el *Thing* de prueba no se ejecutó; LU-03 sin captura (§3.3) | ALE-PA3 ejecutado con vigilante-654321: cuatro documentos, siete guardados y dos descartes diferenciados; incluye alarma con origen edge y láser con origen voz | [Documentos, CSV y consultas del histórico](anexos/final/evidencias/ALE-PA3-thing-prueba/README.md) | Atendida: cuatro casos verificados |
| 7 | RNF2 y el tiempo voz → servo se tomaron de la P3 (§3.3) | Puerta evaluada en el montaje final: diez ciclos, veinte confirmaciones Shadow y cambios físicos observados. El tiempo físico voz al servo no se cuantifica. La detección del PIR se midió con el montaje final a la distancia de la maqueta (11 cm): 20 de 20 pasadas | [RU-V02](anexos/final/evidencias/RU-V02-puerta-intento01/analisis-cloudwatch.json), [RU-P01](anexos/final/evidencias/RU-P01-deteccion-intento01/README.md) | Atendida: puerta y PIR medidos en el montaje final. El PIR a 1, 2 y 3 m no se volvió a medir porque esas distancias no existen en la maqueta (§8) |
| 8 | Mediciones el mismo día de la entrega (recomendación 1) | Mediciones repartidas en seis fechas: 9, 16, 17, 18, 28 y 29 de diciembre | Fechas de los archivos de evidencia y del historial de commits | Atendida: RU-R01 y RU-P01 se midieron el 28/12, y el guion de Alexa el 29/12 |
| 9 | Commits desbalanceados: Rubén 5 frente a 15 y 22 (recomendación 5) | Cada integrante commitea su código, sus mediciones y sus secciones con su propia cuenta | Commits del 25/11 al 29/12/2026 (hasta `e882f04`), sin fusiones: Luciana 34, Alejandro 10 y Rubén 10 | Atendida en parte: los tres registran commits propios, pero el reparto sigue desigual |
| 10 | Cada integrante debe poder explicar las capas de los otros (§5 de la revisión) | El informe explica todas las capas con el mismo detalle, enlaza cada una a su código y a su evidencia, e indica el responsable de cada sección, para que los tres puedan estudiarlas | §2 a §4 y tabla de responsabilidades | Se evalúa en la defensa individual |
| 11 | Nota menor: para el prototipo debía usarse al menos la resistencia de 220 Ω del buzzer (§3.1) | No se agregó, por el mismo motivo de la fila 1: el buzzer activo usado funciona conectado directo al GPIO 26 | §2.3 y fila 1 | Evaluada; se mantiene el diseño, con justificación |
| 12 | Valor estimado "E" en la versión entregada (§2 de la revisión) | Este informe no contiene estimaciones presentadas como mediciones: lo no medido figura como "No verificado" | §4.4, §5.1 | Atendida |

---

# 7. Conclusiones

El Proyecto Final cerró el sistema que empezó en la P3: un objeto que **decide en el Edge** lo que no puede esperar, **delega en la Nube** lo que necesita historia, se **configura en una red nueva** sin reprogramarlo y **deja datos** que un guardia puede usar para decidir. Toda interacción sigue pasando por el Device Shadow.

**Objeto inteligente, red y AWS (Alejandro).** La arquitectura de interfaces de la P3 absorbió un sensor, un actuador y una regla nuevos sin cambiar las interfaces `Sensor`, `Actuator`, `Setting` ni `ControlRule`. Sí cambiaron tres piezas existentes: `OperatingMode` (`lockdown()`), `SmartObject` (protege los ajustes al reconectar y numera cada publicación con `seq`) y la capa MQTT (`ShadowClient` espera la confirmación de AWS y reintenta). Un portal cautivo bloqueante habría detenido la lectura de los sensores mientras se configura la red; el no bloqueante la mantiene, aunque con una limitación: el objeto arranca en `manual`, así que hasta conectarse y recibir su modo cuenta los cortes pero no bloquea. Con el objeto físico, configurar una red nueva tomó 30,5 s de media y 38,8 s como máximo, y el portal se abrió en 12,1 s o menos con la red guardada caída. En diez cortes, la orden de cierre salió en 10,7 ms como máximo y la de alarma en 16,0 ms, muy por debajo de 1 s; por eso la regla de la barrera se ubicó en el Edge.

**Barrera, Alexa y reportes (Rubén).** Separar el receptor (`BeamSensor`) de la regla (`LaserTripRule`) permitió probar el filtro de 30 ms y la espera de 200 ms sin hardware, y agregar el láser a la skill solo requirió una subclase de manejador por comando, como pasó con la alarma en la P4. Para los reportes, una página estática con una Lambda de solo `Query` resultó suficiente y más segura que una herramienta de BI: el navegador no recibe credenciales y las consultas son las mismas del modelo de datos. La regla de la Nube activó bloqueo en diez ensayos con tres detecciones en un minuto y no actuó con dos; los 32 logs se cruzaron con UART. Su respuesta a la orden de alarma fue de 627,625 ms de media y 762,064 ms como máximo, con el sonido confirmado por la operadora. [Resultados y alcance](anexos/final/evidencias/RU-N01-regla-nube/README.md). Con el objeto físico, un corte apareció en el dashboard 16,4 s después de quedar en DynamoDB en promedio, y 21 s como máximo (límite: 60 s). El PIR detectó 20 de 20 pasadas a 11 cm, la distancia que permite la maqueta, y el guion de Alexa cumplió sus 11 pasos.

**Requerimientos, Edge y almacenamiento (Luciana).** El análisis de la secuencia sin conexión encontró, antes de montar nada, que un `desired.modo` viejo deshacía el bloqueo de la barrera al reconectar; proteger los ajustes igual que los actuadores lo resolvió. Pasar de contar filas a cruzar identificadores (`seq` y número de corte) cambió la pregunta de "¿hay tantas filas como publicaciones?" a "¿qué publicación falta?", y obligó a corregir dos colisiones de clave que el conteo no habría detectado. En la sesión final de una hora con estímulos se cruzaron 183/183 lecturas y 24/24 cortes sin diferencias de atributos, faltantes ni duplicados. Los 40 latidos aislados y los 191 cambios a publicación cumplen los límites del protocolo UART. La serie separada de latencia completa hasta almacenamiento registró 31/31 muestras dentro de 5 s, con media 367,742 ms y máximo 660 ms; se conserva la incertidumbre de sincronización NTP/AWS sin cuantificar. [Latencia y alcance](anexos/final/evidencias/LU-I01-latencia-completa/README.md). La operadora confirmó la actualización del dashboard, y las capturas de ese rango están en el §5.2. [Resultados y alcance](anexos/final/evidencias/LU-L08-hora-estimulos/README.md).

---

# 8. Recomendaciones

**Objeto inteligente y red**

- **Guardar el último modo en la NVS:** hoy el objeto arranca en `manual` y no bloquea hasta conectarse y recibir su modo.
- **Reabrir el portal con el objeto encendido,** para no reiniciarlo en una sala con público.
- **Sensor magnético (reed) en la puerta de la sala:** el servo no mide su posición; `puerta: cerrada` es la posición ordenada, no la real.
- **Batería de respaldo:** hoy un corte de luz apaga el láser y la vigilancia.
- **Medir el PIR a 1, 2 y 3 m antes de instalarlo en una sala real:** en la maqueta solo se pudo medir a 11 cm, y el dato de 3 m (98,3 %) es de la P3, con otro montaje.
- **Fleet provisioning de AWS IoT** para instalar varias salas sin compilar un firmware por *Thing*.

**Nube y almacenamiento**

- **Cola persistente de eventos sin red** en el ESP32: los cortes acumulados se reconstruyen por número, pero comparten la hora del reporte; para una auditoría de intrusiones hace falta la hora de cada uno.
- **Identificador por evento** también en `puerta#`, `modo#`, `alarma#` y `laser#`, para que dos cambios del mismo actuador en un segundo no se pisen.
- **Guardar un latido cada 5 min** y todos los eventos: ~65 % menos escrituras e invocaciones de almacenamiento.
- **Notificaciones** con Amazon SNS cuando la barrera bloquea, y una Lambda programada con EventBridge que avise si un objeto deja de reportar.
- **Infraestructura como código** (AWS SAM o CloudFormation) con los JSON y SQL del repositorio, incluidos los roles de las cuatro Lambdas.

**Alexa y reportes**

- **Consultas incrementales en el dashboard:** pedir solo los registros posteriores a la última respuesta reduce las lecturas de DynamoDB a casi cero con el dashboard abierto todo el día (§4.6).
- **Autenticación de la Function URL** (`AWS_IAM` detrás de CloudFront, o Cognito) antes de publicar el dashboard fuera de la red del museo.
- **Account Linking (OAuth)** y códigos de vinculación aleatorios para un despliegue real con varios usuarios.
- **Vista de varias salas** en el dashboard, con un índice secundario por tipo de registro si el museo necesita comparar salas.

---

# 9. Anexos

| Contenido | Archivo |
|---|---|
| Informes anteriores | [`INFORME_P3.md`](INFORME_P3.md), [`INFORME_P4.md`](INFORME_P4.md) |
| Circuito final y fotos de la maqueta | [`anexos/final/circuito-final.png`](anexos/final/circuito-final.png), [`anexos/final/circuito-final.svg`](anexos/final/circuito-final.svg), [`anexos/final/montaje-final.jpg`](anexos/final/montaje-final.jpg) y `anexos/final/maqueta-*.jpg` (§2.3) |
| Registros de mediciones | [`mediciones.csv`](anexos/final/mediciones.csv) |
| Monitor serie y exportaciones | Carpeta de cada prueba en [`evidencias/`](anexos/final/evidencias/): monitor serie, CSV de CloudWatch y consultas del histórico |
| Cruces de integridad | [`cruce-historial-nuevo.json`](anexos/final/evidencias/LU-L08-hora-estimulos/cruce-historial-nuevo.json) (183 lecturas), [`cruce-cortes.json`](anexos/final/evidencias/LU-L03-postdeploy-intento02/cruce-cortes.json) |
| Salidas de las pruebas automáticas | [`pruebas-automaticas-20261228.txt`](anexos/final/pruebas-automaticas-20261228.txt), [`lu-pruebas-almacenamiento.txt`](anexos/final/lu-pruebas-almacenamiento.txt), [`lu-pruebas-laser-trip.txt`](anexos/final/lu-pruebas-laser-trip.txt), [`lu-pruebas-firmware-seq.txt`](anexos/final/lu-pruebas-firmware-seq.txt) |
| Capturas del dashboard con datos reales | `anexos/final/ru-dashboard-*.png` (§5.2) |
| Capturas del simulador | [`anexos/final/evidencias/Guion-Alexa-intento01/`](anexos/final/evidencias/Guion-Alexa-intento01/README.md) (§4.5) |
| Capturas de AWS y Alexa | [`ale-facturacion-diciembre.png`](anexos/final/ale-facturacion-diciembre.png); carpetas `IAM-*`, `AWS-*`, `Reportes-*` y `Alexa-*` de [`evidencias/`](anexos/final/evidencias/) |
| Configuraciones exportadas | [`aws/`](../aws/) (política de IoT, SQL de las reglas, políticas de los roles, tablas), [`lambda-logica/politica-rol.json`](../lambda-logica/politica-rol.json), [`lambda-reportes/politica-rol.json`](../lambda-reportes/politica-rol.json), [`alexa/interaction-model.es-US.json`](../alexa/interaction-model.es-US.json), [`include/secrets.example.h`](../include/secrets.example.h) |
| Acceso a datos de los reportes | [`lambda-reportes/README.md`](../lambda-reportes/README.md), [`reportes/README.md`](../reportes/README.md) |
| Herramientas | [`tools/validar_integridad_final.py`](../tools/validar_integridad_final.py), [`tools/analizar_mediciones.py`](../tools/analizar_mediciones.py) |
| Evidencias de la P4 (antecedente) | [`anexos/p4/`](anexos/p4/) |
