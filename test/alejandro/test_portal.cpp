/**
 * Prueba host (g++) del pulsador de reapertura del portal cautivo (RF16).
 * HoldButton es lógica pura: se activa una sola vez al mantenerlo PORTAL_HOLD_MS, ignora
 * toques cortos y rebotes, y se rearma al soltarlo. El pulsador va a GND: apretado = LOW.
 * WifiPortal (WiFiManager) no se prueba aquí: necesita el ESP32; ver las pruebas físicas.
 */
#include <cassert>
#include <climits>
#include <iostream>

#include "Arduino.h"
#include "config.h"
#include "input/HoldButton.h"

unsigned long fakeMillis = 0;
int fakeLevel = HIGH;  // suelto (pull-up)
SerialMock Serial;

namespace {

constexpr int PRESSED = LOW;
constexpr int RELEASED = HIGH;

bool step(HoldButton &button, unsigned long now, int level) {
  fakeLevel = level;
  return button.update(now);
}

void testHold() {
  HoldButton button(PORTAL_BUTTON_PIN, PORTAL_HOLD_MS);
  button.begin();
  assert(!button.pressed());
  assert(!step(button, 0, RELEASED));

  // Mantenido: se activa exactamente al cumplir PORTAL_HOLD_MS, una sola vez.
  assert(!step(button, 1000, PRESSED) && button.pressed());
  assert(!step(button, 1000 + PORTAL_HOLD_MS - 1, PRESSED));
  assert(step(button, 1000 + PORTAL_HOLD_MS, PRESSED));
  assert(!step(button, 1000 + PORTAL_HOLD_MS + 5000, PRESSED));  // sigue apretado: no repite

  // Soltarlo rearma; un toque corto no activa.
  assert(!step(button, 20000, RELEASED));
  assert(!step(button, 20010, PRESSED));
  assert(!step(button, 20500, RELEASED));
  // Un rebote (suelto un instante) reinicia la cuenta.
  assert(!step(button, 21000, PRESSED));
  assert(!step(button, 21000 + PORTAL_HOLD_MS - 10, PRESSED));
  assert(!step(button, 21000 + PORTAL_HOLD_MS - 5, RELEASED));
  assert(!step(button, 21000 + PORTAL_HOLD_MS, PRESSED));
  assert(!step(button, 21000 + 2 * PORTAL_HOLD_MS - 1, PRESSED));
  assert(step(button, 21000 + 2 * PORTAL_HOLD_MS, PRESSED));
  std::cout << "OK: pulsador mantenido, toque corto y rebote" << std::endl;
}

void testOverflow() {
  // La cuenta sigue bien cuando millis() se desborda (~49 días).
  HoldButton button(PORTAL_BUTTON_PIN, PORTAL_HOLD_MS);
  button.begin();
  const unsigned long start = ULONG_MAX - 1000;
  assert(!step(button, start, PRESSED));
  assert(!step(button, start + PORTAL_HOLD_MS - 1, PRESSED));  // ya desbordó
  assert(step(button, start + PORTAL_HOLD_MS, PRESSED));
  std::cout << "OK: desborde de millis()" << std::endl;
}

void testBootLoop() {
  // Mismo bucle que portalRequestedAtBoot() en main.cpp, con un reloj simulado.
  HoldButton button(PORTAL_BUTTON_PIN, PORTAL_HOLD_MS);
  auto requested = [&](unsigned long releaseAtMs) {
    button.begin();
    fakeMillis = 0;
    while (true) {
      fakeLevel = fakeMillis < releaseAtMs ? PRESSED : RELEASED;
      if (!button.pressed()) return false;
      if (button.update(millis())) return true;
      fakeMillis += 10;  // delay(10)
    }
  };
  assert(!requested(0));                    // arranque normal: no espera nada
  assert(!requested(PORTAL_HOLD_MS / 2));   // lo soltó antes: arranque normal
  assert(requested(PORTAL_HOLD_MS + 1000)); // mantenido: abre el portal
  std::cout << "OK: decisión al encender" << std::endl;
}

}  // namespace

int main() {
  testHold();
  testOverflow();
  testBootLoop();
  std::cout << "OK: pulsador del portal cautivo (Alejandro)" << std::endl;
  return 0;
}
