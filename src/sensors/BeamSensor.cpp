/**
 * Implementación del receptor de la barrera láser (RF1, RF20).
 * Capa: hardware (Rubén).
 *
 * Todas las comparaciones de tiempo son restas sin signo (ahora - inicio), que siguen
 * funcionando cuando millis() se desborda a los ~49 días.
 */
#include "sensors/BeamSensor.h"

#include <Arduino.h>
#include <cstring>
#include <time.h>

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
  rawValid_ = false;
  rawReceived_ = false;
  rawSinceMs_ = 0;
}

bool BeamSensor::update(unsigned long nowMs) {
  cutStarted_ = false;

  // 1. Láser apagado: la barrera no vigila. No se lee la LDR ni se cuentan cortes.
  if (!laser_.isOn()) {
    rawValid_ = false;  // al volver a encender, el filtro empieza de cero
    if (strcmp(state_, BEAM_IDLE) == 0) {
      return false;
    }
    state_ = BEAM_IDLE;
    Serial.println("[Barrera] Inactiva (láser apagado)");
    return true;
  }

  // 2. El láser se acaba de encender: la LDR y el comparador aún se están estabilizando.
  if (nowMs - laser_.onSinceMs() < settleMs_) {
    return false;
  }

  // 3. Filtro (debounce): un nivel nuevo se acepta solo si se mantuvo debounceMs_.
  const bool received = digitalRead(pin_) == BEAM_RECEIVED_LEVEL;
  if (!rawValid_ || received != rawReceived_) {
    rawValid_ = true;
    rawReceived_ = received;
    rawSinceMs_ = nowMs;
  }
  const char *next = received ? BEAM_CLEAR : BEAM_CUT;
  if (strcmp(next, state_) == 0 || nowMs - rawSinceMs_ < debounceMs_) {
    return false;
  }

  // 4. Solo el paso libre -> cortada es un corte. Armar la barrera con el haz ya tapado
  //    (inactiva -> cortada) se reporta, pero no cuenta.
  const bool wasClear = strcmp(state_, BEAM_CLEAR) == 0;
  state_ = next;
  if (received) {
    Serial.println("[Barrera] Libre");
  } else if (wasClear) {
    cutStarted_ = true;
    cuts_++;
    // Hora real si TimeSync (capa de red) ya sincronizó NTP; si no, 0 = sin hora.
    const time_t epoch = time(nullptr);
    lastCutEpoch_ = epoch >= 1704067200 ? static_cast<uint32_t>(epoch) : 0;
    Serial.printf("[Barrera] Corte detectado (#%u)\n", cuts_);
  } else {
    Serial.println("[Barrera] Cortada al armarse (no cuenta como corte)");
  }
  // 5. Cada cambio de "barrera" se reporta de inmediato.
  return true;
}

void BeamSensor::report(JsonObject reported) const {
  reported[KEY_BEAM] = state_;
  reported[KEY_CUTS] = cuts_;
  reported[KEY_LAST_CUT] = lastCutEpoch_;
}
