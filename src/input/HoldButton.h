#pragma once

#include <stdint.h>

/**
 * Pulsador que se activa al mantenerlo apretado un tiempo (RF16: reabrir el portal).
 *
 * Capa: hardware (Alejandro). El pulsador va del GPIO a GND y usa el pull-up interno,
 * así que apretado se lee LOW. Un rebote o un toque corto no cuenta: la pulsación debe
 * mantenerse sin soltar durante holdMs.
 *
 * No depende de la red: es lógica pura sobre digitalRead() y el tiempo que recibe, por
 * eso se prueba en la PC (test/alejandro/test_portal.cpp).
 */
class HoldButton {
 public:
  /**
   * @param pin    GPIO del pulsador (a GND; se configura con pull-up interno).
   * @param holdMs Tiempo que debe mantenerse apretado para activarse.
   */
  HoldButton(uint8_t pin, unsigned long holdMs);

  void begin();

  /** Lectura instantánea: true mientras está apretado. */
  bool pressed() const;

  /**
   * Llamar en cada ciclo. Devuelve true una sola vez por pulsación, en el ciclo en que
   * se cumple holdMs sin soltar. Para volver a activarse hay que soltarlo.
   */
  bool update(unsigned long nowMs);

 private:
  uint8_t pin_;
  unsigned long holdMs_;
  bool down_ = false;            // apretado en el ciclo anterior
  bool fired_ = false;           // ya se activó en esta pulsación
  unsigned long downSinceMs_ = 0;
};
