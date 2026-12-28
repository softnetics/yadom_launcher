// Host test for main/presslog.c
//
//   gcc -std=c11 -Wall -Wextra -I main test/presslog_test.c main/presslog.c -o build/presslog_test && build/presslog_test

#include "presslog.h"
#include <stdio.h>
#include <string.h>

static int fails = 0;
#define CHECK(cond, msg) do { if (!(cond)) { fails++; printf("FAIL %s:%d  %s\n", __FILE__, __LINE__, msg); } } while (0)

static char buf[8192];

int main(void)
{
    const uint8_t mac[6] = {0x02, 0x00, 0x00, 0x00, 0x00, 0x01};
    presslog_init(7);
    CHECK(presslog_add(mac, 11, 0, 0, 1000) == 1, "first id is 1");
    CHECK(presslog_add(mac, 12, 1, 2, 2000) == 2, "second id is 2");

    presslog_json(0, buf, sizeof buf);
    CHECK(strstr(buf, "\"boot\":7") != NULL, "boot id in JSON");
    CHECK(strstr(buf, "\"next\":3") != NULL, "next id in JSON");
    CHECK(strstr(buf, "\"mac\":\"02:00:00:00:00:01\"") != NULL, "mac formatted");
    const char *a = strstr(buf, "\"id\":1,"), *b = strstr(buf, "\"id\":2,");
    CHECK(a && b && a < b, "both entries, oldest first");
    CHECK(strstr(buf, "\"seq\":12,\"result\":1,\"pos\":2,\"ms\":2000") != NULL, "fields of entry 2");

    presslog_json(1, buf, sizeof buf);
    CHECK(strstr(buf, "\"id\":1,") == NULL && strstr(buf, "\"id\":2,") != NULL, "since=1 gives only id 2");

    for (int i = 3; i <= 40; i++) presslog_add(mac, (uint32_t)i, 0, 0, 0);
    presslog_json(0, buf, sizeof buf);
    CHECK(strstr(buf, "\"id\":8,") == NULL, "id 8 dropped from the ring");
    CHECK(strstr(buf, "\"id\":9,") != NULL && strstr(buf, "\"id\":40,") != NULL, "ids 9..40 kept");
    int n = 0;
    for (const char *p = buf; (p = strstr(p, "\"id\":")) != NULL; p++) n++;
    CHECK(n == PRESSLOG_MAX, "32 entries");

    char small[64];
    memset(small, 'x', sizeof small);
    int w = presslog_json(0, small, sizeof small);
    CHECK(w < (int)sizeof small && memchr(small, 0, sizeof small) != NULL, "small buffer: no overflow, terminated");

    printf(fails ? "%d FAILED\n" : "all passed\n", fails);
    return fails != 0;
}
