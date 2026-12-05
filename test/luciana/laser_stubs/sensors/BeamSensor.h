#pragma once
#include "config.h"
#include "core/Sensor.h"

/** Doble del contrato de Ruben: entrega flancos ya validados, sin simular la LDR. */
class BeamSensor : public Sensor {
 public:
  bool armed = true, nextCut = false;
  void begin() override { started_ = false; cuts_ = 0; }
  bool update(unsigned long) override {
    started_ = armed && nextCut;
    nextCut = false;
    if (started_) ++cuts_;
    return started_;
  }
  bool cutStarted() const { return started_; }
  void report(JsonObject state) const override {
    state[KEY_BEAM] = !armed ? BEAM_IDLE : (started_ ? BEAM_CUT : BEAM_CLEAR);
    state[KEY_CUTS] = cuts_;
    state[KEY_LAST_CUT] = 0;
  }
 private:
  bool started_ = false;
  unsigned cuts_ = 0;
};
