#pragma once
#include <cstdio>
#include <cassert>
#include <cstdint>

constexpr unsigned A0 = 14, A1 = 15, A2 = 16, A3 = 17, LOW = 0, INPUT_PULLUP = 2;
static uint32_t tick_ms;
static int fault_pin;
static int counts[] = {512, 512, 512, 512};
inline uint32_t millis() { return tick_ms; }
inline int analogRead(unsigned pin) {
  assert(A0 <= pin && pin <= A3);
  return counts[pin-A0];
}
inline int digitalRead(int pin) { assert(pin == 2 || pin == 3); return pin == fault_pin; }
inline void pinMode(int pin, int mode) { assert((pin == 2 || pin == 3) && mode == INPUT_PULLUP); }
struct SerialPort {
  void begin(int baud) { assert(baud == 115200); }
  void print(const char *text) { std::printf("%s", text); }
  void println(const char *text) { std::puts(text); }
};
static SerialPort Serial;
