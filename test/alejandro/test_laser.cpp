/**
 * Prueba host (g++) de la parte de Alejandro de la barrera láser:
 *  - LaserEmitter: estado inicial, órdenes válidas e inválidas, pin y onSinceMs().
 *  - OperatingMode::lockdown(): pasa a bloqueo una sola vez.
 *  - Integración con SmartObject: los atributos nuevos llegan a reported, el delta de
 *    Alexa apaga el láser y el documento publicado cabe en el búfer de ShadowClient.
 * No usa ESP32 ni AWS. Ver test/alejandro/README.md.
 */
#include <cassert>
#include <cstring>
#include <iostream>

#include "Arduino.h"
#include "WiFi.h"
#include "config.h"
#include "actuators/Buzzer.h"  // doble de test/luciana/alarm_stubs
#include "actuators/DoorLock.h"
#include "actuators/LaserEmitter.h"
#include "app/SmartObject.h"
#include "net/ShadowClient.h"  // doble de test/luciana/stubs
#include "rules/LaserTripRule.h"
#include "sensors/BeamSensor.h"
#include "sensors/PirSensor.h"
#include "settings/IntSetting.h"
#include "settings/OperatingMode.h"

unsigned long fakeMillis = 0;
int fakeLevel = 0, servoAngle = -1;
bool servoAttached = false;
SerialMock Serial;
WiFiMock WiFi;

