// Recent button presses, for the dashboard (GET /presses). Pure C: tested by test/presslog_test.c.
//
// A ring of the last PRESSLOG_MAX presses with ids counting up from 1 per boot. The boot id is
// random per boot, so a reader that sees it change knows the ids started over.
#pragma once

#include <stddef.h>
#include <stdint.h>

#define PRESSLOG_MAX 32

void presslog_init(uint32_t boot_id);
// returns the press's id (the first is 1)
uint32_t presslog_add(const uint8_t mac[6], uint32_t seq, uint8_t result, uint8_t queue_pos, uint32_t ms);
// {"boot":B,"next":N,"presses":[{"id","mac","seq","result","pos","ms"},..]}: ids > since, oldest
// first. Always terminated; returns the length written (< len).
int presslog_json(uint32_t since, char *buf, size_t len);
