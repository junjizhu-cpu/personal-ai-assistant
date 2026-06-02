"""
SeaTalk helpers shared by _briefing.py (Vercel) and local SeaTalk scripts.

SeaTalk is optional and should remain read-only unless a user explicitly enables
outbound behavior in their own local setup.
"""

import json
import os
from typing import Optional

try:
    from _config import format_list, load_config
except ImportError:
    from api._config import format_list, load_config


APP_CONFIG = load_config()
USER_CONFIG = APP_CONFIG["user"]
BRIEFING_CONFIG = APP_CONFIG["briefing"]


def _csv_env(name: str) -> list[str]:
    raw = os.environ.get(name, "")
    return [item.strip() for item in raw.split(",") if item.strip()]


def _seatalk_context() -> str:
    user_name = USER_CONFIG.get("name", "User")
    timezone = USER_CONFIG.get("timezone", "Asia/Singapore")
    user_handle = os.environ.get("SEATALK_USER_HANDLE", "not configured")
    vip_contacts = _csv_env("SEATALK_VIP_CONTACTS") or BRIEFING_CONFIG.get("vip_contacts", [])
    watch_keywords = _csv_env("SEATALK_WATCH_KEYWORDS") or BRIEFING_CONFIG.get("key_domains", [])
    friend_exceptions = _csv_env("SEATALK_FRIEND_EXCEPTIONS")

    return (
        "Configured SeaTalk context:\n"
        f"- User name: {user_name}\n"
        f"- User handle: {user_handle}\n"
        f"- Timezone: {timezone}\n"
        f"- VIP contacts: {format_list(vip_contacts)}\n"
        f"- Watch keywords/domains: {format_list(watch_keywords)}\n"
        f"- Friend exceptions: {format_list(friend_exceptions)}\n\n"
        "Use only this configured context. Do not infer old user names, VIPs, friends, domains, or ownership from examples.\n"
    )


SEATALK_BRIEF_PROMPT = (
    _seatalk_context()
    + """\
Produce a compact SeaTalk section to embed in the daily briefing.
Use markdown only, no HTML tags.

Output format:

## SeaTalk Activity

### Waiting For Reply
- [Group/DM: Name] what the configured user asked - pending since HH:MM

### P0 - Act now
- [Group/DM: Name] **Sender** - what was said - suggested action

### P1 - Handle soon
- [Group/DM: Name] **Sender** - what was said - suggested action

### P2 - FYI
- [Group/DM: Name] brief bullet only

Omit empty sections. If there are no P0 or P1 items, say that directly.

P0 when any are true:
- Direct ask, deadline, escalation, blocker, approval, or decision need for the configured user.
- Message mentions the configured user and needs action today.
- Configured VIP sends a concrete ask.
- Configured watch keyword/domain creates an action or risk.
- Reply to a substantive ask started by the configured user.

P1 when important but not P0:
- Direct message from a colleague.
- Reply in a thread where the configured user participated.
- Meeting, deliverable, review, approval, or deadline without same-day urgency.

P2 when informational, low urgency, or no action is required.

Waiting For Reply:
- If the configured user's latest message in a thread is a substantive ask and no one replied after it, list it under Waiting For Reply.
- Do not track casual acknowledgements such as "ok", "noted", "thanks", or emoji-only replies.

Suppress automated bot notifications, reaction-only messages, recurring routine reports, and system join/leave messages unless they contain a new risk, direct ask, deadline, or decision.

Be concise. Distinguish facts from inference. Use the configured timezone for timestamps.
If no messages are relevant, output: No SeaTalk activity in this window.\
"""
)


SEATALK_SUMMARY_PROMPT = (
    _seatalk_context()
    + """\
Produce a standalone SeaTalk summary using markdown only, no HTML tags.

Output format:

## Executive Snapshot
2-3 sentences covering what requires action, biggest signal, and who needs a reply.

## Waiting For Reply
- [Group/DM: Name] what the configured user asked - pending since HH:MM [NEW] or [day N]

## P0 - Act now
- [Group/DM: Name] **Sender** - what was said - suggested action

## P1 - Handle soon
- [Group/DM: Name] **Sender** - what was said - suggested action

## P2 - FYI
- [Group/DM: Name] brief bullet only

## Action Items
- [ ] Concrete next steps, with owner and deadline if mentioned

Omit empty sections. Apply the same triage and suppression rules as the daily brief SeaTalk prompt.

At the very end of your response, append this machine-readable block. It will be stripped before display:
<!-- PENDING_ITEMS: [{"source":"[Group/DM: Name]","summary":"what the configured user asked","since":"HH:MM YYYY-MM-DD"}] -->
Use an empty array if nothing is pending: <!-- PENDING_ITEMS: [] -->

Be concise. Lead with the answer. Use the configured timezone for timestamps.
If no relevant messages exist, write one line: No relevant SeaTalk activity in this window.\
"""
)


