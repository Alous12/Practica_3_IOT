#include <cassert>
#include <cstdint>
#include <iostream>
#include "net/PendingPublication.h"
int main() {
  PendingPublication p;
  assert(p.begin("boot-seq142", "original142"));
  assert(!p.begin("seq143", "must-not-replace142"));
  assert(p.due(100, 5000)); p.attempted(100);
  assert(!p.due(5099, 5000)); assert(p.due(5100, 5000));
  assert(!p.accept("another-device"));
  p.reconnect(); assert(p.due(200, 5000));
  assert(p.payload() == "original142");
  assert(p.accept("boot-seq142")); assert(p.acknowledged());
  assert(!p.due(10000,5000)); p.clear(); assert(!p.active());
  assert(p.begin("next", "same-timestamp-for-retry"));
  assert(!p.reject("wrong-token",403)); assert(!p.blocked());
  assert(p.reject("next",429)); assert(!p.blocked());
  p.attempted(UINT32_MAX-1000); assert(!p.due(3998,5000)); assert(p.due(3999,5000));
  assert(p.reject("next",403)); assert(p.blocked()); assert(!p.due(9000,5000));
  std::cout << "OK: immutable retry, matching ACK, reconnect, rejection and timer wrap.\n";
}
