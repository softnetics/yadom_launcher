// Terminal over WiFi: tools/net_term.py (or any raw TCP client) on CONSOLE_PORT, one client at a time.
// Shows the log, including what was logged before you connected, and takes commands; `help` lists them.
#pragma once

void console_init(void);    // copies the log from here on: call first thing
void console_start(void);   // after the network is up
