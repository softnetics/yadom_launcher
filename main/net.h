// WiFi station + mDNS (yadom.local)
#pragma once

#include <stdbool.h>

void net_start(void);      // blocks until the first connection; needs settings_init() first (NVS)
bool net_connected(void);
int net_rssi(void);        // dBm, 0 when not connected
void net_log_status(void);
