#pragma once

#include "config.h"
#include "core/Sensor.h"

class LaserEmitter;

/**
 * Receptor de la barrera láser: módulo LDR con comparador LM393 (salida DO digital).
 *
 * Capa: hardware (Rubén). Requerimientos: RF1 captura; RF2 reporte; RF20 contar cada corte.
 *
 * Reporta en state.reported:
 *  - barrera:      "libre" | "cortada" | "inactiva" (inactiva = láser apagado).
 *  - cortes:       pasos libre -> cortada desde begin().
 *  - ultimo_corte: hora UTC (epoch, s) del último corte; 0 si aún no hay hora NTP.
 *
 * Contrato acordado (guía del láser, Parte 4):
 *  - update(): si el láser está apagado -> inactiva; si se encendió hace menos de settleMs
 *    -> no leer; si no, leer DO con filtro de debounceMs: DO == BEAM_RECEIVED_LEVEL ->
 *    libre, si no -> cortada. Solo el paso libre -> cortada cuenta (cortes + 1,
 *    ultimo_corte, cutStarted() = true durante un ciclo). Devuelve true si cambia barrera.
 *  - LaserTripRule usa cutStarted() en el mismo ciclo (las reglas se evalúan después de
 *    leer los sensores).
 *
 * Todas las comparaciones de tiempo son restas sin signo (ahora - inicio), que siguen
 * funcionando cuando millis() se desborda a los ~49 días.
 */
class BeamSensor : public Sensor {
 public:
  /**
   * @param pin        GPIO conectado a DO del módulo LDR (solo entrada).
   * @param laser      Emisor de la barrera: su estado decide si se lee la LDR.
   * @param debounceMs Tiempo que un nivel debe mantenerse estable para aceptarse.
   * @param settleMs   Espera tras encender el láser antes de leer la LDR.
   */
  BeamSensor(uint8_t pin, const LaserEmitter &laser,
             unsigned long debounceMs = BEAM_DEBOUNCE_MS,
             unsigned long settleMs = BEAM_SETTLE_MS);

  void begin() override;
  bool update(unsigned long nowMs) override;
  void report(JsonObject reported) const override;

  /** Corte aceptado en el último update(); false al siguiente ciclo. */
  bool cutStarted() const { return cutStarted_; }
  /** Cortes desde begin(). */
  uint32_t cuts() const { return cuts_; }

 private:
  uint8_t pin_;
  const LaserEmitter &laser_;
  unsigned long debounceMs_;
  unsigned long settleMs_;
  const char *state_ = BEAM_IDLE;  // apunta a BEAM_CLEAR / BEAM_CUT / BEAM_IDLE
  bool cutStarted_ = false;
  uint32_t cuts_ = 0;
  uint32_t lastCutEpoch_ = 0;
  bool rawValid_ = false;         // false hasta la primera lectura con el láser estable
  bool rawReceived_ = false;      // última lectura cruda: true = la LDR recibe el haz
  unsigned long rawSinceMs_ = 0;  // desde cuándo la lectura cruda no cambia
};
