"""Persistent embedded PostgreSQL for the live local backend (D-173 demo).

Same mechanism as tests/conftest.py (pgserver), but kept alive instead of
cleaned up at exit; the API connects through the unix socket in this dir.
"""

import time

import pgserver

PGDATA = "/tmp/mathtricks_pg_live"

server = pgserver.get_server(PGDATA)
print(f"embedded postgres ready at {PGDATA}", flush=True)

try:
    while True:
        time.sleep(3600)
except KeyboardInterrupt:
    server.cleanup()
