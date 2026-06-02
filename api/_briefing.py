"""
Shared briefing logic used by both /api/cron and /api/trigger.

Keeping this in a private module (_briefing.py) avoids cross-function
imports between sibling api/ files, which are unreliable in Vercel's
Python serverless runtime.
"""

import base64
import json
import os
import re
import sys
import smtplib
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from zoneinfo import ZoneInfo

import anthropic
import markdown as md_lib
from openai import OpenAI
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from upstash_redis import Redis

sys.path.insert(0, os.path.dirname(__file__))
from _config import format_list, load_config
from _seatalk import fetch_seatalk_snapshot, format_seatalk_payload

APP_CONFIG = load_config()
USER_CONFIG = APP_CONFIG["user"]
BRIEFING_CONFIG = APP_CONFIG["briefing"]
FEATURE_CONFIG = APP_CONFIG["features"]
MODEL_CONFIG = APP_CONFIG["models"]

LOCAL_TZ = ZoneInfo(USER_CONFIG.get("timezone") or "Asia/Singapore")
SGT = LOCAL_TZ
RECIPIENT = BRIEFING_CONFIG.get("recipient_email", "")
DEDUP_WINDOW_SECONDS = 1800  # 30 minutes


class DuplicateRunError(RuntimeError):
    pass
GOOGLE_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar.readonly",
]


# ─── Google helpers ────────────────────────────────────────────────────────────

def google_creds() -> Credentials:
    creds = Credentials(
        token=None,
        refresh_token=os.environ["GOOGLE_REFRESH_TOKEN"],
        client_id=os.environ["GOOGLE_CLIENT_ID"],
        client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=GOOGLE_SCOPES,
    )
    creds.refresh(Request())
    return creds


_KEY_DOMAIN_TERMS = tuple(
    term.lower() for term in BRIEFING_CONFIG.get("key_domain_terms", []) if term
)


def _is_key_domain(subject: str, snippet: str) -> bool:
    """Return True if subject or snippet mentions a key domain."""
    text = (subject + " " + snippet).lower()
    return any(term in text for term in _KEY_DOMAIN_TERMS)


_PREREREAD_MARKERS = ("[pre-read]", "[pre read]", "[preread]", "pre-read:", "pre read:")

def _is_prereread(subject: str) -> bool:
    """Return True if this is a title-marked pre-read email (NOT a reply).

    Reply emails (RE:/FWD: prefix) are NOT considered pre-reads — they may be
    post-meeting recap emails sent in the same thread and can contain action items.
    """
    s = subject.strip()
    if re.match(r"^(re:|fwd?:)\s*", s, re.IGNORECASE):
        return False
    s_lower = s.lower()
    return any(s_lower.startswith(m) for m in _PREREREAD_MARKERS)


def _extract_plain_body(payload: dict, max_chars: int = 3000) -> str:
    """Recursively extract plain-text body from a Gmail message payload."""
    import base64

    mime = payload.get("mimeType", "")
    body_data = payload.get("body", {}).get("data", "")

    if body_data:
        raw = base64.urlsafe_b64decode(body_data + "==").decode("utf-8", errors="replace")
        if "plain" in mime:
            return raw[:max_chars]
        if "html" in mime:
            import re
            text = re.sub(r"<[^>]+>", " ", raw)
            text = re.sub(r"\s{2,}", " ", text).strip()
            return text[:max_chars]

    parts = payload.get("parts", [])
    # Prefer plain text over HTML
    for p in parts:
        if "plain" in p.get("mimeType", ""):
            result = _extract_plain_body(p, max_chars)
            if result:
                return result
    for p in parts:
        result = _extract_plain_body(p, max_chars)
        if result:
            return result
    return ""


_CLAUDE_IMAGE_TYPES = {"image/png", "image/jpeg", "image/gif", "image/webp"}


