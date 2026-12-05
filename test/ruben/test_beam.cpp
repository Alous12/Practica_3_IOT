/**
 * Prueba host (g++) del receptor de la barrera láser (Rubén): BeamSensor con el
 * LaserEmitter real y los stubs de test/luciana/stubs.
 *  - Espera de BEAM_SETTLE_MS (200 ms) después de encender el láser.
 *  - Filtro de BEAM_DEBOUNCE_MS (30 ms): un pulso más corto no es un corte.
 *  - Solo libre -> cortada cuenta; cutStarted() dura un ciclo.
 *  - Con el láser apagado la barrera queda inactiva y no cuenta nada.
 *  - Armar con el haz tapado se reporta como cortada, pero no cuenta.
 *  - ultimo_corte = 0 mientras no hay hora NTP válida.
 *  - Desborde de millis() a los ~49 días.
 * No usa ESP32 ni AWS. Ver test/ruben/README.md.
 */
#include <cassert>
#include <climits>
#include <cstring>
#include <ctime>
#include <iostream>
#include <string>

#include "Arduino.h"
#include "config.h"
#include "actuators/LaserEmitter.h"
#include "sensors/BeamSensor.h"

unsigned long fakeMillis = 0;
int fakeLevel = 0;  // nivel de DO: LOW (0) = la LDR recibe el haz, HIGH (1) = haz cortado
SerialMock Serial;

// Hora del sistema simulada: 0 = NTP todavía sin sincronizar.
time_t fakeEpoch = 0;
extern "C" time_t time(time_t *out) {
  if (out) *out = fakeEpoch;
  return fakeEpoch;
}

