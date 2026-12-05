/**
 * Implementación de la regla del Edge de la barrera láser (RF21).
 * Capa: lógica local (Luciana).
 *
 * Esqueleto: no actúa todavía. Luciana completa evaluate() y clearDesired()
 * según LaserTripRule.h.
 */
#include "rules/LaserTripRule.h"

#include "actuators/Buzzer.h"
#include "actuators/DoorLock.h"
#include "config.h"
#include "sensors/BeamSensor.h"
#include "settings/OperatingMode.h"

bool LaserTripRule::evaluate(JsonObjectConst) { return false; }

void LaserTripRule::clearDesired(JsonObject) const {}
