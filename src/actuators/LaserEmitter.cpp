/**
 * Implementación del emisor láser KY-008 (RF3, RF22).
 * Capa: hardware (Alejandro).
 *
 * Solo acepta "encendido" / "apagado" exactamente como en config.h (sin tildes ni
 * mayúsculas), igual que la Lambda de almacenamiento.
 */
#include "actuators/LaserEmitter.h"

#include <Arduino.h>

#include <cstring>

LaserEmitter::LaserEmitter(uint8_t pin, bool defaultOn) : pin_(pin), defaultOn_(defaultOn) {}

const char *LaserEmitter::key() const { return KEY_LASER; }

void LaserEmitter::begin() {
  pinMode(pin_, OUTPUT);
  on_ = false;
  write(false);
  if (defaultOn_) {
    turnOn();  // fija onSinceMs_ para que BeamSensor espere BEAM_SETTLE_MS
  }
}

void LaserEmitter::loop(unsigned long) {
  // Sin tareas periódicas: el láser es un nivel fijo en el pin.
}

bool LaserEmitter::applyDesired(JsonVariantConst value) {
  const char *text = value.is<const char *>() ? value.as<const char *>() : nullptr;
  if (text == nullptr) {
    Serial.println("[Laser] Valor deseado inválido (se espera texto)");
    return false;
  }
  if (strcmp(text, LASER_ON) == 0) {
    turnOn();
  } else if (strcmp(text, LASER_OFF) == 0) {
    turnOff();
  } else {
    Serial.printf("[Laser] Valor deseado desconocido: %s\n", text);
    return false;
  }
  return true;  // válido: SmartObject confirma el estado en reported
}

void LaserEmitter::report(JsonObject reported) const {
  reported[KEY_LASER] = on_ ? LASER_ON : LASER_OFF;
}

bool LaserEmitter::turnOn() {
  if (on_) return false;  // ya encendido: no reiniciar la espera de la LDR
  on_ = true;
  onSinceMs_ = millis();
  write(true);
  Serial.println("[Laser] Encendido");
  return true;
}

bool LaserEmitter::turnOff() {
  if (!on_) return false;
  on_ = false;
  write(false);
  Serial.println("[Laser] Apagado");
  return true;
}

void LaserEmitter::write(bool on) { digitalWrite(pin_, on ? HIGH : LOW); }
