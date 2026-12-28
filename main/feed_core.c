#include "feed_core.h"

static const feed_step_t NOTHING = { FEED_DO_NOTHING, FEED_NONE };

void feed_init(feed_t *f)
{
    f->state = FEED_EMPTY;
    f->count = 0;
    f->retried = false;
}

void feed_reload(feed_t *f, int count)
{
    f->count = count > 0 ? count : 0;
    f->state = FEED_READY;
    f->retried = false;
}

feed_step_t feed_fire(feed_t *f)
{
    if (f->state != FEED_READY) return NOTHING;
    f->state = FEED_INDEXING;
    f->retried = false;
    return (feed_step_t){ FEED_DO_INDEX, FEED_NONE };
}

feed_step_t feed_index_done(feed_t *f)
{
    if (f->state != FEED_INDEXING) return NOTHING;
    f->state = FEED_PUSHING;
    return (feed_step_t){ FEED_DO_PUSH, FEED_NONE };
}

feed_step_t feed_push_done(feed_t *f)
{
    if (f->state != FEED_PUSHING) return NOTHING;
    f->state = FEED_WAIT_SHOT;
    return NOTHING;
}

feed_step_t feed_shot_result(feed_t *f, bool shot_seen)
{
    if (f->state != FEED_WAIT_SHOT) return NOTHING;
    if (shot_seen) {
        if (f->count > 0) f->count--;
        f->state = FEED_READY;
        return (feed_step_t){ FEED_DO_NOTHING, FEED_FIRED };
    }
    if (f->count == 0) {
        f->state = FEED_EMPTY;
        return (feed_step_t){ FEED_DO_NOTHING, FEED_EMPTIED };
    }
    if (f->retried) {
        f->state = FEED_JAM;
        return (feed_step_t){ FEED_DO_NOTHING, FEED_JAMMED };
    }
    f->retried = true;
    f->state = FEED_INDEXING;
    return (feed_step_t){ FEED_DO_INDEX, FEED_NONE };
}