def _extract_images(
    payload: dict,
    service,
    msg_id: str,
    max_images: int = 3,
    max_bytes: int = 1_572_864,  # 1.5 MB per image
) -> list[dict]:
    """Download image attachments from a Gmail message payload.

    Returns up to max_images dicts: {data, media_type, filename}.
    Only Claude-supported image types (PNG, JPEG, GIF, WEBP).
    Images larger than max_bytes are skipped.
    """
    results: list[dict] = []

    def _walk(parts: list) -> None:
        for part in parts:
            if len(results) >= max_images:
                return
            mime = part.get("mimeType", "")
            if mime in _CLAUDE_IMAGE_TYPES:
                att_id = part.get("body", {}).get("attachmentId")
                if att_id:
                    try:
                        att = (
                            service.users()
                            .messages()
                            .attachments()
                            .get(userId="me", messageId=msg_id, id=att_id)
                            .execute()
                        )
                        raw_data = att.get("data", "")
                        decoded = base64.urlsafe_b64decode(raw_data + "==")
                        if len(decoded) > max_bytes:
                            continue  # skip oversized images
                        # Claude requires standard base64, not urlsafe
                        data_b64 = base64.b64encode(decoded).decode("utf-8")
                        results.append(
                            {
                                "data": data_b64,
                                "media_type": mime,
                                "filename": part.get("filename", "image"),
                            }
                        )
                    except Exception:
                        pass
            sub = part.get("parts", [])
            if sub:
                _walk(sub)

    _walk(payload.get("parts", []))
    return results


def fetch_gmail(service, since: datetime) -> list[dict]:
    """Return up to 40 message summaries since `since`.

    For configured key-domain emails,
    fetch the full plain-text body so action items in tables are visible to Claude.
    All other emails get headers + snippet only.
    """
    after_ts = int(since.timestamp())
    q = f"after:{after_ts} -category:promotions -category:social -category:updates"
    result = service.users().messages().list(userId="me", q=q, maxResults=50).execute()
    messages = result.get("messages", [])[:40]

    out = []
    for m in messages:
        # First pass: metadata only (fast)
        meta = service.users().messages().get(
            userId="me",
            id=m["id"],
            format="metadata",
            metadataHeaders=["From", "To", "Cc", "Subject", "Date"],
        ).execute()
        h = {hdr["name"]: hdr["value"] for hdr in meta.get("payload", {}).get("headers", [])}
        subject = h.get("Subject", "")
        snippet = meta.get("snippet", "")

        is_prereread = _is_prereread(subject)
        body_text = ""
        images: list[dict] = []
        if _is_key_domain(subject, snippet) or is_prereread:
            # Second pass: full body + image attachments
            try:
                full = service.users().messages().get(
                    userId="me",
                    id=m["id"],
                    format="full",
                ).execute()
                full_payload = full.get("payload", {})
                body_text = _extract_plain_body(full_payload)
                images = _extract_images(full_payload, service, m["id"])
            except Exception:
                pass  # Fall back to snippet if full fetch fails

        out.append(
            {
                "id": m["id"],
                "thread_id": meta.get("threadId"),
                "from": h.get("From", ""),
                "to": h.get("To", ""),
                "cc": h.get("Cc", ""),
                "subject": subject,
                "date": h.get("Date", ""),
                "snippet": snippet,
                "is_prereread": is_prereread,
                "body": body_text,
                "images": images,  # image attachments for Claude Vision (key-domain only)
            }
        )
    return out


def fetch_calendar(service, now_sgt: datetime) -> list[dict]:
    """Return events from now through end of tomorrow (SGT)."""
    tomorrow_end = (now_sgt + timedelta(days=1)).replace(
        hour=23, minute=59, second=59, microsecond=0
    )
    result = service.events().list(
        calendarId="primary",
        timeMin=now_sgt.isoformat(),
        timeMax=tomorrow_end.isoformat(),
        singleEvents=True,
        orderBy="startTime",
        maxResults=25,
    ).execute()
    events = []
    for ev in result.get("items", []):
        events.append(
            {
                "summary": ev.get("summary", "No title"),
                "start": ev["start"].get("dateTime", ev["start"].get("date")),
                "end": ev["end"].get("dateTime", ev["end"].get("date")),
                "description": ev.get("description", ""),
                "location": ev.get("location", ""),
                "organizer": ev.get("organizer", {}).get("email", ""),
                "attendees": [
                    {
                        "email": a.get("email"),
                        "self": a.get("self", False),
                        "organizer": a.get("organizer", False),
                        "response": a.get("responseStatus"),
                    }
                    for a in ev.get("attendees", [])
                ],
                "htmlLink": ev.get("htmlLink", ""),
            }
        )
    return events



