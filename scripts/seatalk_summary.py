#!/usr/bin/env python3
"""
Read SeaTalk messages, generate an optional local summary, and email it.

SeaTalk is not part of the generic MVP. Use this script only after configuring
the local SeaTalk reader and private environment variables.
"""

import argparse
import json
import os
import re
import smtplib
import subprocess
import sys
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from api._config import load_config
from api._seatalk import (
    SEATALK_SUMMARY_PROMPT,
    format_pending_context,
    load_pending_items,
    save_pending_items,
)


APP_CONFIG = load_config()
USER_CONFIG = APP_CONFIG["user"]
BRIEFING_CONFIG = APP_CONFIG["briefing"]
SGT = ZoneInfo(USER_CONFIG.get("timezone") or "Asia/Singapore")
DEFAULT_ENV_FILES = ("~/.daily-assistant.env", "~/.goog-assistant.env")


def _load_env() -> None:
    for path in DEFAULT_ENV_FILES:
        path = os.path.expanduser(path)
        if not os.path.exists(path):
            continue
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, val = line.partition("=")
                val = val.strip().strip('"').strip("'")
                os.environ.setdefault(key.strip(), val)


def _seatalk_root() -> str:
    root = os.environ.get("SEATALK_SKILL_ROOT")
    if not root:
        raise RuntimeError("Set SEATALK_SKILL_ROOT to the local use-seatalk repo path.")
    return root


def _watch_groups() -> str:
    return os.environ.get("SEATALK_WATCH_GROUPS") or os.environ.get("SEATALK_WATCH_KEYWORDS", "")


def _recipient() -> str:
    return (
        os.environ.get("SEATALK_RECIPIENT_EMAIL")
        or BRIEFING_CONFIG.get("recipient_email")
        or USER_CONFIG.get("primary_email")
        or ""
    )


def _model_name() -> str:
    return os.environ.get("SEATALK_MODEL") or "claude-haiku-4-5-20251001"


def _anthropic_client():
    import anthropic

    compass_api_key = os.environ.get("COMPASS_API_KEY") or os.environ.get("API_KEY")
    if compass_api_key:
        base_url = (
            os.environ.get("COMPASS_ANTHROPIC_BASE_URL")
            or os.environ.get("COMPASS_BASE_URL")
            or os.environ.get("BASE_URL")
            or "https://compass.llm.shopee.io/compass-api/v1"
        )
        return anthropic.Anthropic(auth_token=compass_api_key, base_url=base_url)

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if api_key:
        return anthropic.Anthropic(api_key=api_key)

    raise RuntimeError("Set COMPASS_API_KEY or ANTHROPIC_API_KEY before generating a summary.")


def read_messages(hours: int) -> tuple[list[dict], str]:
    reader = os.path.join(_seatalk_root(), "scripts", "redux_related_messages.py")
    if not os.path.exists(reader):
        raise FileNotFoundError(
            f"CDP reader not found at {reader}\n"
            "Set SEATALK_SKILL_ROOT to the local use-seatalk repo path."
        )

    now_sgt = datetime.now(SGT)
    since_sgt = now_sgt - timedelta(hours=hours)
    result = subprocess.run(
        [sys.executable, reader, "--last-hours", str(hours), "--watch-groups", _watch_groups()],
        capture_output=True,
        text=True,
        timeout=90,
    )
    if result.returncode != 0:
        raise RuntimeError(f"CDP reader exited {result.returncode}:\n{result.stderr.strip()}")

    data = json.loads(result.stdout)
    messages = data.get("messages", data) if isinstance(data, dict) else data
    window = f"{since_sgt.strftime('%H:%M')} -> {now_sgt.strftime('%H:%M %Z')} ({hours}h window)"
    return messages, window


def _extract_pending_items(summary: str) -> tuple[str, list[dict]]:
    pattern = r"<!--\s*PENDING_ITEMS:\s*(\[.*?\])\s*-->"
    match = re.search(pattern, summary, re.DOTALL)
    if not match:
        return summary.strip(), []
    try:
        items = json.loads(match.group(1))
    except (json.JSONDecodeError, ValueError):
        items = []
    clean = re.sub(pattern, "", summary, flags=re.DOTALL).strip()
    return clean, items


def generate_summary(messages: list[dict], window: str, now_sgt: datetime) -> str:
    payload = (
        f"WINDOW: {window}\n"
        f"NOW: {now_sgt.strftime('%Y-%m-%d %H:%M %Z')}\n\n"
        f"MESSAGES ({len(messages)} total):\n"
        f"{json.dumps(messages, indent=2, default=str)}\n"
    )

    pending_ctx = format_pending_context(load_pending_items())
    user_content = f"Summarise these SeaTalk messages:\n\n{payload}"
    if pending_ctx:
        user_content += f"\n\n{pending_ctx}"

    msg = _anthropic_client().messages.create(
        model=_model_name(),
        max_tokens=2048,
        system=SEATALK_SUMMARY_PROMPT,
        messages=[{"role": "user", "content": user_content}],
    )
    clean_summary, new_pending = _extract_pending_items(msg.content[0].text)
    save_pending_items(new_pending)
    return clean_summary


def _apply_seatalk_styles(html: str) -> str:
    html = re.sub(
        r"\[Group:\s*([^\]]+)\]",
        r'<span class="st-src st-src-group">&#128101; \1</span>',
        html,
    )
    html = re.sub(
        r"\[DM:\s*([^\]]+)\]",
        r'<span class="st-src st-src-dm">&#128172; \1</span>',
        html,
    )
    return html


