"""UUIDv7 generator (RFC 9562) — time-ordered primary keys.

Python 3.14 ships uuid.uuid7() in the stdlib; this compatible helper works
on the 3.11 floor as well. Swap to stdlib when the runtime is 3.14-only.
"""

import os
import time
import uuid


def uuid7() -> uuid.UUID:
    ts_ms = int(time.time() * 1000) & ((1 << 48) - 1)
    raw = bytearray(16)
    raw[0:6] = ts_ms.to_bytes(6, "big")
    raw[6:16] = os.urandom(10)
    raw[6] = (raw[6] & 0x0F) | 0x70  # version 7
    raw[8] = (raw[8] & 0x3F) | 0x80  # RFC 4122 variant
    return uuid.UUID(bytes=bytes(raw))
