#include <cassert>
#include <iostream>
#include "Arduino.h"
#include "WiFi.h"
#include "app/SmartObject.h"
unsigned long fakeMillis=0;
int fakeLevel=0;
SerialMock Serial;
WiFiMock WiFi;
class AsyncPort : public ShadowPort {
 public:
  bool pending=false, ack=false, online=true;
  JsonDocument frame, desired;
  DeltaHandler delta;
  ConnectedHandler connect;
  bool connected() override { return online; }
  bool publicationPending() const override { return pending; }
  void onDelta(DeltaHandler h) override { delta=h; }
  void onConnected(ConnectedHandler h) override { connect=h; }
  bool publishReported(JsonObjectConst r) override { return publishUpdate(r, JsonObjectConst()); }
  bool publishUpdate(JsonObjectConst r, JsonObjectConst d) override {
    if (ack) { ack=false; pending=false; return true; }
    if (!pending) { frame.set(r); desired.set(d); pending=true; }
    return false;
  }
};
class Door : public Actuator {
 public:
  const char *state="abierta";
  const char *key() const override { return "puerta"; }
  void begin() override {}
  void loop(unsigned long) override {}
  bool applyDesired(JsonVariantConst v) override { state=v.as<const char*>(); return true; }
  void report(JsonObject r) const override { r["puerta"]=state; }
};
class LocalClose : public ControlRule {
 public:
  Door &door; bool trigger=false;
  explicit LocalClose(Door &d):door(d) {}
  bool evaluate(JsonObjectConst) override {
    if (!trigger) return false;
    trigger=false; door.state="cerrada"; return true;
  }
  void clearDesired(JsonObject d) const override { d["puerta"]=nullptr; }
};
int main() {
  AsyncPort port; Door door; LocalClose close(door);
  SmartObject obj(port,500,60000);
  obj.addActuator(&door); obj.addRule(&close); obj.begin(); port.connect();
  obj.loop(1);
  assert(port.frame["seq"]==1 && port.frame["puerta"]=="abierta");
  // Edge sigue actuando sin ACK; la publicacion anterior permanece intacta.
  close.trigger=true; port.online=false; obj.loop(2);
  assert(std::string(door.state)=="cerrada");
  assert(port.frame["puerta"]=="abierta");
  port.online=true; port.connect(); port.ack=true; obj.loop(3);
  obj.loop(4);
  assert(port.frame["seq"]==2 && port.frame["puerta"]=="cerrada");
  assert(!port.desired.as<JsonObjectConst>()["puerta"].isUnbound());
  // La limpieza local bloquea un desired viejo hasta confirmar su envio.
  JsonDocument stale; stale["puerta"]="abierta"; port.delta(stale.as<JsonObjectConst>());
  assert(std::string(door.state)=="cerrada");
  port.ack=true; obj.loop(5);
  port.delta(stale.as<JsonObjectConst>());
  assert(std::string(door.state)=="abierta"); obj.loop(6);
  assert(port.frame["seq"]==3 && port.frame["puerta"]=="abierta");
  std::cout << "OK: Edge during ACK wait, immutable seq, next state and desired cleanup.\n";
}