namespace {

bool order(Actuator &actuator, JsonVariantConst value) { return actuator.applyDesired(value); }

bool orderText(Actuator &actuator, const char *text) {
  JsonDocument doc;
  doc.set(text);
  return order(actuator, doc.as<JsonVariantConst>());
}

const char *reportedLaser(const LaserEmitter &laser) {
  static JsonDocument doc;
  doc.clear();
  laser.report(doc.to<JsonObject>());
  return doc[KEY_LASER].as<const char *>();
}

void testLaserEmitter() {
  fakeMillis = 1000;
  fakeWrittenLevel() = -1;
  LaserEmitter laser(LASER_PIN);
  laser.begin();
  assert(laser.isOn() && fakeWrittenLevel() == HIGH);  // LASER_DEFAULT_ON = 1
  assert(laser.onSinceMs() == 1000);
  assert(std::strcmp(laser.key(), KEY_LASER) == 0);
  assert(std::strcmp(reportedLaser(laser), LASER_ON) == 0);

  fakeMillis = 2000;
  assert(orderText(laser, LASER_OFF) && !laser.isOn() && fakeWrittenLevel() == LOW);
  assert(std::strcmp(reportedLaser(laser), LASER_OFF) == 0);
  assert(!laser.turnOff());  // ya apagado: no cambia

  // Valores inválidos: se rechazan y el estado no cambia (igual que la Lambda).
  for (const char *bad : {"Encendido", "encendída", "on", ""}) {
    assert(!orderText(laser, bad) && !laser.isOn());
  }
  JsonDocument number;
  number.set(1);
  assert(!order(laser, number.as<JsonVariantConst>()) && !laser.isOn());

  fakeMillis = 3000;
  assert(orderText(laser, LASER_ON) && laser.isOn() && fakeWrittenLevel() == HIGH);
  assert(laser.onSinceMs() == 3000);
  fakeMillis = 4000;
  assert(orderText(laser, LASER_ON));  // válido aunque ya estaba encendido...
  assert(!laser.turnOn() && laser.onSinceMs() == 3000);  // ...sin reiniciar la espera

  LaserEmitter off(LASER_PIN, false);
  off.begin();
  assert(!off.isOn() && fakeWrittenLevel() == LOW);
  std::cout << "OK: LaserEmitter" << std::endl;
}

void testLockdown() {
  OperatingMode mode;
  assert(std::strcmp(mode.value(), MODE_MANUAL) == 0);
  assert(mode.lockdown() && std::strcmp(mode.value(), MODE_LOCKDOWN) == 0);
  assert(!mode.lockdown());  // ya en bloqueo
  assert(mode.autoLockEnabled());

  JsonDocument doc;
  doc.set(MODE_MANUAL);
  assert(mode.applyDesired(doc.as<JsonVariantConst>()));  // la voz sí puede salir
  doc.set(MODE_AUTO);
  assert(mode.applyDesired(doc.as<JsonVariantConst>()));
  assert(mode.lockdown() && std::strcmp(mode.value(), MODE_LOCKDOWN) == 0);
  std::cout << "OK: OperatingMode::lockdown" << std::endl;
}

void testSmartObject() {
  fakeMillis = 0;
  fakeLevel = 0;
  ShadowClient shadow;
  PirSensor pir(PIR_PIN, PIR_WARMUP_MS);
  DoorLock door(SERVO_PIN, SERVO_ANGLE_CLOSED, SERVO_ANGLE_OPEN, SERVO_SETTLE_MS);
  Buzzer buzzer;
  LaserEmitter laser(LASER_PIN);
  BeamSensor beam(BEAM_PIN, laser);
  OperatingMode mode;
  IntSetting maxDetections(KEY_MAX_DETECTIONS, DEFAULT_MAX_DETECTIONS,
                           MAX_DETECTIONS_MIN, MAX_DETECTIONS_MAX);
  IntSetting windowMinutes(KEY_WINDOW_MIN, DEFAULT_WINDOW_MIN,
                           WINDOW_MINUTES_MIN, WINDOW_MINUTES_MAX);
  LaserTripRule laserTrip(beam, mode, door, buzzer);
  SmartObject object(shadow, REPORT_MIN_GAP_MS, REPORT_PERIOD_MS);
  object.addSensor(&pir);
  object.addSensor(&beam);
  object.addActuator(&door);
  object.addActuator(&buzzer);
  object.addActuator(&laser);
  object.addSetting(&mode);
  object.addSetting(&maxDetections);
  object.addSetting(&windowMinutes);
  object.addRule(&laserTrip);
  object.begin();

  shadow.online = true;
  shadow.connect();
  object.loop(fakeMillis);
  assert(shadow.reports == 1);
  JsonObjectConst reported = shadow.last.as<JsonObjectConst>();
  assert(std::strcmp(reported[KEY_LASER] | "", LASER_ON) == 0);
  // Los 4 atributos nuevos llegan siempre, con valores que la Lambda acepta.
  assert(!reported[KEY_BEAM].isNull() && reported[KEY_CUTS].is<int>());
  assert(reported[KEY_LAST_CUT].is<int>());

  // Delta de Alexa ("apaga el láser"): se aplica y se confirma de inmediato.
  JsonDocument delta;
  delta[KEY_LASER] = LASER_OFF;
  delta[KEY_ORIGIN] = ORIGIN_VOICE;
  shadow.delta(delta.as<JsonObjectConst>());
  fakeMillis += 10;
  object.loop(fakeMillis);
  assert(shadow.reports == 2 && !laser.isOn());
  reported = shadow.last.as<JsonObjectConst>();
  assert(std::strcmp(reported[KEY_LASER] | "", LASER_OFF) == 0);
  assert(std::strcmp(reported[KEY_ORIGIN] | "", ORIGIN_VOICE) == 0);

  // Peor caso del documento que publica ShadowClient (búfer de 1024 B): reported con
  // contadores y horas máximos, más la limpieza de desired que hará LaserTripRule.
  JsonDocument worst;
  worst["state"]["reported"] = shadow.last.as<JsonObjectConst>();
  JsonObject r = worst["state"]["reported"];
  r[KEY_DETECTIONS] = 4294967295UL;
  r[KEY_CUTS] = 4294967295UL;
  r[KEY_LAST_DETECTION] = 4102444800UL;
  r[KEY_LAST_CUT] = 4102444800UL;
  r[KEY_SEQ] = UINT64_MAX;
  r["publicado_ms"] = 4102444800000ULL;
  worst["clientToken"] = "p4102444800000-s18446744073709551615";
  r[KEY_UPTIME] = 4294967UL;
  r[KEY_RSSI] = -100;
  r[KEY_BEAM] = BEAM_IDLE;
  r[KEY_ALARM] = ALARM_ON;
  r[KEY_MODE] = MODE_AUTO;
  r[KEY_ORIGIN] = "0123456789abcdef";  // ORIGIN_MAX_LEN
  for (const char *key : {KEY_MODE, KEY_DOOR, KEY_ALARM, KEY_ORIGIN}) {
    worst["state"]["desired"][key] = nullptr;
  }
  const size_t size = measureJson(worst);
  std::cout << "Peor caso del update publicado: " << size << " B (limite 1023)" << std::endl;
  assert(size < 1024);
  std::cout << "OK: integración con SmartObject" << std::endl;
}

}  // namespace

int main() {
  testLaserEmitter();
  testLockdown();
  testSmartObject();
  std::cout << "OK: barrera láser (Alejandro)" << std::endl;
  return 0;
}