def _load_all_action_items(r: Redis) -> list[dict]:
    """Read ALL action items from Redis (including done). Returns empty list if none."""
    try:
        raw = r.get("open-action-items")
        if not raw:
            return []
        data = json.loads(raw) if isinstance(raw, str) else raw
        return data if isinstance(data, list) else []
    except Exception:
        return []


def fetch_open_action_items(r: Redis) -> list[dict]:
    """Read open (not done) action items from Redis."""
    return [item for item in _load_all_action_items(r) if not item.get("done", False)]


_NEW_ITEMS_RE = re.compile(
    r"---NEW_ACTION_ITEMS_START---\s*(.*?)\s*---NEW_ACTION_ITEMS_END---",
    re.DOTALL,
)


def _parse_and_save_new_action_items(r: Redis, briefing_raw: str) -> str:
    """Extract any NEW_ACTION_ITEMS block from the briefing, merge into Redis,
    and return the briefing text with the block stripped out."""
    match = _NEW_ITEMS_RE.search(briefing_raw)
    if not match:
        return briefing_raw

    briefing_clean = _NEW_ITEMS_RE.sub("", briefing_raw).strip()

    try:
        new_items: list[dict] = json.loads(match.group(1))
    except Exception:
        return briefing_clean  # malformed JSON — strip block but don't crash

    if not new_items:
        return briefing_clean

    all_items = _load_all_action_items(r)
    existing_ids = {item.get("id") for item in all_items}
    added = 0
    for item in new_items:
        if isinstance(item, dict) and item.get("id") and item["id"] not in existing_ids:
            all_items.append(item)
            added += 1

    if added:
        r.set("open-action-items", json.dumps(all_items), ex=30 * 24 * 3600)

    return briefing_clean


# ─── Claude ───────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """\
Produce a crisp, action-oriented daily briefing using the configured user context.

Use this exact output structure:

## Executive Brief
2-4 sentences covering what matters most today, the biggest risk, and the most critical reply, decision, or meeting prep. If optional SeaTalk data has P0 items, surface them here.

## Prioritized Checklist
Use checkboxes grouped under **P0** (urgent today), **P1** (important soon), and **P2** (can wait). Each item must be phrased as a concrete action for the configured user.

## Open Action Items
MANDATORY: always render this table. Never replace it with a flat list.

Read from the OPEN ACTION ITEMS data provided. Show every item where `done: false`.

Color coding, computed from today's configured local date vs each item's `eta` and `urgency`:
- Chase now: ETA is today or already overdue, OR no ETA and `urgency` = "high".
- Chase soon: ETA is 1-3 days away.
- Watch: ETA is 4-7 days away.
- Can wait: ETA is 8+ days away.
- When possible: no ETA and `urgency` is "low", "medium", or null.

Sort order: Chase now -> Chase soon -> Watch -> Can wait -> When possible. Within each group, sort by ETA ascending.

Use this table format:

| Status | Action | Source | ETA | Chase? |
|---|---|---|---|---|
| Chase now | [action text] | Email: thread name | overdue | Chase now |
| Chase soon | [action text] | Email: thread name | May 29 (2 days) | Chase soon |
| Watch | [action text] | Email: thread name | Jun 5 (9 days) | Watch |
| When possible | [action text] | SeaTalk: channel | - | When possible |

If the OPEN ACTION ITEMS list is empty, write: `No open action items.`

## Today's Schedule
Markdown table with columns: Time | Meeting | Priority | Prep / notes.
Only include events from the TODAY'S CALENDAR EVENTS section here. Flag all-day events, after-hours meetings, and overlaps explicitly.

## Tomorrow's Schedule
Markdown table with columns: Time | Meeting | Priority | Prep / notes.
Include all events from the TOMORROW'S CALENDAR EVENTS section. Apply the same priority and RSVP rules as today. Omit this section only if TOMORROW'S CALENDAR EVENTS is empty.

## SeaTalk Activity
Include this section only when SeaTalk data is enabled or supplied. If disabled, omit the section. If enabled but unavailable, write: `SeaTalk snapshot not available for this run.`

