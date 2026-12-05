#pragma once

#include "core/ControlRule.h"

class BeamSensor;
class OperatingMode;
class DoorLock;
class Buzzer;

/**
 * Regla del Edge de la barrera láser (RF21).
 *
 * Capa: lógica local (Luciana).
 *
 * Contrato acordado (guía del láser, Parte 4):
 *  - evaluate(): si beam.cutStarted() y reported.modo es "automatico" o "bloqueo" ->
 *    mode.lockdown(), door.close() y, si el buzzer está apagado, buzzer.turnOn().
 *    Devuelve true si cualquiera cambió (sin cortocircuito: llamar a los tres).
 *    En "manual" el corte solo se cuenta (lo hace BeamSensor).
 *  - clearDesired(): modo, puerta, alarma y origen en null, para que una orden anterior
 *    del Shadow no deshaga el bloqueo.
 *  - Se registra antes de AlarmRule (main.cpp).
 *
 * Implementada por Luciana. Solo consume el flanco validado por BeamSensor;
 * la lectura y el filtrado fisico del receptor pertenecen al sensor.
 */
class LaserTripRule : public ControlRule {
 public:
  LaserTripRule(const BeamSensor &beam, OperatingMode &mode, DoorLock &door, Buzzer &buzzer)
      : beam_(beam), mode_(mode), door_(door), buzzer_(buzzer) {}

  bool evaluate(JsonObjectConst reported) override;
  void clearDesired(JsonObject desired) const override;

 private:
  const BeamSensor &beam_;
  OperatingMode &mode_;
  DoorLock &door_;
  Buzzer &buzzer_;
};
