#pragma once
#include <cstdint>
#include <cstring>
#include <string>
using byte=unsigned char;
class String {
 public:
  std::string value;
  String(const char *s=""):value(s) {}
  const char *c_str() const { return value.c_str(); }
  String operator+(const char *s) const { String r(*this); r.value+=s; return r; }
  bool operator==(const char *s) const { return value==s; }
};
extern unsigned long fakeMillis;
inline unsigned long millis() { return fakeMillis; }
struct SerialMock {
  void println(const char*) {}
  template<class... T> void printf(const char*,T...) {}
};
extern SerialMock Serial;
