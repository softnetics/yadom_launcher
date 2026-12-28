// Copy to link_secrets.h (git-ignored) and replace the key with your own 16 random bytes.
// The shooter and every button must be built with the same key.
// Make one with:  python -c "import os; print(', '.join(f'0x{b:02x}' for b in os.urandom(16)))"
#pragma once
#define YL_KEY {0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, \
                0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f}
