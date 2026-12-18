#pragma once
#include <cstdint>
#include <string>

// Una sola publicacion inmutable hasta update/accepted. RAM acotada por el
// serializador del llamador; el loop de sensores no espera la confirmacion.
class PendingPublication {
 public:
  bool active() const { return !token_.empty(); }
  bool acknowledged() const { return acknowledged_; }
  bool blocked() const { return blocked_; }
  const std::string &payload() const { return payload_; }
  const std::string &token() const { return token_; }
  bool begin(const std::string &token, const std::string &payload) {
    if (active()) return false;
    token_ = token; payload_ = payload; attempted_ = acknowledged_ = blocked_ = false;
    return true;
  }
  bool due(uint32_t now, uint32_t retryMs) const {
    return active() && !acknowledged_ && !blocked_ &&
           (!attempted_ || static_cast<uint32_t>(now - sentAt_) >= retryMs);
  }
  void attempted(uint32_t now) { sentAt_ = now; attempted_ = true; }
  void reconnect() { attempted_ = false; }
  bool accept(const std::string &token) {
    if (!active() || token != token_) return false;
    acknowledged_ = true; return true;
  }
  bool reject(const std::string &token, int code) {
    if (!active() || token != token_) return false;
    blocked_ = code >= 400 && code < 500 && code != 429;
    return true;
  }
  void clear() {
    payload_.clear(); token_.clear(); attempted_ = acknowledged_ = blocked_ = false;
  }
 private:
  std::string token_, payload_;
  uint32_t sentAt_ = 0;
  bool attempted_ = false, acknowledged_ = false, blocked_ = false;
};
