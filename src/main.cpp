/**
 * Punto de entrada: crea los objetos, los registra en SmartObject y atiende la red.
 * esp32dev: prueba LOCAL por serie; NO se conecta a AWS ni usa Alexa.
 * esp32dev-aws: WiFi con portal cautivo (RF16), MQTT/TLS y Shadow; requiere secrets.h.
 */
#include <Arduino.h>
#include <esp_system.h>
#include "actuators/Buzzer.h"
#include "actuators/DoorLock.h"
#include "actuators/LaserEmitter.h"
#include "app/SmartObject.h"
#include "config.h"
#include "sensors/BeamSensor.h"
#include "sensors/PirSensor.h"
#include "rules/AlarmRule.h"
#include "rules/AutoLockRule.h"
#include "rules/LaserTripRule.h"
#include "rules/UsbDoorRule.h"
#include "settings/IntSetting.h"
#include "settings/OperatingMode.h"

#ifndef FIRMWARE_LOCAL_TEST
#error "Seleccione un entorno de platformio.ini."
#endif

// Hardware y parámetros: no dependen del transporte (local o AWS).
namespace {
PirSensor pir(PIR_PIN, PIR_WARMUP_MS);
DoorLock door(SERVO_PIN, SERVO_ANGLE_CLOSED, SERVO_ANGLE_OPEN, SERVO_SETTLE_MS);
Buzzer buzzer(BUZZER_PIN);
LaserEmitter laser(LASER_PIN);
BeamSensor beam(BEAM_PIN, laser);
OperatingMode mode;
IntSetting maxDetections(KEY_MAX_DETECTIONS, DEFAULT_MAX_DETECTIONS,
                         MAX_DETECTIONS_MIN, MAX_DETECTIONS_MAX);
IntSetting windowMinutes(KEY_WINDOW_MIN, DEFAULT_WINDOW_MIN,
                         WINDOW_MINUTES_MIN, WINDOW_MINUTES_MAX);
}  // namespace

#if FIRMWARE_LOCAL_TEST
namespace {
/** Transporte de diagnóstico LOCAL: JSON por USB; no representa AWS (RF2/RF3).
 * Cada letra genera un delta de prueba, solo tras una orden explícita del operador:
 *   a/c = abrir/cerrar la puerta; l = encender/apagar el láser;
 *   u = modo automático; n = modo manual.
 */
class LocalShadowPort : public ShadowPort {
 public:
  bool connected() override { return true; }
  bool publishReported(JsonObjectConst reported) override {
    return publishUpdate(reported, JsonObjectConst());
  }
  bool publishUpdate(JsonObjectConst reported, JsonObjectConst desired) override {
    JsonDocument doc;
    doc["state"]["reported"] = reported;
    if (desired.size() > 0) doc["state"]["desired"] = desired;
    Serial.printf("[LOCAL t_ms=%lu] ", millis());
    serializeJson(doc, Serial);
    Serial.println();
    return true;
  }
  void onDelta(DeltaHandler handler) override { delta_ = handler; }
  void onConnected(ConnectedHandler handler) override { connected_ = handler; }
  void begin() { if (connected_) connected_(); }
  void loop() {
    // Una orden por iteración para no acumular trabajo bloqueante.
    if (!Serial.available()) return;
    JsonDocument doc;
    switch (Serial.read()) {
      case 'a': doc[KEY_DOOR] = DOOR_OPEN; break;
      case 'c': doc[KEY_DOOR] = DOOR_CLOSED; break;
      case 'l': doc[KEY_LASER] = laser.isOn() ? LASER_OFF : LASER_ON; break;
      case 'u': doc[KEY_MODE] = MODE_AUTO; break;
      case 'n': doc[KEY_MODE] = MODE_MANUAL; break;
      default: return;  // otras letras y saltos de línea se ignoran
    }
    if (delta_) delta_(doc.as<JsonObjectConst>());
  }
 private:
  DeltaHandler delta_;
  ConnectedHandler connected_;
};
LocalShadowPort channel;
}  // namespace
#else
#if !__has_include("net/ShadowClient.h") || !__has_include("net/WifiPortal.h") || !__has_include("net/TimeSync.h") || !__has_include("secrets.h")
#error "Complete include/secrets.h desde secrets.example.h para compilar la demo AWS."
#endif
#include "input/HoldButton.h"
#include "net/ShadowClient.h"
#include "net/TimeSync.h"
#include "net/WifiPortal.h"
#include "secrets.h"
#ifndef PORTAL_AP_PASSWORD
#error "Agregue PORTAL_AP_PASSWORD (8 caracteres o más) a include/secrets.h; ver secrets.example.h."
#endif
namespace {
/** Código de vinculación (RF7): la parte numérica del Thing, la que el usuario dice a Alexa. */
const char *linkingCode() {
  return strncmp(THING_NAME, THING_PREFIX, strlen(THING_PREFIX)) == 0
             ? THING_NAME + strlen(THING_PREFIX) : THING_NAME;
}
WifiPortal wifi(linkingCode(), PORTAL_AP_PASSWORD, WIFI_RETRY_MS, STATUS_LED_PIN);
HoldButton portalButton(PORTAL_BUTTON_PIN, PORTAL_HOLD_MS);
ShadowClient shadow(AWS_IOT_ENDPOINT, MQTT_PORT, THING_NAME, AWS_ROOT_CA,
                    AWS_DEVICE_CERT, AWS_PRIVATE_KEY, MQTT_RETRY_MS);
/** Adapta la API del código base anterior, sin modificar net/. */
class AwsShadowPort : public ShadowPort {
 public:
  bool connected() override { return shadow.connected(); }
  bool publicationPending() const override { return shadow.publicationPending(); }
  bool publishReported(JsonObjectConst value) override { return shadow.publishReported(value); }
  bool publishUpdate(JsonObjectConst reported, JsonObjectConst desired) override {
    return shadow.publishUpdate(reported, desired);
  }
  void onDelta(DeltaHandler handler) override { shadow.onDelta(handler); }
  void onConnected(ConnectedHandler handler) override { shadow.onConnected(handler); }
};
AwsShadowPort channel;

/** RF16: el portal se reabre manteniendo el pulsador PORTAL_HOLD_MS al encender. */
bool portalRequestedAtBoot() {
  portalButton.begin();
  // Solo espera si ya está apretado: un arranque normal no se demora.
  while (portalButton.pressed()) {
    if (portalButton.update(millis())) return true;
    delay(10);
  }
  return false;
}
}  // namespace
#endif

