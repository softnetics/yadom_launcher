// Paired table buttons and where their tables are. Kept in flash. Thread-safe.
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define TARGETS_MAX 16

typedef struct {
    uint8_t mac[6];
    char name[20];
    float x, y, z;         // m, world frame (aim.h): base bottom centre, y + = left. NAN = not set
    uint32_t last_seq;     // highest press counter acted on (replay guard)
    uint8_t last_result;   // YL_* answered for last_seq (resent on a retry)
} target_t;

void targets_init(void);
bool targets_get(const uint8_t mac[6], target_t *out);
bool targets_pair(const uint8_t mac[6], uint32_t seq);          // adds (or keeps) the button
bool targets_set(const uint8_t mac[6], const char *name, float x, float y, float z);   // NAN keeps
bool targets_delete(const uint8_t mac[6]);
void targets_note_press(const uint8_t mac[6], uint32_t seq, uint8_t result);
int targets_list(uint8_t macs[][6], int max);                   // for registering radio peers

// [{"mac":"..","name":"..","x":..,"y":..,"z":..,"seq":..}, ..]
int targets_json(char *buf, size_t len);

bool targets_parse_mac(const char *s, uint8_t mac[6]);          // "34:85:18:01:02:03"
