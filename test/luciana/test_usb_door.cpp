#include <cassert>
#include <iostream>
#include <string>
#include "Arduino.h"
#include "WiFi.h"
#include "app/SmartObject.h"
#include "net/ShadowClient.h"
#include "rules/UsbDoorRule.h"
#include "settings/OperatingMode.h"

unsigned long fakeMillis = 100;
int fakeLevel = 0, servoAngle = -1;
bool servoAttached = false;
SerialMock Serial;
WiFiMock WiFi;

int main() {
  DoorLock door(25, 90, 0, 700);
  OperatingMode mode;
  ShadowClient shadow;
  UsbDoorRule usb(door);
  SmartObject obj(shadow, 500, 60000);
  obj.addActuator(&door);
  obj.addSetting(&mode);
  obj.addRule(&usb);
  obj.begin();

  // Una apertura manual actua sin red y no se revierte por desired antiguo.
  usb.submit('a'); obj.loop(fakeMillis);
  assert(!door.isClosed() && servoAngle == 0 && shadow.reports == 0);
  JsonDocument delta;
  delta[KEY_DOOR] = DOOR_CLOSED; delta[KEY_ORIGIN] = "voz";
  shadow.delta(delta.as<JsonObjectConst>());
  assert(!door.isClosed());
  shadow.online = true; shadow.connect();
  shadow.publishOk = false; obj.loop(++fakeMillis);
  shadow.delta(delta.as<JsonObjectConst>());
  assert(!door.isClosed() && shadow.reports == 0);
  shadow.publishOk = true; obj.loop(++fakeMillis);
  assert(shadow.reports == 1);
  assert(shadow.last[KEY_ORIGIN].as<const char *>() == std::string(ORIGIN_EDGE));
  assert(shadow.last[KEY_DOOR].as<const char *>() == std::string(DOOR_OPEN));
  assert(!shadow.lastDesired[KEY_DOOR].isUnbound());
  assert(shadow.lastDesired[KEY_DOOR].isNull());

  // Cerrar siempre se permite; abrir exige manual, incluso sin conexion.
  shadow.online = false;
  for (const char *name : {MODE_AUTO, MODE_LOCKDOWN}) {
    JsonDocument value; value.set(name);
    mode.applyDesired(value.as<JsonVariantConst>());
    usb.submit('c'); obj.loop(++fakeMillis);
    assert(door.isClosed() && servoAngle == 90);
    usb.submit('a'); obj.loop(++fakeMillis);
    assert(door.isClosed() && servoAngle == 90);
  }

  // Repetir cierre o recibir CR/LF no vuelve a energizar el servo.
  fakeMillis += 700; obj.loop(fakeMillis);
  fakeMillis += 40; obj.loop(fakeMillis);
  assert(!servoAttached);
  usb.submit('c'); obj.loop(++fakeMillis); assert(!servoAttached);
  usb.submit('\n'); obj.loop(++fakeMillis); assert(!servoAttached);
  usb.submit('l'); obj.loop(++fakeMillis); assert(!servoAttached);
  JsonDocument value; value.set(MODE_MANUAL);
  mode.applyDesired(value.as<JsonVariantConst>());
  usb.submit('a'); obj.loop(++fakeMillis);
  assert(!door.isClosed() && servoAttached);
  usb.submit('c'); obj.loop(++fakeMillis);
  assert(door.isClosed());
  std::cout << "OK: USB sin red, limpieza de desired, reintento, modos y PWM.\n";
}