When included, group bullets under **P0**, **P1**, and **P2**. Each bullet should be: [DM/Group] Sender - what was said - suggested action.

## What to Reply To
Bullets: Sender - Subject or channel - suggested action or talking point. Include both email and optional SeaTalk DMs when relevant.

## Risks / Watchouts
Short bullets. Distinguish facts from inference.

## Suggested Priorities
Numbered ordered list of concrete next steps.

EMAIL TRIAGE RULES

P0: urgent today. An email is P0 when any of these are true:
- Direct ask, deadline, escalation, blocker, approval, contract, interview, travel, or other time-sensitive issue needs action today.
- The sender is a configured VIP and the message contains a direct ask or decision need for the configured user.
- Subject, body, or thread context is related to a configured key domain and action is needed soon.
- Subject contains "for your action" or the word "action" and the configured user is in To.
- A reply is required today and the item is key-domain related or VIP-driven.

P1: important soon. An email is P1 when any of these are true and it is not P0:
- Likely needs a reply within 48 hours.
- Configured user is in To, not only Cc, and the email asks a question or assigns an action.
- Configured user is directly addressed by name and action may be expected.
- Sender is a configured VIP but the message is broad or informational.
- Message materially changes risk, ownership, timing, staffing, or expectations.

P2: track but not urgent. An email is P2 when all of these are true:
- No direct ask or deadline is present.
- Not related to any configured key domain.
- No configured VIP requires a response from the configured user.
- Informational, Cc-only update, or general announcement.

Suppress entirely unless they contain a new risk, direct ask, deadline, or decision need:
- newsletters, promotions, receipts, obvious automated alerts, recurring daily digests, repeated daily reports, and routine calendar/system notifications.

CALENDAR TRIAGE RULES

P0 meeting when any are true:
- Meeting is today, the configured user accepted, and the configured user is expected to present, decide, approve, or provide an update.
- Meeting is key-domain related and prep or decision work is needed today.
- Configured VIP is involved and the meeting creates a concrete action or decision need for the configured user today.

P1 meeting when any are true and it is not P0:
- Important meeting tomorrow that needs prep today.
- External participants are involved and the configured user accepted.
- Title or description signals a decision, review, escalation, interview, travel, contract, hiring, or action item.
- A pre-read, deck, document, or deliverable appears necessary.
- Configured VIP is organizer or attendee, but no immediate action is required today.

P2 meeting when any are true:
- Large informational meeting with no expected contribution from the configured user.
- Configured user declined or has not responded. Note RSVP explicitly and do not generate prep recommendations unless evidence says prep is still needed.
- Not related to any configured key domain and does not meet P0/P1 criteria.

Always flag:
- All-day events.
- After-hours meetings outside configured working hours.
- Overlapping meetings, including both titles and the overlap window.
- Tomorrow's first meeting if preparation today would be useful.

IMPORTANT: Events are pre-split into TODAY'S CALENDAR EVENTS and TOMORROW'S CALENDAR EVENTS. Use only today's events for Today's Schedule. Never label today's events as tomorrow or vice versa.

ACTION ITEM EXTRACTION FROM EMAILS AND IMAGES

RULE 1 - Pre-read emails: SKIP
If `is_prereread: true` on an email, do not extract action items from it. Pre-read or agenda emails often contain discussion topics that may be resolved in the meeting.

RULE 2 - Post-meeting or follow-up emails: EXTRACT
Extract action items from recap or follow-up emails where `is_prereread: false`. Post-meeting action item tables often include columns such as Item, Action, PIC, Owner, ETA, or Due Date.

RULE 3 - Images
Images attached to emails are provided as vision inputs after this prompt. Each image is labelled with source email, subject, and whether it is a pre-read.
- If the image shows an action item table and it is from a post-meeting/follow-up email, extract each relevant row as an action item.
- If the image is from a pre-read email, describe it briefly only if useful, but do not extract action items.
- If the image is not an action item table, mention it only if it materially changes the briefing.

RULE 4 - New action items output block
If you find new action items not already present in OPEN ACTION ITEMS, append this exact block at the very end of your briefing output after all other sections:

