# SeaTalk Integration Instructions

## Purpose

SeaTalk support is an optional local module. It can read SeaTalk Desktop messages as an additional signal for the daily assistant, alongside Gmail and Google Calendar.

The generic MVP does not require SeaTalk. Enable it only after the user has configured their own local SeaTalk reader, watched groups, user handle, and delivery preferences.

## How SeaTalk Messages Are Read

SeaTalk is an Electron app. The current integration assumes messages are read locally through Chrome DevTools Protocol (CDP), using a separate `use-seatalk` style reader. There is no public API in this project.

Expected local setup:

- SeaTalk Desktop is running locally.
- Remote debugging is enabled on the configured CDP port.
- `SEATALK_SKILL_ROOT` points to the local SeaTalk reader repo.
- The local reader can return recent messages as JSON.

This integration should remain read-only by default.

## Data Windows

Suggested windows:

| Run | Window | Purpose |
|---|---|---|
| Morning daily brief | Last 24 hours | Optional snapshot passed into the daily briefing |
| Midday summary | Last 2-3 hours | Optional standalone summary |
| Afternoon summary | Last 2-4 hours | Optional standalone summary |

Schedules are examples only. Configure them for the user's working hours and operating system.

## Scanning Scope

Only read conversations that the user explicitly configures. Recommended filters:

1. Direct messages involving the configured user.
2. Groups where the configured user is mentioned.
3. Groups matching configured watch keywords.
4. Groups or messages involving configured VIP contacts.

All other conversations should be skipped.

Do not leave group scanning broad in production. Populate `SEATALK_WATCH_GROUPS`, `SEATALK_USER_HANDLE`, `SEATALK_VIP_CONTACTS`, and `SEATALK_WATCH_KEYWORDS` with user-owned values.

## Triage Rules

Use these generic rules after the scanning scope is applied.

### P0: Act Today

A message is P0 when any of these are true:

- It contains a direct ask, deadline, escalation, blocker, approval, or decision need for the configured user.
- It mentions the configured user and needs action today.
- It comes from a configured VIP and contains a concrete ask.
- It is in a configured watch group and creates an action or risk.
- It replies to a substantive ask that the configured user started.

### P1: Handle Soon

A message is P1 when it is important but not P0:

- A direct message from a colleague.
- A reply in a thread where the configured user participated.
- A message about a meeting, deliverable, review, approval, or deadline without same-day urgency.

### P2: Track Or FYI

A message is P2 when it is informational, low urgency, or no action is required.

Suppress automated bot notifications, reaction-only messages, recurring routine reports, and system join/leave messages unless they contain a new risk, direct ask, deadline, or decision.

## Waiting For Reply

When processing threads, detect cases where the configured user's latest message is a substantive ask and no one has replied after it.

Track these as pending items only when the message is a real question, request, escalation, or assignment. Do not track casual acknowledgements such as "ok", "noted", "thanks", or emoji-only replies.

Pending items should be stored in generated local state or Redis, not committed to git.

## Formatting Rules

Use markdown only, not HTML tags.

Recommended daily-brief section:

```markdown
## SeaTalk Activity

### Waiting For Reply
- **[Group/DM: Name]** What the configured user asked - pending since HH:MM

### P0 - Act now
- **[Group/DM: Name]** **Sender** - what was said - suggested action

### P1 - Handle soon
- **[Group/DM: Name]** **Sender** - what was said - suggested action

### P2 - FYI
- **[Group/DM: Name]** Brief bullet only
```

Omit empty sections. If there are no P0 or P1 items, say that directly.

## Environment Variables

| Variable | Purpose |
|---|---|
| `ENABLE_SEATALK` | Set to `true` to include SeaTalk in the daily assistant |
| `SEATALK_SKILL_ROOT` | Path to the local SeaTalk reader repo |
| `SEATALK_USER_HANDLE` | Configured user's SeaTalk handle or mention text |
| `SEATALK_WATCH_GROUPS` | Comma-separated group IDs or names to include |
| `SEATALK_WATCH_KEYWORDS` | Comma-separated keywords for group/message filtering |
| `SEATALK_VIP_CONTACTS` | Comma-separated VIP names or identifiers |
| `SEATALK_FRIEND_EXCEPTIONS` | Optional comma-separated names that should not be auto-prioritized |
| `SEATALK_ALLOW_SEND` | Must be `true` before any outbound SeaTalk sending is allowed |
| `UPSTASH_REDIS_REST_URL` | Redis snapshot handoff to the cloud app |
| `UPSTASH_REDIS_REST_TOKEN` | Redis auth token |

LLM and email delivery use the same environment variables as the main daily assistant.

## Local Scripts

| Script | Purpose |
|---|---|
| `scripts/seatalk_snapshot.py` | Reads recent SeaTalk messages locally and pushes a Redis snapshot |
| `scripts/seatalk_summary.py` | Optional local standalone SeaTalk summary |
| `scripts/seatalk_summary_dispatch.sh` | macOS shell wrapper for scheduled summary windows |

## LaunchAgents

`LaunchAgents/` contains macOS examples only. They use placeholder paths and must be copied, edited, and installed by each user. Windows users should use Task Scheduler or a PowerShell wrapper instead.

## Guardrails

- Read-only by default.
- Never send SeaTalk messages unless the user explicitly asks and `SEATALK_ALLOW_SEND=true`.
- Never commit raw SeaTalk exports, generated summaries, pending-question state, local paths, or user-specific watch lists.
- If SeaTalk is unavailable, state that clearly and continue the daily briefing without it.
