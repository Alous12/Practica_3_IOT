#pragma once
#include <cstring>
#include "config.h"
#include "core/Actuator.h"

/** Doble del pestillo: permite comprobar llamadas aun cuando ya estaba cerrado. */
class DoorLock : public Actuator {
 public:
  int closeCalls = 0;
  const char *key() const override { return KEY_DOOR; }
  void begin() override { closed_ = true; closeCalls = 0; }
  void loop(unsigned long) override {}
  bool isClosed() const { return closed_; }
  bool close() { ++closeCalls; const bool changed = !closed_; closed_ = true; return changed; }
  bool applyDesired(JsonVariantConst value) override {
    const char *text = value.is<const char *>() ? value.as<const char *>() : nullptr;
    if (!text) return false;
    if (strcmp(text, DOOR_CLOSED) == 0) return close();
    if (strcmp(text, DOOR_OPEN) != 0) return false;
    const bool changed = closed_; closed_ = false; return changed;
  }
  void report(JsonObject state) const override {
    state[KEY_DOOR] = closed_ ? DOOR_CLOSED : DOOR_OPEN;
  }
 private:
  bool closed_ = true;
};