---NEW_ACTION_ITEMS_START---
[
  {
    "id": "kebab-slug-unique",
    "source": "email subject or source description",
    "source_type": "email",
    "date_identified": "YYYY-MM-DD",
    "action": "one-sentence description of what needs to be done",
    "eta": "YYYY-MM-DD or null",
    "urgency": "high | medium | low | null",
    "done": false
  }
]
---NEW_ACTION_ITEMS_END---

Rules for the JSON block:
- Only include genuinely new items not already in OPEN ACTION ITEMS.
- Include only items assigned to the configured user or the configured user's team. Skip items assigned to other people entirely.
- If ownership is unclear but likely belongs to the configured user or team, include it with urgency null and state uncertainty in the action text.
- Use today's configured local date for date_identified.
- If no new action items were found, omit the block entirely. Do not output an empty block.

Use the configured timezone for all timestamps. Be concise and lead with the answer.\
"""


def _system_prompt() -> str:
    user_name = USER_CONFIG.get("name", "User")
    user_email = USER_CONFIG.get("primary_email", "")
    timezone = USER_CONFIG.get("timezone", "Asia/Singapore")
    hours = USER_CONFIG.get("working_hours", {})
    working_hours = f"{hours.get('start', '09:30')}-{hours.get('end', '19:30')}"
    vip_contacts = BRIEFING_CONFIG.get("vip_contacts", [])
    key_domains = BRIEFING_CONFIG.get("key_domains", [])

    header = (
        f"You are {user_name}'s executive assistant generating a daily work briefing.\n\n"
        "Configured user context:\n"
        f"- Name: {user_name}\n"
        f"- Email: {user_email or 'not configured'}\n"
        f"- Timezone: {timezone}\n"
        f"- Working hours: {working_hours}\n"
        f"- VIP contacts: {format_list(vip_contacts)}\n"
        f"- Key domains: {format_list(key_domains)}\n\n"
        "Use the configured user context as authoritative. Do not infer private VIPs, domains, names, or ownership from old examples.\n\n"
    )
    return header + SYSTEM_PROMPT


def _is_anthropic_model(model: str) -> bool:
    return model.startswith("claude-")


def _compass_client() -> OpenAI:
    base_url = (
        os.environ.get("COMPASS_BASE_URL")
        or os.environ.get("BASE_URL")
        or "https://compass.llm.shopee.io/compass-api/v1"
    )
    api_key = os.environ.get("COMPASS_API_KEY") or os.environ.get("API_KEY")
    if not api_key:
        raise RuntimeError("Compass model configured, but COMPASS_API_KEY is not set.")
    return OpenAI(base_url=base_url, api_key=api_key)


def _anthropic_client() -> anthropic.Anthropic:
    compass_api_key = os.environ.get("COMPASS_API_KEY") or os.environ.get("API_KEY")
    if compass_api_key:
        base_url = (
            os.environ.get("COMPASS_ANTHROPIC_BASE_URL")
            or os.environ.get("COMPASS_BASE_URL")
            or os.environ.get("BASE_URL")
            or "https://compass.llm.shopee.io/compass-api/v1"
        )
        return anthropic.Anthropic(auth_token=compass_api_key, base_url=base_url)

    anthropic_api_key = os.environ.get("ANTHROPIC_API_KEY")
    if anthropic_api_key:
        return anthropic.Anthropic(api_key=anthropic_api_key)

    raise RuntimeError(
        "Claude model configured, but neither COMPASS_API_KEY nor ANTHROPIC_API_KEY is set."
    )


def _call_openai_compatible(model: str, prompt: str) -> str:
    response = _compass_client().chat.completions.create(
        model=model,
        max_tokens=4096,
        messages=[
            {"role": "system", "content": _system_prompt()},
            {"role": "user", "content": prompt},
        ],
    )
    content = response.choices[0].message.content
    if not content:
        raise RuntimeError(f"OpenAI-compatible model {model} returned an empty response.")
    return content


def _call_anthropic(model: str, content: str | list[dict]) -> str:
    client = _anthropic_client()
    msg = client.messages.create(
        model=model,
        max_tokens=4096,
        system=_system_prompt(),
        messages=[{"role": "user", "content": content}],
    )
    return msg.content[0].text


def _event_sgt_date(start_str: str) -> str:
    """Extract the SGT date (YYYY-MM-DD) from a Google Calendar start string.

    Handles timezone-aware ISO datetimes (e.g. '2026-04-15T17:00:00Z',
    '2026-04-16T01:00:00+08:00') and plain date strings ('2026-04-16')."""
    if not start_str:
        return ""
    # All-day events are plain YYYY-MM-DD — no conversion needed
    if len(start_str) == 10:
        return start_str
    try:
        dt = datetime.fromisoformat(start_str.replace("Z", "+00:00"))
        return dt.astimezone(SGT).strftime("%Y-%m-%d")
    except (ValueError, TypeError):
        return start_str[:10]


def _split_events_by_day(events: list, today_str: str) -> tuple[list, list]:
    """Split calendar events into today's and tomorrow's based on SGT date."""
    today_events = []
    tomorrow_events = []
    for ev in events:
        event_date = _event_sgt_date(ev.get("start", ""))
        if event_date == today_str:
            today_events.append(ev)
        else:
            tomorrow_events.append(ev)
    return today_events, tomorrow_events


def generate_briefing(
    emails: list,
    events: list,
    today: str,
    window: str,
    seatalk_msgs: list | None = None,
    action_items: list | None = None,
) -> str:
    seatalk_section = (
        format_seatalk_payload(seatalk_msgs, window)
        if seatalk_msgs is not None
        else (
            "SEATALK: Disabled for this run.\n"
            if not FEATURE_CONFIG.get("seatalk", False)
            else "SEATALK: Snapshot not available for this run (seatalk_snapshot.py may not have run).\n"
        )
    )

    today_events, tomorrow_events = _split_events_by_day(events, today)
    open_items = action_items or []

    # Separate image attachments from the text payload so base64 data doesn't
    # bloat the text prompt. Images are passed as Claude Vision content blocks.
    all_images: list[dict] = []
    emails_text: list[dict] = []
    for email in emails:
        imgs = email.get("images", [])
        for img in imgs:
            all_images.append(
                {
                    "from": email.get("from", ""),
                    "subject": email.get("subject", ""),
                    "is_prereread": email.get("is_prereread", False),
                    **img,
                }
            )
        # Strip image data from the serialized email object.
        emails_text.append({k: v for k, v in email.items() if k != "images"})

    # Cap total images to avoid oversized requests
    all_images = all_images[:5]

    payload = (
        f"REVIEW WINDOW: {window}\n"
        f"TODAY: {today} ({USER_CONFIG.get('timezone', 'Asia/Singapore')})\n\n"
        f"=== GMAIL ({len(emails_text)} messages) ===\n"
        f"{json.dumps(emails_text, indent=2, default=str)}\n\n"
        f"=== TODAY'S CALENDAR EVENTS ({today}, {len(today_events)} events) ===\n"
        f"{json.dumps(today_events, indent=2, default=str)}\n\n"
        f"=== TOMORROW'S CALENDAR EVENTS ({len(tomorrow_events)} events) ===\n"
        f"{json.dumps(tomorrow_events, indent=2, default=str)}\n\n"
        f"=== OPEN ACTION ITEMS ({len(open_items)} items) ===\n"
        f"{json.dumps(open_items, indent=2, default=str)}\n\n"
        f"=== SEATALK MESSAGES ===\n"
        f"{seatalk_section}"
    )

    intro = f"Generate my daily briefing:\n\n{payload}"
    compass_intro = intro
    if all_images:
        image_sources = [
            {
                "from": img.get("from", ""),
                "subject": img.get("subject", ""),
                "filename": img.get("filename", "image"),
                "media_type": img.get("media_type", ""),
                "is_prereread": img.get("is_prereread", False),
            }
            for img in all_images
        ]
        compass_intro = (
            f"{intro}\n\n"
        "=== IMAGE ATTACHMENTS DETECTED ===\n"
            "OpenAI-compatible model requests are text-only in this implementation. Use this metadata only; "
            "do not claim to have read the image contents.\n"
            f"{json.dumps(image_sources, indent=2, default=str)}"
        )

    # Build content: text first, then interleaved image label + image blocks
    if all_images:
        content: list[dict] = [{"type": "text", "text": intro}]
        for img in all_images:
            prereread_flag = (
                " [PRE-READ EMAIL — do NOT extract action items from this image]"
                if img["is_prereread"]
                else " [POST-MEETING/FOLLOW-UP EMAIL — extract action items if this is an action item table]"
            )
            content.append(
                {
                    "type": "text",
                    "text": (
                        f"Image from: '{img['subject']}' (sender: {img['from']})"
                        f"{prereread_flag}\nFilename: {img.get('filename', 'image')}"
                    ),
                }
            )
            content.append(
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": img["media_type"],
                        "data": img["data"],
                    },
                }
            )
    else:
        content = intro  # type: ignore[assignment]

    models = MODEL_CONFIG.get("briefing") or [
        "compass-max",
        "claude-haiku-4-5-20251001",
        "claude-sonnet-4-6",
    ]
    last_err = None
    for model in models:
        try:
            if _is_anthropic_model(model):
                return _call_anthropic(model, content)
            return _call_openai_compatible(model, compass_intro)
        except Exception as exc:
            # Usage-limit errors affect all models on the same key — fail fast.
            err_str = str(exc)
            if _is_anthropic_model(model) and (
                "API usage limits" in err_str or "reached your specified" in err_str
            ):
                raise RuntimeError(
                    f"Anthropic API usage limit reached. {err_str}\n"
                    "Action: raise your spend/usage limit at console.anthropic.com."
                ) from exc
            last_err = exc
            continue
    raise last_err


# ─── Storage ──────────────────────────────────────────────────────────────────

def store(date_str: str, briefing: str) -> None:
    _redis().set(f"daily-brief:{date_str}", briefing, ex=7 * 24 * 3600)


# ─── Email ────────────────────────────────────────────────────────────────────

def _build_html(briefing_md: str, date_str: str, view_url: str, generated_at: str) -> str:
    body_html = md_lib.markdown(briefing_md, extensions=["tables", "nl2br", "fenced_code"])
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Daily Brief — {date_str}</title>
<style>
  body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;
        background:#f4f6f9;color:#1a1a2e;margin:0;padding:0}}
  .wrap{{max-width:780px;margin:0 auto;padding:0 0 40px}}
  .hdr{{background:linear-gradient(135deg,#1a1a2e 0%,#16213e 100%);
        color:#fff;padding:24px 32px;border-radius:0 0 12px 12px}}
  .hdr h1{{margin:0;font-size:1.4rem}}
  .hdr p{{margin:4px 0 0;opacity:.65;font-size:.85rem}}
  .btn{{display:inline-block;margin:20px 0 0;background:rgba(255,255,255,0.15);color:#fff!important;
        border:1px solid rgba(255,255,255,0.4);
        padding:10px 22px;border-radius:6px;text-decoration:none;font-weight:600;font-size:.9rem}}
  .card{{background:#fff;border-radius:12px;padding:28px 32px;
         margin:20px 16px 0;box-shadow:0 1px 4px rgba(0,0,0,.08)}}
  h1,h2,h3{{color:#1a1a2e}}
  h2{{border-bottom:2px solid #e9ecef;padding-bottom:.3rem;margin-top:1.4rem}}
  table{{border-collapse:collapse;width:100%;margin:.8rem 0}}
  th{{background:#f4f6f9;padding:8px 12px;border:1px solid #dee2e6;text-align:left;font-size:.85rem}}
  td{{padding:7px 12px;border:1px solid #dee2e6;vertical-align:top;font-size:.9rem}}
  tr:nth-child(even){{background:#f8f9fa}}
  a{{color:#4f46e5}}
  code{{background:#f1f3f5;padding:2px 5px;border-radius:3px;font-size:.88em}}
  ul,ol{{padding-left:1.4rem}}li{{margin:.25rem 0}}
  blockquote{{border-left:3px solid #4f46e5;margin:.5rem 0;padding-left:1rem;color:#555}}
  input[type=checkbox]{{margin-right:5px}}
</style>
</head>
<body>
<div class="wrap">
  <div class="hdr">
    <h1>Daily Brief — {date_str}</h1>
    <p>Generated {generated_at} SGT &nbsp;·&nbsp; Asia/Singapore</p>
    <a href="{view_url}" class="btn">View in browser →</a>
  </div>
  <div class="card">
    {body_html}
  </div>
</div>
</body>
</html>"""


