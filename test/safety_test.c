// Host test for main/safety.c
//
//   gcc -std=c11 -Wall -Wextra -I main test/safety_test.c main/safety.c -lm -o build/safety_test && build/safety_test

#include "safety.h"
#include <math.h>
#include <stdio.h>

static int fails = 0;
#define CHECK(cond, msg) do { if (!(cond)) { fails++; printf("FAIL %s:%d  %s\n", __FILE__, __LINE__, msg); } } while (0)
#define NEAR(a, b, tol) (fabsf((a) - (b)) <= (tol))

int main(void)
{
    // Mass handling
    CHECK(NEAR(safety_mass(0.0f), 0.012f, 1e-6f), "unset mass -> 12 g default");
    CHECK(NEAR(safety_mass(-1.0f), 0.012f, 1e-6f), "negative mass -> default");
    CHECK(NEAR(safety_mass(NAN), 0.012f, 1e-6f), "NaN mass -> default");
    CHECK(NEAR(safety_mass(0.003f), 0.008f, 1e-6f), "too-light setting raised to 8 g");
    CHECK(NEAR(safety_mass(0.010f), 0.010f, 1e-6f), "10 g kept");

    // Spec numbers: 8 g -> 19.36 m/s, unset (12 g) -> 15.81 m/s
    CHECK(NEAR(safety_max_speed(0.008f), 19.36f, 0.01f), "8 g speed cap 19.36 m/s");
    CHECK(NEAR(safety_max_speed(0.0f), 15.81f, 0.01f), "default speed cap 15.81 m/s");

    // Spec scenario: mass 8 g, target needs more than 19.3 m/s -> refused (cap is 19.36)
    CHECK(safety_check(0.008f, 19.3f, 2.0f, 11.0f) == SAFETY_OK, "8 g at 19.3 m/s ok");
    CHECK(safety_check(0.008f, 19.5f, 2.0f, 11.0f) == SAFETY_TOO_HARD, "8 g at 19.5 m/s refused");
    // Spec scenario: mass never configured, more than 15.8 m/s -> refused
    CHECK(safety_check(0.0f, 15.8f, 2.0f, 9.0f) == SAFETY_OK, "unset at 15.8 ok");
    CHECK(safety_check(0.0f, 15.9f, 2.0f, 9.0f) == SAFETY_TOO_HARD, "unset at 15.9 refused");
    // Too-light setting cannot unlock speed
    CHECK(safety_check(0.002f, 19.5f, 2.0f, 11.0f) == SAFETY_TOO_HARD, "2 g setting still capped at 8 g");

    // Apex cap
    CHECK(safety_check(0.008f, 12.0f, 2.5f, 11.0f) == SAFETY_OK, "apex exactly 2.5 ok");
    CHECK(safety_check(0.008f, 12.0f, 2.51f, 11.0f) == SAFETY_TOO_HIGH, "apex 2.51 refused");

    // Range cap
    CHECK(safety_check(0.008f, 12.0f, 2.0f, 12.0f) == SAFETY_OK, "12 m ok");
    CHECK(safety_check(0.008f, 12.0f, 2.0f, 13.0f) == SAFETY_TOO_FAR, "13 m refused");

    // Bad input
    CHECK(safety_check(0.008f, NAN, 2.0f, 5.0f) == SAFETY_BAD_INPUT, "NaN speed");
    CHECK(safety_check(0.008f, 10.0f, NAN, 5.0f) == SAFETY_BAD_INPUT, "NaN apex");
    CHECK(safety_check(0.008f, 10.0f, 2.0f, NAN) == SAFETY_BAD_INPUT, "NaN range");
    CHECK(safety_check(0.008f, -1.0f, 2.0f, 5.0f) == SAFETY_BAD_INPUT, "negative speed");
    CHECK(safety_check(0.008f, 10.0f, 2.0f, -1.0f) == SAFETY_BAD_INPUT, "negative range");

    CHECK(safety_reason(SAFETY_TOO_HARD)[0] != '?', "every result has a reason");

    if (fails == 0) printf("safety_test: all passed\n");
    return fails ? 1 : 0;
}
