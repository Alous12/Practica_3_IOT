#include "net/ShadowClient.h"

#include "net/TimeSync.h"

ShadowClient::ShadowClient(const char *endpoint, uint16_t port, const char *thingName,
                           const char *rootCa, const char *deviceCert, const char *privateKey,
                           unsigned long retryMs)
    : mqtt_(tls_),
      endpoint_(endpoint),
      port_(port),
      thingName_(thingName),
      rootCa_(rootCa),
      deviceCert_(deviceCert),
      privateKey_(privateKey),
      retryMs_(retryMs) {
  String base = String("$aws/things/") + thingName_ + "/shadow/";
  topicUpdate_ = base + "update";
  topicAccepted_ = base + "update/accepted";
  topicRejected_ = base + "update/rejected";
  topicDelta_ = base + "update/delta";
  topicGet_ = base + "get";
  topicGetAccepted_ = base + "get/accepted";
}

void ShadowClient::begin(uint16_t bufferSize) {
  tls_.setCACert(rootCa_);
  tls_.setCertificate(deviceCert_);
  tls_.setPrivateKey(privateKey_);

  mqtt_.setServer(endpoint_, port_);
  mqtt_.setBufferSize(bufferSize);
  mqtt_.setKeepAlive(30);
  mqtt_.setCallback([this](char *topic, byte *payload, unsigned int length) {
    handleMessage(topic, payload, length);
  });
}

bool ShadowClient::connected() { return mqtt_.connected(); }

void ShadowClient::loop() { mqtt_.loop(); }

bool ShadowClient::ensure(unsigned long nowMs) {
  if (mqtt_.connected()) {
    return true;
  }
  if (attempted_ && nowMs - lastAttemptMs_ < retryMs_) {
    return false;
  }
  attempted_ = true;
  lastAttemptMs_ = nowMs;

  Serial.printf("[MQTT] Conectando a %s:%u como %s...\n", endpoint_, port_, thingName_);
  // El client ID DEBE ser el nombre del Thing: la política de IoT lo exige
  // mediante la variable ${iot:Connection.Thing.ThingName}.
  if (!mqtt_.connect(thingName_)) {
    lastAttemptMs_ = millis();  // esperar desde el fin del intento bloqueante
    Serial.printf("[MQTT] Falló (estado %d). Reintento en %lu ms\n", mqtt_.state(), retryMs_);
    return false;
  }

  Serial.println("[MQTT] Conectado");
  mqtt_.subscribe(topicAccepted_.c_str(), 1);
  mqtt_.subscribe(topicRejected_.c_str(), 1);
  pending_.reconnect();
  mqtt_.subscribe(topicDelta_.c_str(), 1);
  mqtt_.subscribe(topicGetAccepted_.c_str(), 1);
  if (connectedHandler_) {
    connectedHandler_();
  }
  // Sincronización tras (re)conectar: pedir el documento para aplicar
  // cualquier "desired" que haya quedado pendiente mientras no había conexión.
  requestDocument();
  return true;
}

bool ShadowClient::publishReported(JsonObjectConst reported) {
  return publishUpdate(reported, JsonObjectConst());
}

bool ShadowClient::publishUpdate(JsonObjectConst reported, JsonObjectConst desired) {
  if (pending_.acknowledged()) { pending_.clear(); pendingLogged_ = false; return true; }
  if (!pending_.active()) {
    const uint64_t publishedMs = TimeSync::nowEpochMs();
    if (!publishedMs) return false;
    JsonDocument doc;
    doc["state"]["reported"] = reported;
    doc["state"]["reported"]["publicado_ms"] = publishedMs;
    if (desired.size() > 0) doc["state"]["desired"] = desired;
    char token[64];
    snprintf(token, sizeof(token), "p%llu-s%llu", static_cast<unsigned long long>(publishedMs),
             static_cast<unsigned long long>(reported["seq"].as<uint64_t>()));
    doc["clientToken"] = token;
    char buffer[1024];
    if (measureJson(doc) >= sizeof(buffer)) { Serial.println("[Shadow] reported demasiado grande"); return false; }
    serializeJson(doc, buffer, sizeof(buffer));
    pending_.begin(token, buffer); pendingLogged_ = false;
  }
  if (mqtt_.connected() && pending_.due(static_cast<uint32_t>(millis()), 5000)) {
    const bool ok = mqtt_.publish(topicUpdate_.c_str(),
        reinterpret_cast<const uint8_t *>(pending_.payload().data()), pending_.payload().size());
    pending_.attempted(static_cast<uint32_t>(millis()));
    if (ok) {
      Serial.printf("[Shadow] %s %s\n", pendingLogged_ ? "reintento ->" : "reported ->", pending_.payload().c_str());
      pendingLogged_ = true;
    } else Serial.println("[Shadow] envio pendiente; se conserva para reintentar");
  }
  return false;  // escribir en TLS no confirma que AWS acepto la lectura
}

void ShadowClient::requestDocument() {
  mqtt_.publish(topicGet_.c_str(), "{}");
  Serial.println("[Shadow] Solicitando documento (get) para sincronizar");
}

void ShadowClient::handleMessage(char *topic, byte *payload, unsigned int length) {
  JsonDocument doc;
  DeserializationError err = deserializeJson(doc, payload, length);
  if (err) {
    Serial.printf("[Shadow] JSON inválido en %s: %s\n", topic, err.c_str());
    return;
  }

  if (topicAccepted_ == topic || topicRejected_ == topic) {
    const char *token = doc["clientToken"].as<const char *>();
    if (!token) return;
    if (topicAccepted_ == topic) {
      if (pending_.accept(token)) Serial.printf("[Shadow] accepted clientToken=%s\n", token);
    } else if (pending_.reject(token, doc["code"] | 0)) {
      Serial.printf("[Shadow] rejected code=%d clientToken=%s\n", doc["code"].as<int>(), token);
    }
    return;
  }

  JsonObjectConst delta;
  if (topicDelta_ == topic) {
    // update/delta: {"state": {<atributos deseados que difieren>}, ...}
    delta = doc["state"].as<JsonObjectConst>();
  } else if (topicGetAccepted_ == topic) {
    // get/accepted: {"state": {"desired":..., "reported":..., "delta": {...}}}
    delta = doc["state"]["delta"].as<JsonObjectConst>();
    if (delta.isNull()) {
      Serial.println("[Shadow] Documento sincronizado, sin cambios pendientes");
      return;
    }
  } else {
    return;
  }

  // epoch_ms permite medir la latencia Lambda -> dispositivo comparando con CloudWatch.
  unsigned long long epochMs = TimeSync::nowEpochMs();
  Serial.printf("[Shadow] delta recibido epoch_ms=%llu (%s)\n", epochMs, topic);
  if (deltaHandler_ && !delta.isNull()) {
    deltaHandler_(delta);
  }
}