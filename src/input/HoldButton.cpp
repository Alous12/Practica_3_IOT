/**
 * Implementación del pulsador de reapertura del portal (RF16).
 * Capa: hardware (Alejandro).
 *
 * Las comparaciones de tiempo son restas sin signo (ahora - inicio): siguen funcionando
 * cuando millis() se desborda a los ~49 días.
 */
#include "input/HoldButton.h"

#include <Arduino.h>

HoldButton::HoldButton(uint8_t pin, unsigned long holdMs) : pin_(pin), holdMs_(holdMs) {}

void HoldButton::begin() {
  // INPUT_PULLUP existe en el ESP32; la alternativa INPUT solo se usa en las pruebas en la PC.
#ifdef INPUT_PULLUP
  pinMode(pin_, INPUT_PULLUP);
#else
  pinMode(pin_, INPUT);
#endif
  down_ = false;
  fired_ = false;
}

bool HoldButton::pressed() const { return digitalRead(pin_) == LOW; }

bool HoldButton::update(unsigned long nowMs) {
  if (!pressed()) {
    down_ = false;
    fired_ = false;  // soltarlo rearma el pulsador
    return false;
  }
  if (!down_) {
    down_ = true;
    downSinceMs_ = nowMs;
  }
  if (fired_ || nowMs - downSinceMs_ < holdMs_) {
    return false;
  }
  fired_ = true;
  return true;
}
