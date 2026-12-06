// The question-and-answer logic, kept free of Arduino/BLE code so it can be
// tested on a normal computer (see test/test_logic.cpp).
#pragma once

#include <cctype>
#include <string>

#include "config.h"

// Legacy advertising payload is 31 bytes. Flags take 3 and the 128-bit service
// UUID takes 18, leaving 10, and the name's own length/type header takes 2.
constexpr size_t ADV_NAME_MAX = 31 - 3 - 18 - 2;

static_assert(sizeof(DEVICE_NAME) - 1 <= ADV_NAME_MAX, "DEVICE_NAME must fit the advertisement whole");

// What the characteristic returns on read, based on the last answer.
enum class State { Asking, Wrong, Solved };

// Lowercase and strip whitespace/NULs from both ends, so "Relay-67\n" or a
// value with a trailing NUL from some apps still counts.
inline std::string normalise(const std::string& raw) {
  size_t start = 0, end = raw.size();
  auto junk = [](unsigned char c) { return c == 0 || std::isspace(c); };
  while (start < end && junk(raw[start])) start++;
  while (end > start && junk(raw[end - 1])) end--;
  std::string out;
  for (size_t i = start; i < end; i++) out += (char)std::tolower((unsigned char)raw[i]);
  return out;
}

// Takes an already-normalised answer.
inline bool isName(const std::string& a) { return a == DEVICE_NAME; }

inline const char* reply(State s) {
  switch (s) {
    case State::Solved: return FLAG;
    case State::Wrong: return "that's not my name.";
    default: return "what's my name?";
  }
}
