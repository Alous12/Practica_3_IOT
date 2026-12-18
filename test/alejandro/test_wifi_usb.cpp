#include <cassert>
#include <iostream>
#include "Arduino.h"
#include "WiFi.h"
#include "net/WifiPortal.h"
unsigned long fakeMillis=1000;
int fakeLevel=0;
SerialMock Serial;
WiFiMock WiFi;

int main() {
  WifiPortal wifi("123456","password",5000,2);
  wifi.begin(false);
  assert(wifi.ensure(fakeMillis) && wifi.justConnected());
  assert(wifi.pauseForTest() && wifi.pausedForTest());
  assert(WiFi.currentMode==WIFI_OFF && !WiFi.autoReconnect);
  int processCalls=WiFiManager::processCalls, modes=WiFi.modeCalls;
  fakeMillis=30000;
  assert(!wifi.ensure(fakeMillis) && !wifi.justConnected());
  assert(WiFiManager::processCalls==processCalls && WiFi.reconnectCalls==0);
  assert(wifi.pauseForTest() && WiFi.modeCalls==modes); // pausa idempotente

  WiFi.modeAllowed=false;
  assert(!wifi.resumeAfterTest() && wifi.pausedForTest());
  assert(WiFi.beginCalls==0);
  WiFi.modeAllowed=true;
  assert(wifi.resumeAfterTest() && !wifi.pausedForTest());
  assert(WiFi.currentMode==WIFI_STA && WiFi.autoReconnect && WiFi.beginCalls==1);
  assert(!wifi.ensure(fakeMillis)); // solicitar no equivale a estar conectado
  WiFi.online=true;
  assert(wifi.ensure(++fakeMillis) && wifi.justConnected());
  assert(wifi.ensure(++fakeMillis) && !wifi.justConnected());
  assert(!wifi.resumeAfterTest() && WiFi.beginCalls==1);

  WiFiManager::portalActive=true;
  modes=WiFi.modeCalls;
  assert(!wifi.pauseForTest() && !wifi.pausedForTest() && WiFi.modeCalls==modes);
  WiFiManager::portalActive=false;
  WiFi.modeAllowed=false;
  assert(!wifi.pauseForTest() && !wifi.pausedForTest() && WiFi.autoReconnect);
  std::cout << "OK: pausa sin reconexion automatica, restauracion, fallos y portal protegido.\n";
}