namespace {
SmartObject smartObject(channel, REPORT_MIN_GAP_MS, REPORT_PERIOD_MS);
AutoLockRule autoLock(pir, door);
LaserTripRule laserTrip(beam, mode, door, buzzer);
AlarmRule alarmRule(pir, buzzer);
#if !FIRMWARE_LOCAL_TEST
UsbDoorRule usbDoor(door);
#endif
}  // namespace

void setup() {
  Serial.begin(SERIAL_BAUD);
  delay(200);
  Serial.printf("\n[Vigilante] Reinicio: %d\n", static_cast<int>(esp_reset_reason()));
  smartObject.addSensor(&pir);
  smartObject.addSensor(&beam);
  smartObject.addActuator(&door);
  smartObject.addActuator(&buzzer);
  smartObject.addActuator(&laser);
  smartObject.addSetting(&mode);
  smartObject.addSetting(&maxDetections);
  smartObject.addSetting(&windowMinutes);
  smartObject.addRule(&autoLock);
  // Antes de AlarmRule: el corte enciende la alarma y AlarmRule solo cuenta sus 30 s.
  smartObject.addRule(&laserTrip);
  smartObject.addRule(&alarmRule);
#if !FIRMWARE_LOCAL_TEST
  smartObject.addRule(&usbDoor);
#endif
  smartObject.begin();
#if FIRMWARE_LOCAL_TEST
  Serial.println("[LOCAL] Sin AWS ni Alexa. a=abrir; c=cerrar; l=láser; u=automático; "
                 "n=manual. PIR: esperar 60 s.");
  channel.begin();
#else
  // El código de vinculación es lo que el usuario le dice a Alexa (RF7): el dispositivo
  // lo muestra al iniciar y también en el portal cautivo.
  Serial.println("==============================================");
  Serial.println(" Vigilante Inteligente (PIR, cerradura, alarma y barrera láser)");
  Serial.printf(" Thing:                  %s\n", THING_NAME);
  Serial.printf(" Código de vinculación:  %s\n", linkingCode());
  Serial.printf(" Portal WiFi: mantener el pulsador %lu s al encender\n", PORTAL_HOLD_MS / 1000);
  Serial.println("==============================================");
  Serial.println("[USB] a=abrir (manual); c=cerrar; w=pausar WiFi; r=restaurar WiFi.");
  wifi.begin(portalRequestedAtBoot());
  shadow.begin(MQTT_BUFFER_SIZE);
#endif
}

void loop() {
#if FIRMWARE_LOCAL_TEST
  channel.loop();
#else
  if (Serial.available()) {
    const char command = static_cast<char>(Serial.read());
    if (command == 'w') wifi.pauseForTest();
    else if (command == 'r') wifi.resumeAfterTest();
    else usbDoor.submit(command);
  }
  const unsigned long now = millis();
  const bool wifiOk = wifi.ensure(now);
  if (wifi.justConnected()) {
    TimeSync::begin();
    shadow.retryNow();
  }
  if (wifiOk && shadow.ensure(now)) shadow.loop();
#endif
  // Tomar la hora después de red/comandos: no pasar un tiempo anterior al servo.
  smartObject.loop(millis());
}
