# Proyecto Final — Aporte de Alejandro Machaca

Secciones de Alejandro para integrar en `docs/INFORME_FINAL.md`, con la numeración de §3.2 del enunciado. Alcance: caso de uso ampliado y requerimientos propios (RF16, RF20–RF22), circuito, diagrama de clases del firmware, arranque y configuración de red (portal cautivo), emisor láser y modo `bloqueo` local, configuración de AWS (reglas, roles y acceso a datos de los reportes) y la parte de Alejandro de las pruebas y de la tabla RF19. `INFORME_P3.md` e `INFORME_P4.md` no se modifican.

Lo que todavía depende del montaje o de la consola se marca con **⚠ COMPLETAR**. La lista completa está al final, en [Antes de integrar](#antes-de-integrar-borrar-esta-sección-en-el-informe-final).

---

# 1. Caso de uso y requerimientos

## 1.1 Caso de uso final: la vitrina de una sala de museo

El Vigilante Inteligente protege **una vitrina de una sala de museo** con una pieza de valor. En la P4 el objeto ya detectaba el acercamiento con el PIR, cerraba el pestillo con el servo y hacía sonar el buzzer. El Proyecto Final le agrega una **barrera láser alrededor de la pieza** y la **configuración de la red desde el teléfono**.

Los dos sensores miden cosas distintas:

- **PIR (acercamiento):** alguien entra en la zona de la vitrina. Es normal en un museo abierto; solo es sospechoso cuando se repite mucho (regla de la Nube de la P4) o cuando la sala está en `bloqueo`.
- **Barrera láser (intento de sacar la pieza):** el haz rodea la pieza dentro de la vitrina. Cortarlo significa que algo entró en la vitrina. En `automatico` o `bloqueo` eso es siempre una intrusión, y el objeto reacciona en el Edge sin esperar a la Nube.

| Agregado en el Proyecto Final | Para qué | Dónde corre |
|---|---|---|
| **Láser KY-008** (actuador, emisor) | Armar o desarmar la barrera, también por voz (RF22) | Firmware: `LaserEmitter`; Shadow: `laser` |
| **Módulo LDR con LM393** (sensor, receptor) | Detectar y contar cada corte del haz (RF20) | Firmware: `BeamSensor`; Shadow: `barrera`, `cortes`, `ultimo_corte` |
| **Regla del Edge `LaserTripRule`** | Un corte en `automatico` o `bloqueo` pasa a `bloqueo`, cierra y enciende la alarma (RF21) | Firmware, también sin Internet |
| **Portal cautivo con WiFiManager** | Elegir la red WiFi sin reprogramar (RF16) | Firmware: `WifiPortal` |
| **Pulsador y LED de estado** | Reabrir el portal; ver si hay portal, red o no | GPIO 33 y LED de la placa (GPIO 2) |
| **Transistor del buzzer** | Sacar la corriente del buzzer del GPIO (observación 1 de la P4) | Circuito |
| **Reportes con datos reales** (Rubén) | Decidir con los datos del histórico (RF17, RF18) | Lambda de solo lectura + dashboard |

### Cantidad de objetos inteligentes

Se mantiene **un objeto inteligente por vitrina**. Todos los sensores y actuadores están a menos de 30 cm de la pieza, la regla de la barrera necesita el modo, la puerta y el buzzer en el mismo ciclo del `loop()` (≤ 1 s, también sin red), y un segundo ESP32 obligaría a coordinar ese bloqueo a través de la Nube, que en la P4 tardó entre 0,525 y 0,603 s y no funciona sin Internet. Una sala con varias vitrinas usa un *Thing* por vitrina con el mismo firmware: cada uno tiene su código de vinculación y el dashboard filtra por *Thing*.

### Sensores y actuadores

| Tipo | Componente | Cant. | Atributo del Shadow | Por qué este y no otro |
|---|---|:-:|---|---|
| Sensor | PIR HC-SR501 | 1 | `movimiento`, `detecciones` | Detecta personas a 3 m sin contacto (P3) |
| Sensor | Módulo LDR con LM393 | 1 | `barrera`, `cortes`, `ultimo_corte` | Salida digital con umbral ajustable: el ESP32 no calibra nada en software |
| Actuador | Servo SG90 (pestillo) | 1 | `puerta` | Cierra la vitrina (P3) |
| Actuador | Buzzer activo | 1 | `alarma` | Alarma audible e intermitente (P4) |
| Actuador | Láser KY-008 | 1 | `laser` | Emisor de la barrera; se arma y desarma por voz |
| Entrada local | Pulsador | 1 | — | Reabrir el portal sin reprogramar (RF16) |
| Indicador local | LED de la placa | 1 | — | Estado de la red (portal, sin red, conectado) |

**Restricciones del enunciado.** Los actuadores no son solo LEDs (servo, buzzer y láser). No se usa el sensor ultrasónico. Todo trabaja a 6 V como máximo (porta pilas 4 × AA para servo y PIR; 5 V del USB para el buzzer; 3,3 V para LDR y láser).

## 1.2 Requerimientos funcionales propios del Proyecto Final

Se mantienen RF1–RF15 de la P3 y la P4 (RF15 se reemplaza por RF17). RF16–RF19 son del enunciado; RF20–RF22 son propios del caso de uso.

| ID | Requerimiento | Implementación | Verificación |
|---|---|---|---|
| RF16 | Conectarse a una red WiFi elegida en un portal cautivo (WiFiManager). Sin red guardada, o si la guardada no responde al encender, el objeto abre el punto de acceso `Vigilante-<código>` con un portal para elegir SSID y contraseña. Las credenciales persisten entre reinicios. Mantener el pulsador 3 s al encender reabre el portal sin reprogramar. El portal muestra el código de vinculación. | [`WifiPortal`](../src/net/WifiPortal.cpp), [`HoldButton`](../src/input/HoldButton.cpp), [`portalRequestedAtBoot()`](../src/main.cpp) | [`test_portal.cpp`](../test/alejandro/test_portal.cpp) (pulsador); pruebas físicas ALE-W01 a ALE-W04 (§4) |
| RF20 | Con el láser encendido, cada corte del haz de al menos 30 ms se cuenta y se reporta al Shadow (`barrera: cortada`, `cortes`) como evento. | `BeamSensor` (Rubén) | Pruebas de Luciana: 20 cruces e integridad `corte#` |
| RF21 | En `automatico` o `bloqueo`, un corte pasa el objeto a `bloqueo`, cierra la puerta y enciende la alarma desde el Edge en ≤ 1 s, también sin conexión. | `LaserTripRule` (Luciana) y [`OperatingMode::lockdown()`](../src/settings/OperatingMode.cpp) | ALE-L01 y ALE-L02 (video a 60 fps); prueba sin conexión de Luciana |
| RF22 | Desde Alexa se enciende y apaga el láser y se consulta el estado de la barrera; la orden se confirma en ≤ 3 s. | [`LaserEmitter`](../src/actuators/LaserEmitter.cpp) y handlers de la skill (Rubén) | [`test_laser.cpp`](../test/alejandro/test_laser.cpp) (delta de voz); latencia de voz de Rubén |

## 1.3 Requerimientos no funcionales propios (Alejandro)

Cada tiempo se mide **10 veces con el objeto físico** y se informa la media y el máximo. Lo que no se mida queda como "No verificado".

| ID | Atributo y valor declarado | Método de medición | Evidencia |
|---|---|---|---|
| RNF-W1 | Configuración de una red nueva por el portal: ≤ 2 min desde que el punto de acceso aparece hasta que el objeto queda conectado. | Monitor serie con marcas de tiempo: `[Portal] Abierto` → `[WiFi] Conectado`. Incluye el tiempo de escribir la contraseña. | ALE-W01 |
| RNF-W2 | Contraseña incorrecta: el portal sigue abierto y permite reintentar; el objeto no queda sin forma de configurarse. | 3 intentos con una contraseña errónea; observar el portal y reiniciar. | ALE-W02 |
| RNF-W3 | Red guardada no disponible al encender: el portal se abre en ≤ 15 s (10 s de intento + arranque) y las reglas del Edge siguen funcionando con el portal abierto. | Apagar el hotspot y encender: `[Vigilante] Reinicio` → `[Portal] Abierto`; cortar el haz con el portal abierto. | ALE-W03 |
| RNF-W4 | Reapertura del portal: ≤ 5 s desde que se suelta EN con el pulsador apretado hasta que el portal está abierto. | Monitor serie, 10 veces. | ALE-W04 |
| RNF8 (P4, ampliado) | Respuesta del Edge ≤ 1 s: PIR → cierre o primer pitido; corte del haz → primer pitido e inicio del giro del servo. | Video a 60 fps: cuadro del estímulo → cuadro de la reacción (cada cuadro = 16,7 ms). | ALE-E01, ALE-E02, ALE-L01, ALE-L02 |

---

# 2. Análisis y diseño

## 2.1 Diagrama de bloques del objeto inteligente

```mermaid
flowchart LR
    subgraph Entradas
        PIR["PIR HC-SR501<br/>GPIO 27"]
        LDR["Módulo LDR (DO)<br/>GPIO 34"]
        BTN["Pulsador del portal<br/>GPIO 33"]
    end
    subgraph ESP32["ESP32 — firmware"]
        SO["SmartObject<br/>reportes y deltas"]
        RULES["Reglas del Edge<br/>AutoLock · LaserTrip · Alarm"]
        WP["WifiPortal<br/>WiFiManager"]
        SC["ShadowClient<br/>MQTT/TLS"]
    end
    subgraph Salidas
        SERVO["Servo SG90<br/>GPIO 25"]
        BUZ["Buzzer (vía NPN)<br/>GPIO 26"]
        LAS["Láser KY-008<br/>GPIO 32"]
        LED["LED de estado<br/>GPIO 2"]
    end
    PIR --> SO
    LDR --> SO
    SO <--> RULES
    RULES --> SERVO
    RULES --> BUZ
    SO --> LAS
    BTN --> WP
    WP --> LED
    WP --> SC
    SC <-- "reported / delta" --> AWS[("AWS IoT Core<br/>Device Shadow")]
    SO <--> SC
```

## 2.3 Diagrama de circuito

### Componentes

| Cant. | Componente | Especificación relevante |
|---|---|---|
| 1 | ESP32 DevKit (30 pines) | Lógica de 3,3 V; alimentado por USB |
| 1 | PIR HC-SR501 | 4,5–20 V; salida de 3,3 V |
| 1 | Servo SG90 | 4,8–6 V; picos de cientos de mA |
| 1 | Buzzer activo | Nominal 5 V (en la P4 sonaba con 3,3 V); suena con nivel alto continuo |
| 1 | Transistor NPN 2N2222 + resistencia de 1 kΩ | Conmuta el buzzer desde el GPIO 26 |
| 1 | **Láser KY-008 (HW-493)** | Módulo con su resistencia; S = alimentación del diodo |
| 1 | **Módulo LDR con comparador LM393** | 3,3–5 V; salida DO digital; potenciómetro de umbral |
| 1 | **Pulsador de 2 pines** | Normalmente abierto |
| 1 | Porta pilas 4 × AA | 6 V para servo y PIR |
| 2 | Espejos pequeños | Desvían el haz 45° alrededor de la pieza |

### Conexiones

| Componente | Terminal | Conexión |
|---|---|---|
| Porta pilas | + / − | Riel + (6 V) / riel − (GND común) |
| ESP32 | GND / USB | Riel − / computadora o cargador USB |
| PIR | VCC / OUT / GND | Riel + / **GPIO 27** / riel − |
| Servo | Rojo / naranja / marrón | Riel + / **GPIO 25** / riel − |
| Buzzer | + / − | **5V** del ESP32 / colector del 2N2222 |
| 2N2222 | Base / emisor | **GPIO 26** a través de 1 kΩ / riel − |
| **Láser KY-008** | S / − / pin del medio | **GPIO 32** / riel − / sin conectar |
| **Módulo LDR** | VCC / GND / DO | **3V3** (no 5 V) / riel − / **GPIO 34** |
| **Pulsador** | Pata 1 / pata 2 | **GPIO 33** / riel − |
| LED de estado | — | LED azul de la placa (GPIO 2), sin cableado |

**⚠ COMPLETAR:** reemplazar `docs/anexos/final/circuito.png` y la foto del montaje con el circuito final (láser, LDR, pulsador y transistor).

### Justificación de las conexiones nuevas

- **Láser en el GPIO 32.** Admite salida, no es pin de arranque (0, 2, 5, 12, 15) ni de la flash (6–11). En el KY-008 el pin S alimenta el diodo a través de la resistencia del módulo, así que el GPIO entrega la corriente del láser. **⚠ COMPLETAR:** medir con el multímetro la corriente en S con el láser encendido. Si supera 20 mA (la *drive strength* por defecto del pin), pasar el láser también a un transistor.
- **LDR en el GPIO 34, a 3V3.** El GPIO 34 es solo de entrada y no tiene pull-up interno; el módulo trae el suyo. Alimentado a 3,3 V, el comparador entrega como máximo 3,3 V en DO, el nivel que tolera el ESP32: no hace falta divisor. A 5 V entregaría 5 V y dañaría el pin.
- **Pulsador en el GPIO 33, a GND.** Usa el pull-up interno (`INPUT_PULLUP`): suelto lee HIGH, apretado lee LOW. No es pin de arranque, así que apretarlo al encender no cambia el modo de arranque del ESP32. El firmware exige 3 s seguidos (`PORTAL_HOLD_MS`): un toque o un rebote no abren el portal.
- **LED de la placa (GPIO 2).** Ya está soldado: indica el estado sin cables nuevos. El GPIO 2 es pin de arranque, pero solo se usa como salida después del arranque y no lleva nada conectado por fuera.
- **Buzzer con transistor (observación 1 de la P4).** En la P4 el buzzer tomaba 20–30 mA directamente del GPIO 26, cerca del límite. Ahora el GPIO solo alimenta la base: (3,3 V − 0,7 V) / 1 kΩ ≈ 2,6 mA. Con una ganancia mínima de 50, el 2N2222 conduce hasta unos 130 mA, de sobra para el buzzer. El buzzer se alimenta de los 5 V del USB y suena más fuerte. El firmware no cambia: un nivel alto en el GPIO 26 sigue siendo "suena".
- **Recorrido del haz.** El láser va en el taco trasero de la vitrina, el haz rebota en dos espejos a 45° y llega a la LDR del taco delantero, dentro de un tubito negro de 1–2 cm para que la luz de la sala no la active. El potenciómetro se ajusta para que el LED DO del módulo se encienda con el láser y se apague al tapar el haz, con la luz de la sala encendida y apagada.

## 2.4 Diagrama de clases del firmware

Las clases nuevas entran por las mismas interfaces de la P3 y la P4: `LaserEmitter` es un `Actuator` más, `BeamSensor` un `Sensor` más y `LaserTripRule` una `ControlRule` más. `SmartObject` no conoce ninguna clase concreta. `WifiPortal` reemplaza a `WifiConnection` y `HoldButton` es la entrada local nueva.

```mermaid
classDiagram
    direction LR
    class Sensor {
        <<interface>>
        +begin()
        +update(nowMs) bool
        +report(reported)
    }
    class Actuator {
        <<interface>>
        +key() const char*
        +begin()
        +loop(nowMs)
        +applyDesired(value) bool
        +report(reported)
    }
    class Setting {
        <<interface>>
        +key() const char*
        +applyDesired(value) bool
        +report(reported)
    }
    class ControlRule {
        <<interface>>
        +evaluate(reported) bool
        +clearDesired(desired)
    }
    class SmartObject {
        +addSensor() addActuator() addSetting() addRule()
        +begin()
        +loop(nowMs)
        -handleDelta(delta)
        -publishState(nowMs)
    }
    class LaserEmitter {
        +turnOn() bool
        +turnOff() bool
        +isOn() bool
        +onSinceMs() unsigned long
    }
    class BeamSensor {
        +cutStarted() bool
        +cuts() uint32_t
    }
    class OperatingMode {
        +value() const char*
        +autoLockEnabled() bool
        +lockdown() bool
    }
    class LaserTripRule
    class AutoLockRule
    class AlarmRule
    class PirSensor
    class DoorLock {
        +close() bool
    }
    class Buzzer {
        +turnOn() bool
        +isOn() bool
    }
    class IntSetting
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

    SmartObject o-- Sensor
    SmartObject o-- Actuator
    SmartObject o-- Setting
    SmartObject o-- ControlRule
    PirSensor ..|> Sensor
    BeamSensor ..|> Sensor
    DoorLock ..|> Actuator
    Buzzer ..|> Actuator
    LaserEmitter ..|> Actuator
    OperatingMode ..|> Setting
    IntSetting ..|> Setting
    AutoLockRule ..|> ControlRule
    AlarmRule ..|> ControlRule
    LaserTripRule ..|> ControlRule
    BeamSensor --> LaserEmitter : lee isOn y onSinceMs
    LaserTripRule --> BeamSensor
    LaserTripRule --> OperatingMode : lockdown
    LaserTripRule --> DoorLock
    LaserTripRule --> Buzzer
    WifiPortal *-- WiFiManager
```

**Decisiones de diseño (Alejandro):**

- **`BeamSensor` conoce al `LaserEmitter` y no al revés.** El receptor necesita saber si el emisor está encendido (con el láser apagado la barrera queda `inactiva` y no cuenta) y desde cuándo (los primeros 200 ms la LDR se estabiliza). El emisor no necesita saber nada del receptor.
- **`lockdown()` es un método aparte y no un `applyDesired("bloqueo")`.** `applyDesired` representa una orden del Shadow (voz o Nube). `lockdown()` representa una decisión local: deja un log distinto (`[Modo] bloqueo por la barrera`) y lo usa una regla que además limpia `desired.modo`, para que una orden vieja no deshaga el bloqueo al reconectarse.
- **`turnOn()` no reinicia `onSinceMs()` si el láser ya estaba encendido.** Una orden repetida de "enciende el láser" no vuelve a dejar la barrera ciega 200 ms.
- **`LaserTripRule` se registra antes de `AlarmRule`.** El corte enciende la alarma y, en el mismo ciclo, `AlarmRule` solo empieza a contar sus 30 s.
- **`HoldButton` es lógica pura** (no conoce la red ni WiFiManager), por eso se prueba en la PC. `WifiPortal` depende de WiFiManager y se prueba con el objeto físico.

## 2.x Arranque y configuración de red (portal cautivo)

El portal **no bloquea el `loop()`**: mientras está abierto, el ESP32 sigue leyendo el PIR y la LDR y ejecutando las reglas del Edge. Una caída de red después de conectarse **no** abre el portal: el objeto reintenta la red guardada cada 5 s, como en la P4, para no cortar la reconexión que mide el RNF5.

```mermaid
stateDiagram-v2
    state "Leer pulsador (GPIO 33)" as Pulsador
    state "¿Hay red guardada en la NVS?" as Guardada
    state "Conectando a la red guardada (hasta 10 s)" as Conectando
    state "Portal abierto, se cierra a los 180 s<br/>LED parpadeo rápido" as Portal
    state "Portal abierto sin límite<br/>LED parpadeo rápido" as PortalSinLimite
    state "Conectado: MQTT/TLS y get del Shadow<br/>LED fijo" as Conectado
    state "Sin red: reintento cada 5 s<br/>LED parpadeo lento" as Reintentando

    [*] --> Pulsador: encendido o EN
    Pulsador --> Portal: mantenido 3 s
    Pulsador --> Guardada: suelto
    Guardada --> Conectando: sí
    Guardada --> PortalSinLimite: no
    Conectando --> Conectado: la red responde
    Conectando --> Portal: no responde
    Portal --> Conectado: red válida elegida (se guarda en la NVS)
    PortalSinLimite --> Conectado: red válida elegida (se guarda en la NVS)
    Portal --> Portal: contraseña incorrecta
    PortalSinLimite --> PortalSinLimite: contraseña incorrecta
    Portal --> Reintentando: 180 s sin configurar
    Conectado --> Reintentando: se pierde la red
    Reintentando --> Conectado: vuelve la red
```

*En todos los estados las reglas del Edge siguen activas: un corte del haz en `automatico` bloquea la vitrina con o sin red y con o sin portal.*

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuario (teléfono)
    participant E as ESP32 (WifiPortal + WiFiManager)
    participant R as Router WiFi (2,4 GHz)
    participant A as AWS IoT Core
    E->>E: Arranque sin red guardada, o pulsador mantenido 3 s
    E-->>U: Red "Vigilante-<código>" (LED parpadeo rápido)
    U->>E: Conectarse con la contraseña del punto de acceso
    U->>E: Abrir 192.168.4.1, elegir la red y escribir su contraseña
    Note over E: El portal muestra el código de vinculación para Alexa
    E->>R: Conectar como estación
    R-->>E: Dirección IP
    E->>E: Guardar la red en la NVS y cerrar el portal (LED fijo)
    E->>A: MQTT/TLS con el certificado del Thing y get del Shadow
    A-->>E: get/accepted con el delta pendiente
    E->>A: update de reported (estado completo)
```

### Por qué un portal no bloqueante y estos tiempos

- **No bloqueante.** En modo bloqueante, `autoConnect` no devuelve el control hasta que alguien configura la red: la vitrina quedaría sin vigilancia durante la configuración. Con `setConfigPortalBlocking(false)` y `process()` en cada `loop()`, el portal y las reglas del Edge conviven.
- **10 s para la red guardada.** Un router doméstico entrega la IP en 2–5 s. Con 10 s no se abre el portal por un arranque lento, y una red caída no deja el objeto sin portal más de ~15 s.
- **180 s de portal si hay red guardada.** Si la red guardada volvió (por ejemplo, el router reinició más lento que el ESP32), el portal se cierra solo y el objeto se conecta sin que nadie haga nada. **Sin red guardada no hay límite**, porque sería la única forma de configurarlo.
- **Parámetro propio: código de vinculación (solo lectura).** El usuario lo necesita para vincular el *Thing* en Alexa (RF7) y el portal es el primer momento en que tiene el objeto en la mano. No es editable porque el código es parte del nombre del *Thing*, ligado a su certificado.
- **Contraseña del punto de acceso en `secrets.h`.** Sin contraseña, cualquiera en la sala podría cambiar la red del objeto. No se versiona por la misma razón que los certificados.
- **Lo que no se puede elegir en el portal:** el endpoint, el *Thing* y los certificados. Cambiarlos desde un formulario web sin cifrar expondría la clave privada.

## 2.9 Configuración de AWS: reglas, roles y acceso a los datos

### Regla `vigilante_eventos` (actualizada)

La regla también se dispara cuando cambia `laser` y cuando **sube** `cortes`. Se usa `>` y no `<>` por la misma razón que en `detecciones`: al reiniciar el ESP32 el contador vuelve a 0 y eso no es un corte. SQL completo en [`aws/iot-rules/vigilante_eventos.sql`](../aws/iot-rules/vigilante_eventos.sql).

```sql
WHERE startswith(topic(3), 'vigilante-')
  AND (current.state.reported.puerta <> previous.state.reported.puerta
       OR current.state.reported.modo <> previous.state.reported.modo
       OR current.state.reported.alarma <> previous.state.reported.alarma
       OR current.state.reported.laser <> previous.state.reported.laser
       OR current.state.reported.detecciones > previous.state.reported.detecciones
       OR current.state.reported.cortes > previous.state.reported.cortes)
```

`vigilante_lecturas` y `vigilante_deteccion` no cambian: la primera ya guarda todo el `reported` (ahora con los 4 atributos del láser) y la segunda solo cuenta detecciones del PIR. La política del certificado tampoco cambia: el objeto sigue publicando solo en su propio Shadow.

### Acceso a los datos de los reportes (RF18): mínimo privilegio

| Pieza | Permiso | Qué no puede hacer |
|---|---|---|
| Dashboard (navegador) | Solo llama por HTTPS a la Function URL de `vigilante-reportes` | No recibe claves de AWS; no tiene ninguna operación de escritura |
| Lambda [`vigilante-reportes`](../lambda-reportes/lambda_function.py) (código de Rubén) | [`lambda-reportes/politica-rol.json`](../lambda-reportes/politica-rol.json): solo `dynamodb:Query` sobre `table/vigilante_historico` | No puede escribir en la tabla (`PutItem`, `UpdateItem`, `DeleteItem`), ni leer otras tablas, ni tocar el Shadow |

### Roles reales de cada función (observación 2 de la P4)

| Función | Permisos mínimos documentados | Rol asignado en la cuenta del curso |
|---|---|---|
| `vigilante-skill` | [`aws/lambda-role-policy.json`](../aws/lambda-role-policy.json) | `vigilante-lambda-role` |
| `vigilante-almacenamiento` | [`aws/almacenamiento-role-policy.json`](../aws/almacenamiento-role-policy.json): solo `PutItem` | **⚠ COMPLETAR** (Lambda › Configuración › Permisos) |
| `vigilante-logica` | [`lambda-logica/politica-rol.json`](../lambda-logica/politica-rol.json) | `PowerUserRole`: la cuenta del curso no permite crear roles |
| `vigilante-reportes` | [`lambda-reportes/politica-rol.json`](../lambda-reportes/politica-rol.json): solo `Query` | **⚠ COMPLETAR** |

Donde la cuenta obliga a usar `PowerUserRole`, el código de la función sigue siendo de solo lectura o de solo escritura según su archivo de permisos. El archivo documenta el rol que se usaría en producción.

---

# 3. Desarrollo e implementación

## 3.1 Firmware (parte de Alejandro)

| Archivo | Qué hace |
|---|---|
| [`include/config.h`](../include/config.h) | Pines (láser 32, LDR 34, pulsador 33, LED 2), tiempos de la barrera y del portal, y los nombres de los atributos del Shadow, iguales a los de la skill y la Lambda |
| [`src/actuators/LaserEmitter.h`](../src/actuators/LaserEmitter.h) / [`.cpp`](../src/actuators/LaserEmitter.cpp) | Actuador `laser`: arranca encendido (`LASER_DEFAULT_ON`), acepta solo `encendido` / `apagado` |
| [`src/settings/OperatingMode.cpp`](../src/settings/OperatingMode.cpp) | `lockdown()`: pasa a `bloqueo` desde una regla local |
| [`src/net/WifiPortal.h`](../src/net/WifiPortal.h) / [`.cpp`](../src/net/WifiPortal.cpp) | Portal cautivo no bloqueante, reconexión y LED de estado |
| [`src/input/HoldButton.h`](../src/input/HoldButton.h) / [`.cpp`](../src/input/HoldButton.cpp) | Pulsador mantenido 3 s, sin rebotes |
| [`src/main.cpp`](../src/main.cpp) | Crea y registra los objetos; decide al encender si se abre el portal |
| [`platformio.ini`](../platformio.ini) | `tzapu/WiFiManager@2.0.17` en el entorno `esp32dev-aws` (versión fija) |
| [`include/secrets.example.h`](../include/secrets.example.h) | Ya no tiene SSID ni contraseña de red; tiene `PORTAL_AP_PASSWORD` |

### Emisor láser

`applyDesired` compara el texto exacto con las constantes de `config.h`, igual que la Lambda de almacenamiento: `Encendido` o `encendída` se rechazan y quedan en el log. Un valor válido devuelve `true` aunque el láser ya estuviera en ese estado, para que `SmartObject` confirme el `reported` y la skill reciba la confirmación.

```cpp
bool LaserEmitter::turnOn() {
  if (on_) return false;  // ya encendido: no reiniciar la espera de la LDR
  on_ = true;
  onSinceMs_ = millis();
  write(true);
  Serial.println("[Laser] Encendido");
  return true;
}
```

Al encender el ESP32 el láser arranca encendido. Si en el Shadow quedó `desired.laser = "apagado"`, el delta del `get/accepted` lo apaga al conectarse: el Shadow manda, como con los demás actuadores.

### Portal cautivo

```cpp
wm_.setConfigPortalBlocking(false);            // las reglas del Edge siguen corriendo
wm_.setConnectTimeout(PORTAL_CONNECT_TIMEOUT_S);  // 10 s con la red guardada
const bool saved = wm_.getWiFiIsSaved();
wm_.setConfigPortalTimeout(saved ? PORTAL_TIMEOUT_S : 0);  // sin red guardada: sin límite
if (forcePortal) { openPortal("pulsador mantenido al encender"); return; }
if (!wm_.autoConnect(apName_.c_str(), apPassword_)) { /* portal abierto, no bloquea */ }
```

En cada `loop()`, `ensure()` llama a `wm_.process()`, detecta la conexión o su pérdida, reintenta la red guardada cada 5 s si el portal está cerrado y actualiza el LED. Las credenciales las guarda el ESP32 en su NVS al conectarse: persisten entre reinicios y entre cargas de firmware.

Al encender, `portalRequestedAtBoot()` solo espera si el pulsador ya está apretado. Un arranque normal no se demora:

```cpp
bool portalRequestedAtBoot() {
  portalButton.begin();
  while (portalButton.pressed()) {
    if (portalButton.update(millis())) return true;
    delay(10);
  }
  return false;
}
```

**Tamaños.** El firmware de la demo ocupa el 81,2 % de la flash (1 063 921 de 1 310 720 bytes) y el 14,7 % de la RAM. WiFiManager agrega unos 120 KB. El peor caso del `update` publicado, con los atributos del láser y la limpieza de `desired` de `LaserTripRule`, mide 426 B de los 1024 B del búfer de `ShadowClient` (prueba automática).

## 3.2 Configuración en la consola de AWS

| Paso | Dónde | Estado |
|---|---|---|
| SQL de `vigilante_eventos` (§2.9) | IoT Core › Enrutamiento de mensajes › Reglas | **⚠ COMPLETAR** fecha y captura |
| Deploy de `vigilante-almacenamiento` con `laser`, `barrera`, `cortes`, `ultimo_corte` y `corte#` | Lambda › Código › Deploy | **⚠ COMPLETAR** (después de la corrección de `corte#` de Luciana) |
| Prueba con el *Thing* `vigilante-654321` (P-A3) | IoT Core › Sombra clásica | **⚠ COMPLETAR** (§4, ALE-PA3) |
| `vigilante-reportes` con su rol, Function URL y CORS (pasos en [`lambda-reportes/README.md`](../lambda-reportes/README.md)) | Lambda + IAM | **⚠ COMPLETAR** fecha, captura y origen CORS |

---

# 4. Pruebas y validaciones (parte de Alejandro)

## 4.1 Pruebas automáticas

Se ejecutan con `powershell -ExecutionPolicy Bypass -File test/luciana/run.ps1` y en GitHub Actions en cada push.

| Prueba | Qué verifica | Resultado |
|---|---|---|
| [`test/alejandro/test_laser.cpp`](../test/alejandro/test_laser.cpp) | `LaserEmitter` arranca encendido, rechaza `Encendido`, `encendída`, `on`, vacío y números, y no reinicia `onSinceMs()`; `lockdown()` cambia una sola vez; el delta de voz `{"laser":"apagado","origen":"voz"}` se aplica y se confirma; el peor caso del `update` mide 426 B < 1024 B | OK |
| [`test/alejandro/test_portal.cpp`](../test/alejandro/test_portal.cpp) | El pulsador se activa exactamente a los 3 s y una sola vez; un toque corto o un rebote no lo activan; funciona al desbordar `millis()`; un arranque sin pulsador no espera | OK |
| Compilación `esp32dev`, `esp32dev-aws` y `tools/prueba_hardware` | El firmware completo compila sin warnings en los archivos del proyecto | OK |

## 4.2 Pruebas con el objeto físico

Plantilla con 10 repeticiones por prueba: [`docs/anexos/final/ale-mediciones.csv`](anexos/final/ale-mediciones.csv). Media, máximo y estado con `python tools/analizar_mediciones_ale.py`, que solo da "Aprobado" si están todas las repeticiones.

| ID | Prueba | Cómo | Valor declarado | Estado |
|---|---|---|---|---|
| ALE-L01 | Corte → primer pitido (`automatico`) | Video a 60 fps, 10 veces | ≤ 1 s | No verificado |
| ALE-L02 | Corte → inicio del giro del servo | Mismo video | ≤ 1 s | No verificado |
| ALE-E01 | PIR → inicio del cierre (`automatico`) | Video a 60 fps, 10 veces | ≤ 1 s | No verificado |
| ALE-E02 | PIR → primer pitido (`bloqueo`) | Video a 60 fps, 10 veces | ≤ 1 s | No verificado |
| ALE-W01 | Configurar una red nueva | Monitor serie: `[Portal] Abierto` → `[WiFi] Conectado` | ≤ 2 min | No verificado |
| ALE-W02 | Contraseña incorrecta | 3 intentos; reiniciar después | El portal sigue abierto | No verificado |
| ALE-W03 | Red guardada apagada al encender | Monitor serie: reinicio → `[Portal] Abierto`; cortar el haz con el portal abierto | ≤ 15 s; la barrera bloquea | No verificado |
| ALE-W04 | Reabrir el portal con el pulsador | Monitor serie, 10 veces | ≤ 5 s | No verificado |
| ALE-PA3 | *Thing* de prueba, Parte 2.4 de la guía | 4 documentos en la Sombra clásica | `lectura#`, `corte#` con `bloqueo: true`, `laser#` y `descartado` por `barrera: "rota"` | No verificado |

**Cómo medir con video.** Grabar a 60 fps con el estímulo (la mano cortando el haz, o entrando al campo del PIR) y la reacción en el mismo cuadro. El tiempo es (cuadro de la reacción − cuadro del estímulo) × 16,7 ms. El PIR tiene además su propio retardo de detección: el informe separa ese tiempo del tiempo de reacción del firmware, como pide el RNF8 de la P4.

---

# 5. Resultados (parte de Alejandro)

**⚠ COMPLETAR** con la salida de `python tools/analizar_mediciones_ale.py` cuando estén las mediciones: media y máximo de cada prueba frente al valor declarado. Las pruebas sin las 10 repeticiones quedan como "No verificado".

---

# 6. Atención de observaciones de la P4 (filas de Alejandro para la tabla RF19)

| # | Observación de la revisión de la P4 | Acción realizada | Evidencia |
|---|---|---|---|
| 1 | El buzzer se alimentaba directo del GPIO 26, cerca del límite de corriente del pin. | Transistor 2N2222 con 1 kΩ en la base; el buzzer toma 5 V del USB y el GPIO entrega ~2,6 mA. El firmware no cambia. | §2.3; `config.h` (`BUZZER_PIN`); **⚠ COMPLETAR** foto |
| 2 | El informe dudaba de qué rol IAM tenía `vigilante-almacenamiento`. | Se revisó el rol de cada función en la consola y se documentó sin condicionales. | §2.9, tabla de roles; **⚠ COMPLETAR** captura |
| 4 | Pocas repeticiones del Edge: 1 muestra de cierre y 3 de pitido. | ALE-E01 y ALE-E02 con 10 repeticiones cada una, más las de la barrera (ALE-L01 y ALE-L02). | `ale-mediciones.csv` |
| 6 | La prueba con el *Thing* de prueba (P-A3) no se ejecutó. | Se ejecuta la Parte 2.4 de la guía del láser con `vigilante-654321`, que cubre los mismos pasos más los registros del láser. | ALE-PA3; **⚠ COMPLETAR** capturas |

Otras correcciones de Alejandro en este entregable: la integración continua no ejecutaba la prueba del láser (ahora ejecuta `test_laser` y `test_portal`), y `aws/README.md` no documentaba los registros `corte#` y `laser#` ni sus patrones de acceso (`begins_with(tipo_ts, 'corte#2026-12')`).

---

# 7. Conclusiones (Alejandro)

- La arquitectura de interfaces de la P3 permitió agregar un sensor, un actuador y una regla sin tocar `SmartObject` ni la capa MQTT. El único cambio fuera de las clases nuevas fue `OperatingMode::lockdown()`, y la única corrección de `SmartObject` (proteger los settings al reconectar) apareció al analizar la secuencia sin conexión antes de montar nada.
- La barrera debe resolverse en el Edge: la regla necesita el modo, la puerta y el buzzer, que están en el ESP32, y tiene que funcionar sin Internet. La Nube solo guarda los cortes para los reportes.
- Un portal cautivo bloqueante habría dejado la vitrina sin vigilancia mientras se configura la red. Con el modo no bloqueante, la configuración de red y la protección son independientes.
- **⚠ COMPLETAR** con una conclusión apoyada en las mediciones de ALE-L01/L02 (por ejemplo, el tiempo real de corte → bloqueo frente al de la regla de la Nube de la P4).

# 8. Recomendaciones (Alejandro)

- **Láser en un transistor** si su corriente medida supera 20 mA, igual que el buzzer.
- **Reabrir el portal también con el objeto encendido** (pulsador mantenido 5 s en funcionamiento), para no tener que reiniciar en una sala con público.
- **Sensor magnético (reed) en la puerta de la vitrina.** El servo no mide su posición: `puerta: cerrada` es la posición ordenada, no la real.
- **Batería de respaldo** para el ESP32: hoy un corte de luz apaga el láser y la vigilancia; con una batería, el objeto seguiría protegiendo y reportaría al volver la red.
- **Certificados por dispositivo con *fleet provisioning*** de AWS IoT, para fabricar varias vitrinas sin compilar un firmware distinto por *Thing*.

# 9. Anexos (Alejandro)

- Mediciones: [`docs/anexos/final/ale-mediciones.csv`](anexos/final/ale-mediciones.csv) y [`tools/analizar_mediciones_ale.py`](../tools/analizar_mediciones_ale.py).
- Configuración: [`aws/iot-rules/vigilante_eventos.sql`](../aws/iot-rules/vigilante_eventos.sql), [`lambda-reportes/politica-rol.json`](../lambda-reportes/politica-rol.json) y [`aws/README.md`](../aws/README.md).
- **⚠ COMPLETAR:** circuito final, fotos del montaje y de la maqueta, videos de ALE-L01/L02 y ALE-E01/E02 (o su enlace con acceso verificado), logs del monitor serie del portal y capturas de la consola.

---

## Antes de integrar (borrar esta sección en el informe final)

Cosas que Alejandro hace fuera del repositorio y que completan los ⚠ de este documento:

1. Agregar `#define PORTAL_AP_PASSWORD "..."` (8 caracteres o más) a su `include/secrets.h` local; sin eso `esp32dev-aws` no compila. Las líneas `WIFI_SSID` y `WIFI_PASSWORD` ya se pueden borrar.
2. Montar el pulsador (GPIO 33 a GND), el transistor del buzzer, el láser y la LDR; calibrar la LDR; medir la corriente del láser.
3. Consola de AWS: SQL de `vigilante_eventos`, Deploy de `vigilante-almacenamiento` (después de la corrección de Luciana), prueba ALE-PA3, revisar el rol de cada Lambda y crear `vigilante-reportes` con el código de Rubén.
4. Mediciones del martes 8: completar `ale-mediciones.csv` y la sección 5.
5. Fotos, circuito final y videos en `docs/anexos/final/`.
