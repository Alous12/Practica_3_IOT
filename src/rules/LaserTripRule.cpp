#include "rules/LaserTripRule.h"
#include <cstring>
#include "config.h"
#include "sensors/BeamSensor.h"
#include "settings/OperatingMode.h"
#include "actuators/DoorLock.h"
#include "actuators/Buzzer.h"

bool LaserTripRule::evaluate(JsonObjectConst reported) {
  const char *mode = reported[KEY_MODE] | MODE_MANUAL;
  if (!beam_.cutStarted() ||
      (strcmp(mode, MODE_AUTO) != 0 && strcmp(mode, MODE_LOCKDOWN) != 0)) return false;
  // Evaluar cada efecto por separado: || cortocircuitaria puerta y alarma.
  const bool modeChanged = mode_.lockdown();
  const bool doorChanged = door_.close();
  const bool alarmChanged = !buzzer_.isOn();
  if (alarmChanged) buzzer_.turnOn();
  return modeChanged || doorChanged || alarmChanged;
}

void LaserTripRule::clearDesired(JsonObject desired) const {
  desired[KEY_MODE] = nullptr;
  desired[KEY_DOOR] = nullptr;
  desired[KEY_ALARM] = nullptr;
  desired[KEY_ORIGIN] = nullptr;
}
