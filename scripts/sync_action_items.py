#!/usr/bin/env python3
"""
sync_action_items.py — Push the local open-action-items.json to Upstash Redis.

Run this after the local /daily-brief skill updates open-action-items.json so
the Vercel web view and cron can display the same action items widget.

Usage:
    python3 scripts/sync_action_items.py

Environment (from ~/.daily-assistant.env, ~/.goog-assistant.env, or shell environment):
    UPSTASH_REDIS_REST_URL      Upstash Redis REST endpoint
    UPSTASH_REDIS_REST_TOKEN    Upstash Redis auth token
    ACTION_ITEMS_STATE_FILE     Optional path to local action-item JSON
    ACTION_ITEMS_REDIS_KEY      Optional Redis key override

Default state file (relative to this script's parent directory):
    .claude/state/open-action-items.json
"""

import json
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
DEFAULT_STATE_FILE = PROJECT_ROOT / ".claude" / "state" / "open-action-items.json"
ENV_FILES = (Path.home() / ".daily-assistant.env", Path.home() / ".goog-assistant.env")


def _load_env() -> None:
    """Load KEY=VALUE pairs from a dotenv file into os.environ (no-op if missing)."""
    for path in ENV_FILES:
        if not path.exists():
            continue
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, val = line.partition("=")
                val = val.strip().strip('"').strip("'")
                os.environ.setdefault(key.strip(), val)


def _state_file() -> Path:
    configured = os.environ.get("ACTION_ITEMS_STATE_FILE")
    return Path(configured).expanduser() if configured else DEFAULT_STATE_FILE


def _redis_key() -> str:
    return os.environ.get("ACTION_ITEMS_REDIS_KEY", "open-action-items")


def main() -> None:
    _load_env()

    try:
        from upstash_redis import Redis
    except ImportError:
        print(
            "upstash-redis not installed. Run: pip3 install upstash-redis",
            file=sys.stderr,
        )
        sys.exit(1)

    state_file = _state_file()
    if not state_file.exists():
        print(f"State file not found: {state_file}", file=sys.stderr)
        sys.exit(1)

    with open(state_file) as f:
        local_items: list[dict] = json.load(f)

    try:
        r = Redis(
            url=os.environ["UPSTASH_REDIS_REST_URL"],
            token=os.environ["UPSTASH_REDIS_REST_TOKEN"],
        )

        # Merge: preserve any "done: true" states that were set via the web UI
        # (Redis is the source of truth for done-state; local file is the source
        # of truth for which items exist and their content).
        try:
            raw = r.get(_redis_key())
            redis_items: list[dict] = json.loads(raw) if isinstance(raw, str) else (raw or [])
        except Exception:
            redis_items = []

        redis_done: set[str] = {
            item["id"] for item in redis_items if item.get("done") and item.get("id")
        }
        local_ids: set[str] = {item.get("id", "") for item in local_items}

        merged: list[dict] = []
        for item in local_items:
            item_id = item.get("id", "")
            if item_id in redis_done:
                # Web UI marked this done — honour it in both Redis and local file
                merged.append({**item, "done": True})
            else:
                merged.append(item)

        # Preserve items that only exist in Redis (e.g., added via the web UI "Add Item" form).
        # Without this, a sync run would silently delete web-UI-created manual items.
        for redis_item in redis_items:
            rid = redis_item.get("id", "")
            if rid and rid not in local_ids:
                merged.append(redis_item)

        # Write merged state back to Redis
        r.set(_redis_key(), json.dumps(merged), ex=30 * 24 * 3600)  # 30-day TTL

        # Write merged state back to local file so next sync is idempotent
        with open(state_file, "w") as f:
            json.dump(merged, f, indent=2)

        open_count = sum(1 for item in merged if not item.get("done", False))
        done_count = len(merged) - open_count
        print(
            f"Synced {len(merged)} action items to Redis "
            f"({open_count} open, {done_count} done)."
        )
    except KeyError as exc:
        print(
            f"  ERROR: Missing environment variable {exc}.\n"
            "  Set UPSTASH_REDIS_REST_URL and UPSTASH_REDIS_REST_TOKEN in your private env file.",
            file=sys.stderr,
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