namespace {

constexpr int RECEIVED = BEAM_RECEIVED_LEVEL;
constexpr int BLOCKED = BEAM_RECEIVED_LEVEL == LOW ? HIGH : LOW;
constexpr time_t EPOCH_2026 = 1796083200;  // 1 dic 2026 00:00 UTC

struct Report {
  std::string beam;
  unsigned cuts;
  uint32_t lastCut;
};

Report read(const BeamSensor &beam) {
  JsonDocument doc;
  beam.report(doc.to<JsonObject>());
  return {doc[KEY_BEAM].as<const char *>(), doc[KEY_CUTS].as<unsigned>(),
          doc[KEY_LAST_CUT].as<uint32_t>()};
}

bool is(const BeamSensor &beam, const char *state) { return read(beam).beam == state; }

/** Enciende el láser en `atMs` y deja la barrera libre (pasada la espera y el filtro). */
void armClear(LaserEmitter &laser, BeamSensor &beam, unsigned long atMs) {
  fakeMillis = atMs;
  laser.turnOn();
  fakeLevel = RECEIVED;
  assert(!beam.update(atMs + BEAM_SETTLE_MS - 1));
  assert(!beam.update(atMs + BEAM_SETTLE_MS));  // primera lectura: empieza el filtro
  assert(beam.update(atMs + BEAM_SETTLE_MS + BEAM_DEBOUNCE_MS));
  assert(is(beam, BEAM_CLEAR));
}

void testSettleAndDebounce() {
  fakeMillis = 1000;
  fakeLevel = RECEIVED;
  fakeEpoch = EPOCH_2026;
  LaserEmitter laser(LASER_PIN);  // LASER_DEFAULT_ON = 1: se enciende en begin()
  BeamSensor beam(BEAM_PIN, laser);
  laser.begin();
  beam.begin();
  assert(laser.isOn() && laser.onSinceMs() == 1000);
  assert(is(beam, BEAM_IDLE));

  // Durante los 200 ms de espera no se lee la LDR, aunque el haz esté tapado.
  fakeLevel = BLOCKED;
  assert(!beam.update(1000));
  assert(!beam.update(1199));
  assert(is(beam, BEAM_IDLE) && read(beam).cuts == 0);

  // Pasada la espera: el haz llega y se acepta solo tras 30 ms estables.
  fakeLevel = RECEIVED;
  assert(!beam.update(1200));
  assert(!beam.update(1229));
  assert(beam.update(1230));
  assert(is(beam, BEAM_CLEAR) && read(beam).cuts == 0);
  assert(!beam.update(1300));  // sin cambios: no se vuelve a reportar

  // Pulso de 29 ms (un insecto, un reflejo): no es corte.
  fakeLevel = BLOCKED;
  assert(!beam.update(2000));
  assert(!beam.update(2029));
  fakeLevel = RECEIVED;
  assert(!beam.update(2030));
  assert(!beam.update(2100));
  assert(is(beam, BEAM_CLEAR) && read(beam).cuts == 0 && !beam.cutStarted());

  // Corte real (30 ms estable): cuenta, sella la hora y cutStarted() dura un ciclo.
  fakeLevel = BLOCKED;
  assert(!beam.update(3000));
  assert(!beam.update(3029) && !beam.cutStarted());
  assert(beam.update(3030));
  assert(beam.cutStarted() && beam.cuts() == 1);
  Report r = read(beam);
  assert(r.beam == BEAM_CUT && r.cuts == 1 && r.lastCut == EPOCH_2026);
  assert(!beam.update(3040) && !beam.cutStarted());  // el siguiente ciclo ya no
  assert(!beam.update(5000) && beam.cuts() == 1);   // seguir tapado no suma cortes

  // Vuelve a libre (no es corte) y un segundo corte suma 1.
  fakeLevel = RECEIVED;
  assert(!beam.update(6000));
  assert(beam.update(6030) && is(beam, BEAM_CLEAR) && !beam.cutStarted());
  fakeEpoch = EPOCH_2026 + 60;
  fakeLevel = BLOCKED;
  assert(!beam.update(7000));
  assert(beam.update(7030) && beam.cutStarted());
  r = read(beam);
  assert(r.cuts == 2 && r.lastCut == EPOCH_2026 + 60);
  std::cout << "OK: espera de 200 ms, filtro de 30 ms y conteo de cortes" << std::endl;
}

void testLaserOff() {
  fakeEpoch = EPOCH_2026;
  fakeMillis = 0;
  LaserEmitter laser(LASER_PIN);
  BeamSensor beam(BEAM_PIN, laser);
  laser.begin();
  beam.begin();
  armClear(laser, beam, 0);

  // Apagar el láser: la barrera pasa a inactiva una sola vez.
  fakeMillis = 1000;
  laser.turnOff();
  fakeLevel = BLOCKED;  // sin láser la LDR no recibe nada
  assert(beam.update(1000) && is(beam, BEAM_IDLE));
  assert(!beam.update(1100));
  // Aunque DO cambie durante minutos, con el láser apagado no hay cortes.
  for (unsigned long t = 1200; t < 60000; t += 500) {
    fakeLevel = (t / 500) % 2 ? BLOCKED : RECEIVED;
    assert(!beam.update(t) && !beam.cutStarted());
  }
  assert(read(beam).cuts == 0 && is(beam, BEAM_IDLE));

  // Lo que se leyó antes de apagar no cuenta en el filtro al volver a encender.
  armClear(laser, beam, 70000);
  assert(read(beam).cuts == 0);
  std::cout << "OK: láser apagado = barrera inactiva, sin cortes" << std::endl;
}

void testArmBlocked() {
  fakeEpoch = EPOCH_2026;
  fakeMillis = 0;
  LaserEmitter laser(LASER_PIN, false);
  BeamSensor beam(BEAM_PIN, laser);
  laser.begin();
  beam.begin();
  assert(!laser.isOn() && !beam.update(0) && is(beam, BEAM_IDLE));

  // Se enciende el láser con la mano (o la pieza mal puesta) tapando el haz.
  fakeMillis = 500;
  laser.turnOn();
  fakeLevel = BLOCKED;
  assert(!beam.update(700));
  assert(beam.update(730));
  assert(is(beam, BEAM_CUT) && !beam.cutStarted() && read(beam).cuts == 0);
  assert(read(beam).lastCut == 0);

  // Al despejar queda libre; el siguiente corte sí cuenta.
  fakeLevel = RECEIVED;
  assert(!beam.update(1000));
  assert(beam.update(1030) && is(beam, BEAM_CLEAR));
  fakeLevel = BLOCKED;
  assert(!beam.update(2000));
  assert(beam.update(2030) && beam.cutStarted() && read(beam).cuts == 1);
  std::cout << "OK: armar con el haz tapado no cuenta como corte" << std::endl;
}

void testWithoutTime() {
  fakeMillis = 0;
  LaserEmitter laser(LASER_PIN);
  BeamSensor beam(BEAM_PIN, laser);
  laser.begin();
  beam.begin();
  armClear(laser, beam, 0);

  // NTP sin sincronizar (time() = 0): el corte cuenta, pero ultimo_corte = 0.
  fakeEpoch = 0;
  fakeLevel = BLOCKED;
  assert(!beam.update(1000));
  assert(beam.update(1030));
  Report r = read(beam);
  assert(r.cuts == 1 && r.lastCut == 0);

  // Hora del reloj interno sin NTP (antes de 2024): también se trata como "sin hora".
  fakeEpoch = 1704067199;
  fakeLevel = RECEIVED;
  beam.update(2000);
  beam.update(2030);
  fakeLevel = BLOCKED;
  beam.update(3000);
  assert(beam.update(3030));
  r = read(beam);
  assert(r.cuts == 2 && r.lastCut == 0);

  // En cuanto hay hora válida se sella.
  fakeEpoch = 1704067200;
  fakeLevel = RECEIVED;
  beam.update(4000);
  beam.update(4030);
  fakeLevel = BLOCKED;
  beam.update(5000);
  assert(beam.update(5030));
  assert(read(beam).lastCut == 1704067200);
  std::cout << "OK: ultimo_corte = 0 sin hora NTP" << std::endl;
}

void testMillisOverflow() {
  fakeEpoch = EPOCH_2026;
  const unsigned long start = ULONG_MAX - 100;  // el láser se enciende justo antes del desborde
  fakeMillis = start;
  LaserEmitter laser(LASER_PIN);
  BeamSensor beam(BEAM_PIN, laser);
  laser.begin();
  beam.begin();
  fakeLevel = RECEIVED;
  assert(!beam.update(start + 150));                     // ya desbordó y sigue esperando
  assert(!beam.update(start + BEAM_SETTLE_MS));
  assert(beam.update(start + BEAM_SETTLE_MS + BEAM_DEBOUNCE_MS));
  assert(is(beam, BEAM_CLEAR));

  // Corte que empieza antes del desborde de un ciclo y se confirma después.
  const unsigned long cutAt = start + BEAM_SETTLE_MS + 50;
  fakeLevel = BLOCKED;
  assert(!beam.update(cutAt));
  assert(!beam.update(cutAt + BEAM_DEBOUNCE_MS - 1));
  assert(beam.update(cutAt + BEAM_DEBOUNCE_MS) && read(beam).cuts == 1);
  std::cout << "OK: desborde de millis()" << std::endl;
}

void testBeginResets() {
  fakeEpoch = EPOCH_2026;
  fakeMillis = 0;
  LaserEmitter laser(LASER_PIN);
  BeamSensor beam(BEAM_PIN, laser);
  laser.begin();
  beam.begin();
  armClear(laser, beam, 0);
  fakeLevel = BLOCKED;
  beam.update(1000);
  assert(beam.update(1030) && beam.cuts() == 1);

  // Reinicio del ESP32: el contador vuelve a 0 ("cortes desde el encendido").
  beam.begin();
  Report r = read(beam);
  assert(r.beam == BEAM_IDLE && r.cuts == 0 && r.lastCut == 0 && !beam.cutStarted());

  // report() escribe siempre las tres claves del Shadow.
  JsonDocument doc;
  beam.report(doc.to<JsonObject>());
  assert(doc[KEY_BEAM].is<const char *>());
  assert(doc[KEY_CUTS].is<unsigned>() && doc[KEY_LAST_CUT].is<uint32_t>());
  assert(doc.as<JsonObjectConst>().size() == 3);
  std::cout << "OK: begin() reinicia y report() escribe barrera, cortes y ultimo_corte" << std::endl;
}

}  // namespace

int main() {
  testSettleAndDebounce();
  testLaserOff();
  testArmBlocked();
  testWithoutTime();
  testMillisOverflow();
  testBeginResets();
  std::cout << "OK: receptor de la barrera láser (Rubén)" << std::endl;
  return 0;
}
