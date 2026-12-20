// Uno R3, diagnostic telemetry only. No command parser, drive bus or enable outputs.
#include <Arduino.h>
#include <stdint.h>
#include <stdio.h>

static uint32_t sequence_number = 0;
static uint32_t previous_sample_ms = 0;
static const uint8_t axis_pins[] = {A0, A1, A2, A3};

static uint16_t crc16_ccitt(const char *p) {
  uint16_t value = 0xffff;
  while (*p) {
    value ^= static_cast<uint16_t>(static_cast<uint8_t>(*p++)) << 8;
    for (uint8_t bit = 0; bit < 8; ++bit) {
      value = (value & 0x8000) ? (value << 1) ^ 0x1021 : value << 1;
    }
  }
  return value;
}

void setup() {
  pinMode(2, INPUT_PULLUP); // isolated NC diagnostic mirrors, HIGH = fault
  pinMode(3, INPUT_PULLUP);
  Serial.begin(115200);
}

void loop() {
  const uint32_t tick = millis();
  if (static_cast<uint32_t>(tick - previous_sample_ms) < 20) return;
  previous_sample_ms = tick;
  unsigned int adc[4];
  for (uint8_t i = 0; i < 4; ++i) {
    (void)analogRead(axis_pins[i]); // allow ADC mux to settle
    adc[i] = analogRead(axis_pins[i]);
  }
  char row[72];
  const int n = snprintf(row, sizeof(row), "RB1,%lu,%lu,%u,%u,%u,%u,%d,%d",
      static_cast<unsigned long>(sequence_number++), static_cast<unsigned long>(tick),
      adc[0], adc[1], adc[2], adc[3], digitalRead(2) == LOW, digitalRead(3) == LOW);
  if (n < 1 || static_cast<size_t>(n) >= sizeof(row)) return; // loss is detected downstream
  char crc[6];
  snprintf(crc, sizeof(crc), "*%04X", static_cast<unsigned int>(crc16_ccitt(row)));
  Serial.print(row);
  Serial.println(crc);
}
