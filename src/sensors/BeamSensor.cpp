/**
 * Implementación del receptor de la barrera láser (RF1, RF20).
 * Capa: hardware (Rubén).
 *
 * Esqueleto: compila y reporta la barrera como "inactiva" sin contar cortes, para que el
 * resto del firmware, la Lambda y la skill ya reciban los atributos nuevos con valores
 * válidos. Rubén reemplaza update() con la lectura de la LDR (ver BeamSensor.h).
 */
#include "sensors/BeamSensor.h"

#include <Arduino.h>

#include "actuators/LaserEmitter.h"

BeamSensor::BeamSensor(uint8_t pin, const LaserEmitter &laser, unsigned long debounceMs,
                       unsigned long settleMs)
    : pin_(pin), laser_(laser), debounceMs_(debounceMs), settleMs_(settleMs) {}

void BeamSensor::begin() {
  // GPIO 34 es solo de entrada y no tiene pull-up interno: el módulo LDR trae el suyo.
  pinMode(pin_, INPUT);
  state_ = BEAM_IDLE;
  cutStarted_ = false;
  cuts_ = 0;
  lastCutEpoch_ = 0;
}

bool BeamSensor::update(unsigned long) {
  cutStarted_ = false;
  return false;
}

void BeamSensor::report(JsonObject reported) const {
  reported[KEY_BEAM] = state_;
  reported[KEY_CUTS] = cuts_;
  reported[KEY_LAST_CUT] = lastCutEpoch_;
}
