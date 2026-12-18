/**
 * Implementación de la conexión WiFi con portal cautivo (RF16).
 * Capa: comunicación (Alejandro).
 *
 * Los mensajes "[Portal]" y "[WiFi]" del monitor serie (con el filtro "time" de
 * platformio.ini) son la evidencia de las pruebas del portal: tiempo desde que se abre
 * hasta que el objeto queda conectado, credenciales incorrectas y red no disponible.
 */
#include "net/WifiPortal.h"

#include <WiFi.h>

#include <vector>

#include "config.h"

WifiPortal::WifiPortal(const char *linkCode, const char *apPassword, unsigned long retryMs,
                       uint8_t ledPin)
    : apName_(String(PORTAL_AP_PREFIX) + linkCode),
      codeHtml_(String("<p>C&oacute;digo de vinculaci&oacute;n para Alexa: <b>") + linkCode +
                "</b></p>"),
      apPassword_(apPassword),
      retryMs_(retryMs),
      ledPin_(ledPin),
      codeInfo_(codeHtml_.c_str()) {}

void WifiPortal::begin(bool forcePortal) {
  pinMode(ledPin_, OUTPUT);
  digitalWrite(ledPin_, LOW);
  WiFi.mode(WIFI_STA);

  wm_.setDebugOutput(true);
  wm_.setTitle("Vigilante Inteligente");
  // Solo elegir la red e información: sin actualización OTA ni borrado desde el portal.
  std::vector<const char *> menu = {"wifi", "info", "exit"};
  wm_.setMenu(menu);
  wm_.addParameter(&codeInfo_);  // solo lectura: el código no se edita
  wm_.setConfigPortalBlocking(false);
  wm_.setConnectTimeout(PORTAL_CONNECT_TIMEOUT_S);
  wm_.setWiFiAutoReconnect(true);
  wm_.setSaveConfigCallback([]() { Serial.println("[Portal] Red guardada en la NVS"); });

  const bool saved = wm_.getWiFiIsSaved();
  // Sin red guardada el portal no se cierra solo: sería la única forma de configurarlo.
  wm_.setConfigPortalTimeout(saved ? PORTAL_TIMEOUT_S : 0);

  if (forcePortal) {
    openPortal("pulsador mantenido al encender");
    return;
  }
  if (!saved) {
    Serial.println("[Portal] No hay red guardada");
  } else {
    Serial.printf("[WiFi] Conectando a la red guardada \"%s\" (hasta %d s)...\n",
                  WiFi.SSID().c_str(), PORTAL_CONNECT_TIMEOUT_S);
  }
  // No bloqueante: si conecta devuelve true; si no, deja el portal abierto y vuelve.
  if (!wm_.autoConnect(apName_.c_str(), apPassword_)) {
    Serial.printf("[Portal] Abierto (%s): conectarse a la red \"%s\" y abrir 192.168.4.1\n",
                  saved ? "la red guardada no responde" : "sin red guardada", apName_.c_str());
  }
}

bool WifiPortal::ensure(unsigned long nowMs) {
  if (pausedForTest_) {
    justConnected_ = false;
    updateLed(nowMs, false);
    return false;  // no procesar el portal ni reintentar mientras la radio esta apagada
  }
  wm_.process();  // atiende el portal si está abierto; no bloquea

  const bool connected = WiFi.status() == WL_CONNECTED;
  justConnected_ = connected && !wasConnected_;
  if (justConnected_) {
    Serial.printf("[WiFi] Conectado a \"%s\", IP %s, RSSI %d dBm\n", WiFi.SSID().c_str(),
                  WiFi.localIP().toString().c_str(), WiFi.RSSI());
  } else if (!connected && wasConnected_) {
    Serial.println("[WiFi] Conexión perdida");
  }
  wasConnected_ = connected;

  // Con el portal cerrado y una red guardada, reintentar como antes (reconexión).
  if (!connected && nowMs - lastAttemptMs_ >= retryMs_ && !wm_.getConfigPortalActive() &&
      wm_.getWiFiIsSaved()) {
    lastAttemptMs_ = nowMs;
    Serial.println("[WiFi] Reintentando la red guardada...");
    WiFi.reconnect();
  }

  updateLed(nowMs, connected);
  return connected;
}

bool WifiPortal::pauseForTest() {
  if (pausedForTest_) return true;
  if (wm_.getConfigPortalActive()) {
    Serial.println("[USB] WiFi: termina primero la configuracion del portal.");
    return false;
  }
  WiFi.setAutoReconnect(false);
  if (!WiFi.mode(WIFI_OFF)) {
    WiFi.setAutoReconnect(true);
    Serial.println("[USB] WiFi: no se pudo apagar la radio.");
    return false;
  }
  pausedForTest_ = true;
  wasConnected_ = false;
  justConnected_ = false;
  Serial.println("[WiFi] Desconectada por USB: radio apagada; NVS conservada.");
  return true;
}

bool WifiPortal::resumeAfterTest() {
  if (!pausedForTest_) {
    Serial.println("[USB] WiFi: no hay una pausa USB activa.");
    return false;
  }
  if (!WiFi.mode(WIFI_STA)) {
    Serial.println("[USB] WiFi: no se pudo reactivar la radio; sigue en pausa.");
    return false;
  }
  pausedForTest_ = false;
  wasConnected_ = false;
  justConnected_ = false;
  WiFi.setAutoReconnect(true);
  lastAttemptMs_ = millis();
  WiFi.begin();  // sin argumentos: usa las credenciales guardadas, no las sobrescribe
  Serial.println("[WiFi] Reanudada por USB: conectando a la red guardada.");
  return true;
}

void WifiPortal::openPortal(const char *reason) {
  Serial.printf("[Portal] Abierto (%s): conectarse a la red \"%s\" y abrir 192.168.4.1\n",
                reason, apName_.c_str());
  wm_.startConfigPortal(apName_.c_str(), apPassword_);
}

void WifiPortal::updateLed(unsigned long nowMs, bool connected) {
  bool on = true;  // conectado: fijo
  if (wm_.getConfigPortalActive()) {
    on = (nowMs / STATUS_LED_PORTAL_MS) % 2 == 0;
  } else if (!connected) {
    on = (nowMs / STATUS_LED_OFFLINE_MS) % 2 == 0;
  }
  if (on != ledOn_) {
    ledOn_ = on;
    digitalWrite(ledPin_, on ? HIGH : LOW);
  }
}
