"""Drain the transactional email outbox once (Phase 16).

    python -m scripts.drain_outbox [--limit 50]

Useful from cron when Celery is not running (e.g. single-box deploys).
"""

import argparse
import json

from app.modules.email import outbox


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=50)
    args = parser.parse_args()
    summary = outbox.drain(limit=args.limit)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
