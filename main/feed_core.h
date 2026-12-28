// Feed sequence: index, solenoid push, confirm. Pure C: tested by test/feed_test.c.
// Written for an earlier drum feed. The CAD now uses a gravity hopper, which has no index step.
//
// One shot = index the next round into the breech, push it, then wait for the launcher's verdict
// (wheel speed dip seen or not, within its timeout). The caller performs each returned action and
// reports back with the matching event.
//
// count is the rounds left as entered at reload; 0 means "empty or unknown". It drops only on a
// confirmed shot and never below 0. A miss with count > 0 re-indexes and retries once, a second miss
// is a jam. A miss with count == 0 is empty. Jam and empty refuse fire until feed_reload().
#pragma once

#include <stdbool.h>

typedef enum { FEED_EMPTY, FEED_READY, FEED_INDEXING, FEED_PUSHING, FEED_WAIT_SHOT, FEED_JAM } feed_state_t;
typedef enum { FEED_DO_NOTHING, FEED_DO_INDEX, FEED_DO_PUSH } feed_action_t;
typedef enum { FEED_NONE, FEED_FIRED, FEED_JAMMED, FEED_EMPTIED } feed_result_t;

typedef struct {
    feed_action_t action;   // what the caller must do now
    feed_result_t result;   // set when a shot attempt finishes
} feed_step_t;

typedef struct {
    feed_state_t state;
    int count;
    bool retried;           // this shot already used its one retry
} feed_t;

void feed_init(feed_t *f);                        // starts EMPTY
void feed_reload(feed_t *f, int count);           // any state -> READY; clears jam/empty
feed_step_t feed_fire(feed_t *f);                 // READY -> INDEXING; otherwise refused
feed_step_t feed_index_done(feed_t *f);           // INDEXING -> PUSHING
feed_step_t feed_push_done(feed_t *f);            // PUSHING -> WAIT_SHOT
feed_step_t feed_shot_result(feed_t *f, bool shot_seen);   // WAIT_SHOT -> READY / INDEXING / JAM / EMPTY