def _build_html(summary_md: str, run_label: str, date_str: str) -> str:
    try:
        import markdown as md_lib

        body_html = md_lib.markdown(summary_md, extensions=["tables", "nl2br", "fenced_code"])
    except ImportError:
        body_html = f"<pre>{summary_md}</pre>"

    body_html = _apply_seatalk_styles(body_html)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SeaTalk Brief - {run_label}</title>
<style>
  body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#f4f6f9;color:#1a1a2e;margin:0;padding:0}}
  .wrap{{max-width:700px;margin:0 auto;padding:0 0 40px}}
  .hdr{{background:#0f172a;color:#fff;padding:20px 28px;border-radius:0 0 12px 12px}}
  .hdr h1{{margin:0;font-size:1.3rem}}
  .hdr p{{margin:4px 0 0;opacity:.65;font-size:.82rem}}
  .card{{background:#fff;border-radius:12px;padding:24px 28px;margin:16px 14px 0;box-shadow:0 1px 4px rgba(0,0,0,.08)}}
  h2{{color:#1a1a2e;border-bottom:2px solid #e9ecef;padding-bottom:.3rem;margin-top:1.2rem}}
  ul,ol{{padding-left:1.3rem}}li{{margin:.2rem 0}}
  .st-src{{display:inline-flex;align-items:center;font-size:.72rem;font-weight:700;border-radius:4px;padding:2px 7px;margin-right:5px;white-space:nowrap;vertical-align:middle}}
  .st-src-group{{background:#eff7fc;color:#0080c6;border:1px solid #bae6fd}}
  .st-src-dm{{background:#f5f3ff;color:#7c3aed;border:1px solid #ddd6fe}}
</style>
</head>
<body>
<div class="wrap">
  <div class="hdr">
    <h1>SeaTalk Brief - {run_label}</h1>
    <p>{date_str} &middot; {USER_CONFIG.get('timezone', 'Asia/Singapore')}</p>
  </div>
  <div class="card">{body_html}</div>
</div>
</body>
</html>"""


def send_email(summary_md: str, now_sgt: datetime) -> None:
    recipient = _recipient()
    if not recipient:
        raise RuntimeError("Set SEATALK_RECIPIENT_EMAIL, RECIPIENT_EMAIL, or PRIMARY_EMAIL.")

    run_label = now_sgt.strftime("%H:%M %Z")
    date_str = now_sgt.strftime("%Y-%m-%d")
    subject_name = USER_CONFIG.get("name", "User")
    subject = f"{subject_name} | SeaTalk Brief - {run_label}"
    from_email = os.environ.get("FROM_EMAIL", "assistant@example.com")
    html = _build_html(summary_md, run_label, date_str)

    if os.environ.get("SENDGRID_API_KEY"):
        try:
            import sendgrid
            from sendgrid.helpers.mail import Mail

            sg = sendgrid.SendGridAPIClient(api_key=os.environ["SENDGRID_API_KEY"])
            message = Mail(from_email=from_email, to_emails=recipient, subject=subject, html_content=html)
            sg.send(message)
            print(f"  Email sent via SendGrid -> {recipient}")
            return
        except ImportError:
            pass

    if os.environ.get("SMTP_HOST"):
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = from_email
        msg["To"] = recipient
        msg.attach(MIMEText(summary_md, "plain"))
        msg.attach(MIMEText(html, "html"))

        with smtplib.SMTP_SSL(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", 465))) as server:
            server.login(os.environ["SMTP_USER"], os.environ["SMTP_PASS"])
            server.send_message(msg)
        print(f"  Email sent via SMTP -> {recipient}")
        return

    raise RuntimeError("No email transport configured. Set SENDGRID_API_KEY or SMTP_* env vars.")


def _cache_to_redis(summary_md: str, now_sgt: datetime) -> None:
    try:
        from upstash_redis import Redis

        r = Redis(
            url=os.environ["UPSTASH_REDIS_REST_URL"],
            token=os.environ["UPSTASH_REDIS_REST_TOKEN"],
        )
        key = f"seatalk-summary:{now_sgt.strftime('%Y-%m-%d-%H%M')}"
        r.set(key, summary_md, ex=48 * 3600)
        print(f"  Cached to Redis: {key}")
    except Exception:
        pass


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate and email a SeaTalk summary.")
    parser.add_argument("--hours", type=int, default=2, help="Look-back window in hours.")
    args = parser.parse_args()

    _load_env()

    now_sgt = datetime.now(SGT)
    print(f"[seatalk_summary] {now_sgt.strftime('%Y-%m-%d %H:%M %Z')}  window={args.hours}h")

    try:
        messages, window = read_messages(args.hours)
        print(f"  Read {len(messages)} messages from CDP")
        summary = generate_summary(messages, window, now_sgt)
        print("  Summary generated")
        send_email(summary, now_sgt)
        _cache_to_redis(summary, now_sgt)
    except FileNotFoundError as exc:
        print(f"  ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
    except RuntimeError as exc:
        print(f"  ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
    except KeyError as exc:
        print(f"  ERROR: Missing environment variable {exc}.", file=sys.stderr)
        sys.exit(3)


if __name__ == "__main__":
    main()
