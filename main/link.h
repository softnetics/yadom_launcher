// Table buttons over ESP-NOW (protocol: common/yadom_link.h).
// A press: signature ok -> new press counter -> paired -> table position set -> rounds left ->
// model solves it -> queued. The button gets the result back as an ACK.
#pragma once

#include <stdint.h>

void link_start(void);             // after net_start(): ESP-NOW runs on the router's channel
void link_pair_window(int secs);   // accept new buttons for this long (0 closes)
int link_pair_remaining(void);
// test fire for one paired button (dashboard): same checks and queue as a press, no seq check.
// Returns YL_* (YL_NOT_PAIRED for an unknown MAC); logged in presslog with seq 0.
uint8_t link_fire(const uint8_t mac[6], uint8_t *queue_pos);     // seconds left in the pairing window
