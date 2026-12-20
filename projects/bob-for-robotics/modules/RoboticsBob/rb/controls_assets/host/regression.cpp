// Run the unmodified firmware under a deterministic input-only HAL. No serial device.
#include "../monitor/monitor.ino"
int main(int argc, char **) {
  setup();
  if (argc == 2) {
    FILE *fixture = std::fopen("simulated-adc.txt", "r");
    if (!fixture) return 1;
    int n;
    while ((n = std::fscanf(fixture, "%d%d%d%d", &counts[0], &counts[1], &counts[2], &counts[3])) == 4) {
      for (int value : counts) if (value < 0 || value > 1023) return 2;
      tick_ms += 20;
      loop();
    }
    std::fclose(fixture);
    return n == EOF ? 0 : 3;
  }
  for (tick_ms = 0; tick_ms < 121; ++tick_ms) {
    fault_pin = tick_ms >= 120 ? 3 : tick_ms >= 100 ? 2 : 0;
    loop();
  }
  return 0;
}
