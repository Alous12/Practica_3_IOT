#pragma once
#include "Arduino.h"
#include <functional>
#include <vector>
class PubSubClient {
 public:
  static inline PubSubClient *instance=nullptr;
  bool online=false, writeOk=true;
  std::vector<std::string> updates, subscriptions;
  std::function<void(char*,byte*,unsigned int)> callback;
  template<class T> explicit PubSubClient(T&) { instance=this; }
  void setServer(const char*,uint16_t) {}
  void setBufferSize(uint16_t) {}
  void setKeepAlive(int) {}
  void setCallback(std::function<void(char*,byte*,unsigned int)> c) { callback=c; }
  bool connected() { return online; }
  bool connect(const char*) { online=true; return true; }
  int state() { return 0; }
  void loop() {}
  bool subscribe(const char *t,int) { subscriptions.emplace_back(t); return true; }
  bool publish(const char*,const char*) { return true; }
  bool publish(const char*,const uint8_t *p,size_t n) { updates.emplace_back((const char*)p,n); return writeOk; }
  void inject(std::string topic,std::string payload) {
    callback(topic.data(),reinterpret_cast<byte*>(payload.data()),payload.size());
  }
};
