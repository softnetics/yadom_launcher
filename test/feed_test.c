// Host test for main/feed_core.c
//
//   gcc -std=c11 -Wall -Wextra -I main test/feed_test.c main/feed_core.c -o build/feed_test && build/feed_test

#include "feed_core.h"
#include <stdio.h>

static int fails = 0;
#define CHECK(cond, msg) do { if (!(cond)) { fails++; printf("FAIL %s:%d  %s\n", __FILE__, __LINE__, msg); } } while (0)

// Drive one full attempt: index done, push done, then the launcher's verdict.
static feed_step_t attempt(feed_t *f, bool shot_seen)
{
    feed_index_done(f);
    feed_push_done(f);
    return feed_shot_result(f, shot_seen);
}

int main(void)
{
    feed_t f;
    feed_init(&f);
    CHECK(f.state == FEED_EMPTY, "starts empty: nothing loaded");
    CHECK(feed_fire(&f).action == FEED_DO_NOTHING, "empty refuses to fire");

    // Reload and fire one confirmed shot
    feed_reload(&f, 3);
    CHECK(f.state == FEED_READY && f.count == 3, "reload sets the count");
    feed_step_t s = feed_fire(&f);
    CHECK(s.action == FEED_DO_INDEX && f.state == FEED_INDEXING, "fire starts with an index");
    s = feed_index_done(&f);
    CHECK(s.action == FEED_DO_PUSH && f.state == FEED_PUSHING, "index done -> push");
    s = feed_push_done(&f);
    CHECK(s.action == FEED_DO_NOTHING && f.state == FEED_WAIT_SHOT, "push done -> wait for the dip");
    s = feed_shot_result(&f, true);
    CHECK(s.result == FEED_FIRED && f.count == 2 && f.state == FEED_READY, "confirmed shot decrements");

    // A fire request while busy is refused
    feed_fire(&f);
    CHECK(feed_fire(&f).action == FEED_DO_NOTHING && f.state == FEED_INDEXING, "busy refuses a second fire");
    attempt(&f, true);
    CHECK(f.count == 1, "second shot");

    // Miss with rounds left: one retry after re-indexing, then success
    feed_fire(&f);
    s = attempt(&f, false);
    CHECK(s.action == FEED_DO_INDEX && s.result == FEED_NONE && f.state == FEED_INDEXING, "miss -> re-index");
    CHECK(f.count == 1, "a miss does not decrement");
    s = attempt(&f, true);
    CHECK(s.result == FEED_FIRED && f.count == 0, "retry fires");

    // Miss with rounds left twice -> jam, and jam refuses until reload
    feed_reload(&f, 5);
    feed_fire(&f);
    attempt(&f, false);
    s = attempt(&f, false);
    CHECK(s.result == FEED_JAMMED && f.state == FEED_JAM && f.count == 5, "two misses with rounds -> jam");
    CHECK(feed_fire(&f).action == FEED_DO_NOTHING, "jam refuses to fire");
    feed_reload(&f, 5);
    CHECK(f.state == FEED_READY, "reload clears the jam");

    // Retry budget resets after a good shot
    feed_fire(&f);
    attempt(&f, false);
    attempt(&f, true);
    feed_fire(&f);
    s = attempt(&f, false);
    CHECK(s.action == FEED_DO_INDEX && f.state == FEED_INDEXING, "fresh retry after a good shot");
    attempt(&f, true);

    // Count unknown (reloaded with 0): fires are allowed, a confirmed shot keeps 0
    feed_reload(&f, 0);
    CHECK(f.state == FEED_READY, "reload with no count is ready (count unknown)");
    feed_fire(&f);
    s = attempt(&f, true);
    CHECK(s.result == FEED_FIRED && f.count == 0, "count stays 0, never negative");

    // Miss at count 0 -> empty, no retry
    feed_fire(&f);
    s = attempt(&f, false);
    CHECK(s.result == FEED_EMPTIED && f.state == FEED_EMPTY && s.action == FEED_DO_NOTHING, "miss at 0 -> empty");
    CHECK(feed_fire(&f).action == FEED_DO_NOTHING, "empty refuses");

    // Out-of-order events are ignored
    feed_reload(&f, 2);
    s = feed_push_done(&f);
    CHECK(s.action == FEED_DO_NOTHING && f.state == FEED_READY, "push_done while ready is ignored");
    s = feed_shot_result(&f, true);
    CHECK(s.result == FEED_NONE && f.count == 2, "shot result while ready is ignored");

    // Negative reload clamps to 0
    feed_reload(&f, -4);
    CHECK(f.count == 0, "negative reload clamps to 0");

    if (fails == 0) printf("feed_test: all passed\n");
    return fails ? 1 : 0;
}
