#include <cassert>
#include <iostream>
#include <string>
#include "Arduino.h"
#include "WiFi.h"
#include "app/SmartObject.h"
#include "net/ShadowClient.h"
#include "actuators/DoorLock.h"
#include "actuators/Buzzer.h"
#include "sensors/BeamSensor.h"
#include "settings/OperatingMode.h"
#include "settings/IntSetting.h"
#include "rules/LaserTripRule.h"

unsigned long fakeMillis = 0;
int fakeLevel = 0;
SerialMock Serial;
WiFiMock WiFi;

struct Fixture {
  BeamSensor beam;
  OperatingMode mode;
  IntSetting threshold{KEY_MAX_DETECTIONS, 3, 1, 20};
  DoorLock door;
  Buzzer buzzer;
  LaserTripRule rule{beam, mode, door, buzzer};
  ShadowClient shadow;
  SmartObject object{shadow, 500, 60000};
  Fixture() {
    fakeMillis = 100;
    object.addSensor(&beam);
    object.addActuator(&door); object.addActuator(&buzzer);
    object.addSetting(&mode); object.addSetting(&threshold);
    object.addRule(&rule); object.begin();
  }
  void step(bool cut = false) {
    beam.nextCut = cut; fakeMillis += 10; object.loop(fakeMillis);
  }
  void command(const char *key, const char *value) {
    JsonDocument d; d[key] = value; d[KEY_ORIGIN] = ORIGIN_VOICE;
    shadow.delta(d.as<JsonObjectConst>());
  }
  void oldDelta() {
    JsonDocument d;
    d[KEY_MODE] = MODE_AUTO; d[KEY_DOOR] = DOOR_OPEN;
    d[KEY_ALARM] = ALARM_OFF; d[KEY_ORIGIN] = ORIGIN_VOICE;
    d[KEY_MAX_DETECTIONS] = 7; // otro setting no protegido debe seguir aplicandose
    shadow.delta(d.as<JsonObjectConst>());
  }
};

int main() {
  { // Manual cuenta en el sensor pero no modifica los actuadores ni el modo.
    Fixture f; f.command(KEY_DOOR, DOOR_OPEN); f.step(true);
    assert(f.beam.cutStarted() && !f.door.isClosed() && !f.buzzer.isOn());
    assert(std::string(f.mode.value()) == MODE_MANUAL && f.door.closeCalls == 0);
  }
  { // Automatico, SIN red: evaluar los tres efectos sin cortocircuito.
    Fixture f; f.command(KEY_MODE, MODE_AUTO); f.command(KEY_DOOR, DOOR_OPEN);
    f.step(true);
    assert(std::string(f.mode.value()) == MODE_LOCKDOWN);
    assert(f.door.isClosed() && f.buzzer.isOn() && f.door.closeCalls == 1);
    assert(f.shadow.attempts == 0);
    // get/accepted antiguo no revierte el bloqueo; tampoco tras fallo de envio.
    f.shadow.online = true; f.shadow.connect(); f.shadow.publishOk = false;
    for (int i = 0; i < 2; ++i) {
      f.oldDelta(); f.step();
      assert(std::string(f.mode.value()) == MODE_LOCKDOWN);
      assert(f.door.isClosed() && f.buzzer.isOn());
      assert(f.threshold.value() == 7 && f.shadow.reports == 0);
    }
    f.shadow.publishOk = true; f.step();
    assert(f.shadow.reports == 1 && f.shadow.lastDesired.size() == 4);
    for (const char *key : {KEY_MODE, KEY_DOOR, KEY_ALARM, KEY_ORIGIN}) {
      assert(!f.shadow.lastDesired[key].isUnbound());
      assert(f.shadow.lastDesired[key].isNull());
    }
    assert(std::string(f.shadow.last[KEY_MODE].as<const char *>()) == MODE_LOCKDOWN);
    assert(std::string(f.shadow.last[KEY_ORIGIN].as<const char *>()) == ORIGIN_EDGE);
    assert(f.shadow.last[KEY_CUTS].as<int>() == 1);
    // Tras enviar limpieza, una orden nueva funciona normalmente.
    f.command(KEY_MODE, MODE_MANUAL);
    assert(std::string(f.mode.value()) == MODE_MANUAL);
  }
  { // Modo y puerta ya coinciden: el corte debe reencender la alarma apagada.
    Fixture f; f.command(KEY_MODE, MODE_LOCKDOWN); f.step(true);
    assert(f.door.closeCalls == 1 && f.buzzer.onCalls == 1 && f.buzzer.isOn());
  }
  { // Buzzer encendido: no renovar el temporizador; puerta aun debe cerrarse.
    Fixture f; f.command(KEY_MODE, MODE_LOCKDOWN); f.command(KEY_ALARM, ALARM_ON);
    f.command(KEY_DOOR, DOOR_OPEN);
    const auto started = f.buzzer.onSinceMs(); const auto calls = f.buzzer.onCalls;
    f.step(true);
    assert(f.door.isClosed() && f.buzzer.onCalls == calls);
    assert(f.buzzer.onSinceMs() == started);
    JsonDocument state; state[KEY_MODE] = MODE_LOCKDOWN;
    assert(!f.rule.evaluate(state.as<JsonObjectConst>())); // ningun efecto cambia
  }
  { // Contrato: laser apagado => el doble no entrega cortes.
    Fixture f; f.command(KEY_MODE, MODE_AUTO); f.command(KEY_DOOR, DOOR_OPEN);
    f.beam.armed = false; f.step(true);
    assert(!f.beam.cutStarted() && !f.door.isClosed() && !f.buzzer.isOn());
    assert(std::string(f.mode.value()) == MODE_AUTO);
  }
  { // Sin flanco, modo ausente o no reconocido: no actuar.
    Fixture f; JsonDocument state;
    state[KEY_MODE] = MODE_AUTO;
    assert(!f.rule.evaluate(state.as<JsonObjectConst>()));
    f.beam.nextCut = true; f.beam.update(fakeMillis);
    state.clear(); assert(!f.rule.evaluate(state.as<JsonObjectConst>()));
    state[KEY_MODE] = "invalido"; assert(!f.rule.evaluate(state.as<JsonObjectConst>()));
    assert(f.door.closeCalls == 0 && !f.buzzer.isOn());
    JsonDocument desired; desired[KEY_LASER] = LASER_ON;
    f.rule.clearDesired(desired.as<JsonObject>());
    assert(std::string(desired[KEY_LASER].as<const char *>()) == LASER_ON);
    assert(desired.size() == 5); // no borrar la limpieza de otra regla
  }
  std::cout << "OK Luciana: LaserTripRule, manual/automatico/bloqueo, rearme, sin red, "
               "delta antiguo, reintento, limpieza y settings independientes.\n";
}
