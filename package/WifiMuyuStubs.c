// SPDX-License-Identifier: BSD-2-Clause-Patent
// WifiNet.cpp's input-stall diagnostics come from sheng's BootUiTraceProbe.c. Muyu's
// BootUiTraceProbe.c does not carry those two probes, so keep the diagnostics quiet
// here: the stall detector still runs, only its thread/processor report stays empty.
#include <stddef.h>

int boot_kthread_report(const char *name, char *out, unsigned size)
{
  (void)name;
  if (out && size) out[0] = 0;
  return -1;
}

unsigned boot_cpu_kick(char *out, unsigned size)
{
  if (out && size) out[0] = 0;
  return 0;
}

/* WifiNet.cpp takes the address of the AWDL radio gate even on iPadOS. The
 * sheng build supplies this empty stub when WifiAwdl.cpp is not compiled
 * (WifiAwdl.cpp's non-macOS branch); Muyu has no awdl0 interface yet. */
void sheng_wifi_awdl_radio_power(int on)
{
  (void)on;
}
