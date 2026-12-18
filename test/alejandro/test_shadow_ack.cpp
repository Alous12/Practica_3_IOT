#include <cassert>
#include <iostream>
#include "net/ShadowClient.h"
unsigned long fakeMillis=100;
SerialMock Serial;
int main() {
  ShadowClient client("endpoint",8883,"vigilante-123456","ca","cert","key",5000);
  client.begin(1024); client.ensure(fakeMillis);
  auto &mqtt=*PubSubClient::instance;
  assert(mqtt.subscriptions.size()==4);
  JsonDocument state; state["seq"]=142; state["puerta"]="cerrada";
  assert(!client.publishReported(state.as<JsonObjectConst>()));
  assert(client.publicationPending() && mqtt.updates.size()==1);
  JsonDocument sent; deserializeJson(sent,mqtt.updates.front());
  assert(sent["state"]["reported"]["publicado_ms"]==1797551452132ULL);
  std::string token=sent["clientToken"].as<std::string>();
  state["seq"]=143;
  fakeMillis+=4999; assert(!client.publishReported(state.as<JsonObjectConst>()));
  assert(mqtt.updates.size()==1);
  fakeMillis++; assert(!client.publishReported(state.as<JsonObjectConst>()));
  assert(mqtt.updates.size()==2 && mqtt.updates[0]==mqtt.updates[1]);
  const std::string accepted="$aws/things/vigilante-123456/shadow/update/accepted";
  mqtt.inject(accepted,"{\"clientToken\":\"wrong\"}");
  assert(!client.publishReported(state.as<JsonObjectConst>()));
  mqtt.online=false; fakeMillis+=5000; client.ensure(fakeMillis);
  assert(!client.publishReported(state.as<JsonObjectConst>()));
  assert(mqtt.updates.size()==3 && mqtt.updates[0]==mqtt.updates[2]);
  mqtt.inject(accepted,"{\"clientToken\":\""+token+"\"}");
  assert(client.publishReported(state.as<JsonObjectConst>()));
  assert(!client.publicationPending());
  assert(!client.publishReported(state.as<JsonObjectConst>()));
  deserializeJson(sent,mqtt.updates.back());
  assert(sent["state"]["reported"]["seq"]==143);
  std::cout << "OK: real ShadowClient retries exact frame, reconnects and matches ACK.\n";
}
