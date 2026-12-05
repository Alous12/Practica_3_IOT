#pragma once

#include "config.h"
#include "core/Actuator.h"

/**
 * Emisor de la barrera láser: módulo KY-008 (HW-493).
 *
 * Capa: hardware (Alejandro). Requerimientos: RF3 aplicar órdenes del Shadow; RF2 exponer
 * el estado; RF22 encender y apagar la barrera desde Alexa.
 *
 * Atributo del Shadow: "laser" = "encendido" | "apagado" (desired y reported).
 * Al encender el ESP32 queda encendido si LASER_DEFAULT_ON = 1 (la barrera protege desde el
 * inicio); si en el Shadow quedó desired.laser = "apagado", el delta del get/accepted lo
 * apaga al conectarse, como cualquier otro actuador.
 *
 * El módulo ya trae la resistencia del diodo: el pin S se maneja directo con el GPIO
 * (alto = encendido). Este actuador no decide cuándo hay un corte: eso lo hace BeamSensor,
 * que usa isOn() y onSinceMs() para no leer la LDR mientras el láser se estabiliza.
 */
class LaserEmitter : public Actuator {
 public:
  /**
   * @param pin       GPIO conectado a S del KY-008.
   * @param defaultOn Estado al llamar a begin() (por defecto LASER_DEFAULT_ON).
   */
  explicit LaserEmitter(uint8_t pin, bool defaultOn = LASER_DEFAULT_ON);

  const char *key() const override;
  void begin() override;
  void loop(unsigned long nowMs) override;
  bool applyDesired(JsonVariantConst value) override;
  void report(JsonObject reported) const override;

  /** Enciende el láser; true si cambió (estaba apagado). */
  bool turnOn();
  /** Apaga el láser; true si cambió (estaba encendido). */
  bool turnOff();
  bool isOn() const { return on_; }
  /** millis() del último encendido; solo tiene sentido si isOn(). */
  unsigned long onSinceMs() const { return onSinceMs_; }

 private:
  void write(bool on);

  uint8_t pin_;
  bool defaultOn_;
  bool on_ = false;
  unsigned long onSinceMs_ = 0;
};
