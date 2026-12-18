#pragma once
#include <Arduino.h>
constexpr int WIFI_OFF=0, WIFI_STA=1, WL_CONNECTED=3, WL_DISCONNECTED=6;
struct WiFiMock {
  bool online=true, autoReconnect=true, modeAllowed=true;
  int currentMode=WIFI_STA, modeCalls=0, beginCalls=0, reconnectCalls=0;
  int status() const { return online ? WL_CONNECTED : WL_DISCONNECTED; }
  bool mode(int requested) {
    ++modeCalls;
    if (!modeAllowed) return false;
    currentMode=requested;
    if (requested==WIFI_OFF) online=false;
    return true;
  }
  bool setAutoReconnect(bool enabled) { autoReconnect=enabled; return true; }
  int begin() { ++beginCalls; online=false; return status(); }
  bool reconnect() { ++reconnectCalls; return true; }
  String SSID() const { return String("red-prueba"); }
  struct Address { String toString() const { return String("192.0.2.1"); } };
  Address localIP() const { return {}; }
  int RSSI() const { return -55; }
};
extern WiFiMock WiFi;