def send_email(briefing_md: str, date_str: str, view_url: str, now_sgt: datetime) -> None:
    if not FEATURE_CONFIG.get("email_send", False):
        return
    if not RECIPIENT:
        raise RuntimeError("Email sending is enabled, but no recipient is configured.")

    generated_at = now_sgt.strftime("%H:%M")
    html = _build_html(briefing_md, date_str, view_url, generated_at)
    username = RECIPIENT.split("@")[0] if "@" in RECIPIENT else USER_CONFIG.get("name", "User")
    subject = f"{username} | Daily Brief - {now_sgt.strftime('%m-%d %H:%M')}"
    from_email = os.environ.get("FROM_EMAIL", "assistant@example.com")

    if os.environ.get("SENDGRID_API_KEY"):
        import sendgrid
        from sendgrid.helpers.mail import Mail

        sg = sendgrid.SendGridAPIClient(api_key=os.environ["SENDGRID_API_KEY"])
        message = Mail(
            from_email=from_email,
            to_emails=RECIPIENT,
            subject=subject,
            html_content=html,
        )
        sg.send(message)

    elif os.environ.get("SMTP_HOST"):
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = from_email
        msg["To"] = RECIPIENT
        msg.attach(MIMEText(briefing_md, "plain"))
        msg.attach(MIMEText(html, "html"))

        host = os.environ["SMTP_HOST"]
        port = int(os.environ.get("SMTP_PORT", 465))
        user = os.environ["SMTP_USER"]
        password = os.environ["SMTP_PASS"]

        with smtplib.SMTP_SSL(host, port) as server:
            server.login(user, password)
            server.send_message(msg)

    else:
        raise RuntimeError("No email transport configured. Set SENDGRID_API_KEY or SMTP_* env vars.")


