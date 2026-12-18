#pragma once

#include <Arduino.h>
#include <WiFiManager.h>

/**
 * Conexión WiFi parametrizable con portal cautivo (RF16), sobre la librería WiFiManager.
 *
 * Capa: comunicación (Alejandro). Reemplaza a WifiConnection, que tenía la red fija en
 * secrets.h. Ahora la red se elige desde el teléfono y queda guardada en la NVS del ESP32,
 * así que persiste entre reinicios y entre cargas del firmware.
 *
 * Al encender (begin):
 *  - con el pulsador mantenido PORTAL_HOLD_MS -> abre el portal aunque haya red guardada;
 *  - con red guardada -> intenta conectarse PORTAL_CONNECT_TIMEOUT_S; si no responde
 *    (contraseña cambiada, red apagada) abre el portal, que se cierra solo a los
 *    PORTAL_TIMEOUT_S y deja al ESP32 reintentando la red guardada;
 *  - sin red guardada -> abre el portal sin tiempo límite (no hay otra forma de configurarlo).
 *
 * El portal es NO bloqueante: ensure() lo atiende en cada loop(), así que las reglas del
 * Edge (barrera, cierre, alarma) siguen protegiendo la vitrina mientras está abierto.
 * Punto de acceso: "Vigilante-<código>" con contraseña (PORTAL_AP_PASSWORD de secrets.h);
 * el portal muestra el código de vinculación que el usuario le dice a Alexa (RF7).
 *
 * Una vez conectado, una caída de la red NO abre el portal: se reintenta la red guardada
 * cada retryMs (RNF de reconexión), igual que antes.
 *
 * LED de estado (ledPin): parpadeo rápido = portal abierto; parpadeo lento = sin red;
 * fijo = conectado.
 */
class WifiPortal {
 public:
  /**
   * @param linkCode   Código de vinculación (parte numérica del Thing); nombra el punto de acceso.
   * @param apPassword Contraseña del punto de acceso (8 caracteres o más).
   * @param retryMs    Separación entre reintentos de la red guardada.
   * @param ledPin     GPIO del LED de estado.
   */
  WifiPortal(const char *linkCode, const char *apPassword, unsigned long retryMs, uint8_t ledPin);

  /** Conecta con la red guardada o abre el portal. forcePortal = pulsador mantenido al encender. */
  void begin(bool forcePortal);

  /** Atiende el portal y la reconexión sin bloquear. Devuelve true si hay red. */
  bool ensure(unsigned long nowMs);

  /** Diagnostico USB: apaga solo la radio, sin borrar la NVS ni reiniciar el MCU.
   * Se rechaza durante la configuracion por portal. Las reglas Edge siguen activas.
   */
  bool pauseForTest();
  /** Solicita volver a la red guardada; justConnected confirma la conexion real. */
  bool resumeAfterTest();
  bool pausedForTest() const { return pausedForTest_; }

  /** true solo en la iteración en que la conexión se (re)establece. */
  bool justConnected() const { return justConnected_; }

  /** true mientras el portal cautivo está abierto. */
  bool portalActive() { return wm_.getConfigPortalActive(); }

 private:
  void openPortal(const char *reason);
  void updateLed(unsigned long nowMs, bool connected);

  // El orden importa: apName_ y codeHtml_ se construyen antes que codeInfo_, que guarda
  // un puntero a codeHtml_ (WiFiManager no copia el texto).
  String apName_;
  String codeHtml_;
  const char *apPassword_;
  unsigned long retryMs_;
  uint8_t ledPin_;
  WiFiManager wm_;
  WiFiManagerParameter codeInfo_;
  unsigned long lastAttemptMs_ = 0;
  bool wasConnected_ = false;
  bool justConnected_ = false;
  bool ledOn_ = false;
  bool pausedForTest_ = false;
};
