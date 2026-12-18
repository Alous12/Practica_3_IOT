#pragma once
#include "../../luciana/stubs/Arduino.h"
inline String operator+(const String &a, const char *b) {
  return String((std::string(a.c_str()) + b).c_str());
}
