// Button shots waiting their turn. One entry per button, served first come first served by the
// control loop. Thread-safe (filled by the radio task, emptied by the control loop).
#pragma once

#include <stdint.h>
#include "aim.h"

#define SHOTQ_MAX 16

// position in the queue (0 = next), -1 if full. A button already waiting keeps its place.
int shotq_push(const uint8_t mac[6], const aim_solution_t *s);
int shotq_len(void);
void shotq_clear(void);
void shotq_tick(void);     // control loop: starts the next shot when the launcher is free