# ─── Shared run logic ─────────────────────────────────────────────────────────

def _redis() -> Redis:
    return Redis(
        url=os.environ["UPSTASH_REDIS_REST_URL"],
        token=os.environ["UPSTASH_REDIS_REST_TOKEN"],
    )


def run_briefing() -> tuple[str, str, str]:
    """
    Execute the full briefing pipeline.
    Returns (today_str, view_url, briefing_md).
    Raises DuplicateRunError if a brief was sent within the last 30 minutes.
    """
    now_sgt = datetime.now(SGT)
    today_str = now_sgt.strftime("%Y-%m-%d")

    r = _redis()
    acquired = r.set("daily-brief-lock", now_sgt.isoformat(), ex=DEDUP_WINDOW_SECONDS, nx=True)
    if acquired is None:
        raise DuplicateRunError(
            f"Daily brief already sent within the last {DEDUP_WINDOW_SECONDS // 60} minutes — skipping duplicate run."
        )

    since = now_sgt - timedelta(hours=24)
    window = (
        f"{since.strftime('%Y-%m-%d %H:%M SGT')} "
        f"→ {now_sgt.strftime('%Y-%m-%d %H:%M SGT')}"
    )

    creds = google_creds()
    gmail_svc = build("gmail", "v1", credentials=creds)
    cal_svc = build("calendar", "v3", credentials=creds)

    emails = fetch_gmail(gmail_svc, since)
    events = fetch_calendar(cal_svc, now_sgt)
    seatalk_msgs = (
        fetch_seatalk_snapshot(today_str)
        if FEATURE_CONFIG.get("seatalk", False)
        else None
    )
    action_items = fetch_open_action_items(r)

    briefing_raw = generate_briefing(emails, events, today_str, window, seatalk_msgs, action_items)
    # Parse any new action items Claude found (from images or email text), save to Redis,
    # and strip the machine-readable block from the briefing before storing/sending.
    briefing = _parse_and_save_new_action_items(r, briefing_raw)
    store(today_str, briefing)

    base = os.environ.get("VERCEL_URL", "localhost:3000")
    if not base.startswith("http"):
        base = f"https://{base}"
    view_url = f"{base}/api/view?date={today_str}"

    send_email(briefing, today_str, view_url, now_sgt)
    return today_str, view_url, briefing
