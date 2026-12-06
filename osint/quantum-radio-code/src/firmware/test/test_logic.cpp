// Host test for the answer logic: g++ -std=c++17 -Isrc test/test_logic.cpp -o /tmp/t && /tmp/t
#include <cassert>
#include <cstdio>
#include <cstring>

#include "logic.h"

static bool ok(const std::string& raw) { return isName(normalise(raw)); }

int main() {
  const std::string name = DEVICE_NAME;
  assert(ok(name));
  assert(ok("  " + std::string(1, (char)std::toupper(name[0])) + name.substr(1) + "\n"));
  assert(ok(name + std::string(1, '\0')));
  assert(!ok(name.substr(0, name.size() - 1)));
  assert(!ok(name + "0"));
  assert(!ok(name + ".cyberh4ts.com"));
  assert(!ok("relay-68"));
  assert(!ok(""));
  assert(std::strcmp(reply(State::Solved), FLAG) == 0);
  assert(std::strstr(reply(State::Asking), "CYBLTZ") == nullptr);
  assert(std::strstr(reply(State::Wrong), "CYBLTZ") == nullptr);
  std::puts("ok");
}
