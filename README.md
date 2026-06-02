# Daily Assistant

A configurable daily assistant for Gmail, Google Calendar, action tracking, and a web briefing view.

The generic MVP reads recent Gmail messages and upcoming Calendar events, asks a configured LLM to produce a prioritized daily briefing, stores the result in Redis, and serves it through Vercel API routes.

## What It Does

- Reads Gmail messages from the last review window.
- Reads Google Calendar events for today and tomorrow.
- Produces a prioritized briefing with schedule, replies, risks, and suggested next steps.
- Tracks open action items in Redis.
- Serves a browser view at `/api/view`.
- Can be triggered by Vercel cron or manually through `/api/trigger`.
- Optionally sends the briefing by email.
- Optionally includes SeaTalk snapshots after local setup.

PDF Q&A and private persona-style pre-read workflows were removed from the generic MVP.

## Core Files

| Path | Purpose |
|---|---|
| `api/_briefing.py` | Main Gmail/Calendar briefing pipeline |
| `api/_config.py` | Config loader for JSON config and env overrides |
| `config/user.example.json` | User-owned config template |
| `vercel-daily-brief/.env.example` | Required and optional environment variables |
| `api/view.py` | Stored briefing web view |
| `api/cron.py` | Vercel cron entrypoint |
| `api/trigger.py` | Manual trigger endpoint |
| `api/action_items.py` | Action item API |
| `SEATALK.md` | Optional SeaTalk module notes |

## Minimal Setup

1. Install Python dependencies:

   ```bash
   pip install -r requirements.txt
   ```

2. Create your user config:

   ```bash
   cp config/user.example.json config/user.json
   ```

   Edit `config/user.json` with your own name, email, timezone, VIP contacts, and key domains.

3. Prepare environment variables from:

   ```text
   vercel-daily-brief/.env.example
   ```

   The minimum useful set is:

   ```env
   GOOGLE_CLIENT_ID=...
   GOOGLE_CLIENT_SECRET=...
   GOOGLE_REFRESH_TOKEN=...
   GOOGLE_REDIRECT_URI=https://your-app.vercel.app/api/auth

   COMPASS_BASE_URL=https://compass.llm.shopee.io/compass-api/v1
   COMPASS_API_KEY=...
   BRIEFING_MODELS=compass-max,claude-haiku-4-5-20251001,claude-sonnet-4-6

   UPSTASH_REDIS_REST_URL=...
   UPSTASH_REDIS_REST_TOKEN=...

   SESSION_SECRET=...
   CRON_SECRET=...
   TRIGGER_SECRET=...
   ```

4. Generate a Google refresh token:

   ```bash
   cd vercel-daily-brief
   python setup_google_token.py
   ```

5. Deploy on Vercel or run locally with equivalent env vars.

## Model Selection

Models are tried in order from `BRIEFING_MODELS`.

Default:

```env
BRIEFING_MODELS=compass-max,claude-haiku-4-5-20251001,claude-sonnet-4-6
```

Routing behavior:

- `claude-*` model IDs use the Anthropic messages client.
- When `COMPASS_API_KEY` is set, Claude models are called through the Compass Anthropic-compatible gateway.
- Other model IDs, such as `compass-max` or `Qwen3-Next-80B-A3B-Thinking`, use the Compass OpenAI-compatible chat completions endpoint.
- `ANTHROPIC_API_KEY` is only needed if you want direct Anthropic fallback without Compass.

Example with Qwen first:

```env
BRIEFING_MODELS=Qwen3-Next-80B-A3B-Thinking,compass-max,claude-haiku-4-5-20251001
```

## Optional Features

### Email Sending

Email sending is off by default:

```env
ENABLE_EMAIL_SEND=false
```

To enable it, set `ENABLE_EMAIL_SEND=true` and configure either SendGrid or SMTP variables from `.env.example`.

### SeaTalk

SeaTalk is optional and not part of the minimal setup:

```env
ENABLE_SEATALK=false
```

See `SEATALK.md` and `LaunchAgents/README.md` for local setup notes. macOS LaunchAgents are examples only; Windows users should use Task Scheduler or a PowerShell wrapper.

## Generated And Private Data

These should stay local and untracked:

- `briefings/`
- `.claude/state/`
- `.claude/worktrees/`
- `download.txt`
- `config/user.json`
- `.env` and `.env.*`

## Manual Trigger

After deployment, the manual trigger route is:

```text
/api/trigger?token=<TRIGGER_SECRET>
```

The stored briefing view is:

```text
/api/view?date=YYYY-MM-DD
```

## Notes For Contributors

- Keep user identity, VIP contacts, key domains, local paths, and credentials in config or env vars.
- Do not commit generated briefings, local state, OAuth secrets, raw SeaTalk exports, or private action items.
- Keep SeaTalk and email delivery optional.
- Do not reintroduce PDF Q&A or person-specific persona workflows into the generic MVP.