def format_seatalk_payload(messages: list[dict], window: str) -> str:
    """Format SeaTalk messages as a model-ready payload string."""
    if not messages:
        return f"SEATALK WINDOW: {window}\nNo messages in this window.\n"
    return (
        f"SEATALK WINDOW: {window}\n"
        f"MESSAGES ({len(messages)} total):\n"
        f"{json.dumps(messages, indent=2, default=str)}\n"
    )


def load_pending_items() -> list[dict]:
    """
    Load previously tracked waiting-for-reply items from Redis.
    Returns empty list on any failure.
    """
    try:
        from upstash_redis import Redis

        r = Redis(
            url=os.environ["UPSTASH_REDIS_REST_URL"],
            token=os.environ["UPSTASH_REDIS_REST_TOKEN"],
        )
        raw = r.get("seatalk-pending")
        if not raw:
            return []
        data = json.loads(raw) if isinstance(raw, str) else raw
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_pending_items(items: list[dict]) -> None:
    """Persist pending items to Redis. Failures are non-fatal."""
    try:
        from upstash_redis import Redis

        r = Redis(
            url=os.environ["UPSTASH_REDIS_REST_URL"],
            token=os.environ["UPSTASH_REDIS_REST_TOKEN"],
        )
        r.set("seatalk-pending", json.dumps(items, default=str), ex=7 * 24 * 3600)
    except Exception:
        pass


def format_pending_context(items: list[dict]) -> str:
    """Format previously tracked pending items as a model context block."""
    if not items:
        return ""
    lines = ["Previously tracked items still waiting for a reply. Check if now resolved:"]
    for item in items:
        since = item.get("since", "unknown")
        lines.append(f"  - {item.get('source', '')} {item.get('summary', '')} - since {since}")
    return "\n".join(lines)


def fetch_seatalk_snapshot(date_str: str) -> Optional[list[dict]]:
    """
    Read the SeaTalk snapshot pushed by the optional local snapshot script.
    Returns None if no snapshot is available.
    """
    try:
        from upstash_redis import Redis

        r = Redis(
            url=os.environ["UPSTASH_REDIS_REST_URL"],
            token=os.environ["UPSTASH_REDIS_REST_TOKEN"],
        )
        raw = r.get(f"seatalk-snapshot:{date_str}")
        if raw is None:
            return None
        data = json.loads(raw) if isinstance(raw, str) else raw
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            return data.get("messages", [])
        return None
    except Exception:
        return None


def fetch_latest_seatalk_snapshot(
    from_date_str: str, max_days_back: int = 7
) -> tuple[Optional[list[dict]], Optional[str]]:
    """
    Try from_date_str first, then scan backwards up to max_days_back days.
    Returns (messages, date_str) of the most recent snapshot found, or (None, None).
    """
    from datetime import date, timedelta

    try:
        start = date.fromisoformat(from_date_str)
    except ValueError:
        return None, None

    try:
        from upstash_redis import Redis

        r = Redis(
            url=os.environ["UPSTASH_REDIS_REST_URL"],
            token=os.environ["UPSTASH_REDIS_REST_TOKEN"],
        )
    except Exception:
        return None, None

    for i in range(max_days_back + 1):
        d = start - timedelta(days=i)
        key = f"seatalk-snapshot:{d.isoformat()}"
        try:
            raw = r.get(key)
            if raw is None:
                continue
            data = json.loads(raw) if isinstance(raw, str) else raw
            if isinstance(data, list):
                return data, d.isoformat()
            if isinstance(data, dict):
                msgs = data.get("messages", [])
                if msgs is not None:
                    return msgs, d.isoformat()
        except Exception:
            continue

    return None, None
