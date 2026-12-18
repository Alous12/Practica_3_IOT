#pragma once
#include <functional>
#include <vector>
#include "WiFi.h"
class WiFiManagerParameter {
 public: explicit WiFiManagerParameter(const char*) {}
};
class WiFiManager {
 public:
  inline static bool portalActive=false;
  inline static int processCalls=0;
  void setDebugOutput(bool) {}
  void setTitle(const char*) {}
  void setMenu(const std::vector<const char*>&) {}
  void addParameter(WiFiManagerParameter*) {}
  void setConfigPortalBlocking(bool) {}
  void setConnectTimeout(int) {}
  void setWiFiAutoReconnect(bool) {}
  void setSaveConfigCallback(std::function<void()>) {}
  bool getWiFiIsSaved() const { return true; }
  void setConfigPortalTimeout(int) {}
  bool autoConnect(const char*,const char*) { return WiFi.online; }
  bool getConfigPortalActive() const { return portalActive; }
  void process() { ++processCalls; }
  void startConfigPortal(const char*,const char*) { portalActive=true; }
};
