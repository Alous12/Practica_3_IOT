#pragma once

#include <cstring>
#include "actuators/DoorLock.h"
#include "core/ControlRule.h"
#include "config.h"

/** Diagnostico por USB del firmware AWS. Funciona tambien sin red.
 * Una apertura requiere modo manual; no cambia el modo ni desactiva reglas.
 * SmartObject publica el resultado como accion local y limpia el desired viejo.
 */
class UsbDoorRule : public ControlRule {
 public:
  explicit UsbDoorRule(DoorLock &door) : door_(door) {}

  void submit(char command) {
    if (command == 'a' || command == 'c') pending_ = command;
  }

  bool evaluate(JsonObjectConst reported) override {
    const char command = pending_;
    pending_ = 0;
    if (!command) return false;
    const char *mode = reported[KEY_MODE] | "";
    if (command == 'a' && strcmp(mode, MODE_MANUAL) != 0) {
      Serial.println("[USB] Apertura rechazada: se requiere modo manual.");
      return false;
    }
    JsonDocument value;
    value.set(command == 'a' ? DOOR_OPEN : DOOR_CLOSED);
    if (!door_.applyDesired(value.as<JsonVariantConst>())) return false;
    Serial.printf("[USB] Puerta: %s (posicion ordenada, verificar fisicamente).\n",
                  command == 'a' ? DOOR_OPEN : DOOR_CLOSED);
    return true;
  }

  void clearDesired(JsonObject desired) const override {
    desired[KEY_DOOR] = nullptr;
    desired[KEY_ORIGIN] = nullptr;
  }

 private:
  DoorLock &door_;
  char pending_ = 0;
};
