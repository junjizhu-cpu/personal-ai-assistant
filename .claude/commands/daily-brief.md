---
description: Generate a read-only daily briefing from the configured user's Gmail and calendar. Use only when the user explicitly invokes /daily-brief or directly asks for an inbox plus calendar briefing.
argument-hint: "[optional date override, focus area, or custom time window]"
---

# Daily Brief

Run a read-only daily briefing for the configured user.

## Invocation Notes

Optional user arguments:

- `$ARGUMENTS`
- Treat arguments as optional instructions such as a date override, focus area, or custom review window.
- If the user gives an explicit date range or scope in the conversation, that overrides the default lookback window.

## Non-Negotiable Constraints

- Never send or modify email.
- Never modify calendar events.
- Never archive, delete, move, label, snooze, or mark messages.
- Never fabricate access, findings, dates, or tool results.
- If Gmail or calendar tools are not available, say so clearly and stop.
- Do not access Google Drive unless the project owner explicitly re-enables Drive support.
- Do not call the removed PDF Q&A route or persona workflow.

## Configuration

Use project configuration instead of hardcoded personal details.

Primary config sources:

- `config/user.json` for local user settings.
- `config/user.example.json` as the template for new users.
- Environment variables for secrets and deployment-only settings.

Expected settings include:

- User name and primary email.
- Timezone.
- Working hours.
- Briefing recipient.
- Allowed viewer emails.
- Key domains or focus areas.
- VIP contacts.
- Suppressed categories.
- Feature flags such as email sending and SeaTalk.

If a setting is missing, use a safe generic default and state the assumption.

## Required Scope

- Gmail scope: configured work Gmail only.
- Calendar scope: configured work calendar only.
- Default timezone: configured timezone, falling back to `Asia/Singapore`.
- Default lookback: past 24 hours from time of run.
- Saved briefings: `briefings/YYYY-MM-DD HH:mm.md`.
- Local state: `.claude/state/daily-brief.json` and `.claude/state/open-action-items.json`.

`briefings/` and `.claude/state/` are local/generated data and should not be committed.

## Step 1: Determine The Review Window

1. Default to the past 24 hours from the current time in the configured timezone.
2. Read `.claude/state/daily-brief.json` only to support delta comparison and checkpoint updates.
3. Apply any user-provided date, focus, or scope override.
4. State the effective review window near the top of the briefing.

Example:

```text
Review window: 2026-05-26 08:30 SGT -> 2026-05-27 08:30 SGT
```

## Step 2: Collect Email Signals

Review new and newly relevant email activity inside the effective review window.

Prioritize messages and threads that match one or more of these signals:

- The configured user is in `To:` rather than only `Cc:`.
- The configured user is directly addressed by name.
- The message includes a direct ask, question, requested review, approval, confirmation, or deadline.
- The sender is in the configured VIP list.
- The subject or body matches a configured key domain or focus area.
- The thread likely needs a reply within the next 2 business days.
- The message materially changes risk, ownership, timing, or expectations.

Suppress these unless they introduce a real action, risk, deadline, or decision:

- Newsletters.
- Promotions.
- Receipts.
- Routine automated alerts.
- Repeated daily reports.
- Routine calendar notifications.

Email handling rules:

- Dedupe threads so the briefing is not noisy.
- Use thread context when the latest message alone is ambiguous.
- Check whether the configured user has already replied before labeling something as awaiting reply.
- If reply status cannot be confirmed, say `reply status unclear`.
- Prefer concrete output: sender, subject, due date, requested action, and why it matters.

## Step 3: Collect Calendar Signals

Review the configured work calendar for:

- Today's meetings.
- All-day events.
- After-hours meetings.
- Tomorrow's first meeting, if prep today would help.

Prioritize meetings that match one or more of these signals:

- The title or description matches a configured key domain or focus area.
- The configured user has accepted and is expected to present, decide, approve, review, or provide an update.
- A configured VIP is organizer, attendee, or active participant.
- External participants are involved.
- The title signals a review, decision, escalation, interview, travel, contract, hiring, or action item.
- A pre-read, deck, document, or deliverable appears necessary.

Meeting handling rules:

- Always check RSVP status where available.
- If the configured user declined or has not responded, note the RSVP status and avoid generating prep recommendations unless the user specifically asks.
- Do not flag meeting overlaps or transit buffers by default.
- Distinguish confirmed facts from inferred prep needs.

## Step 4: Classify Priority

Apply these rules to both emails and meetings.

### P0

Act today.

- Due today or blocking progress today.
- Direct ask to the configured user from a configured VIP.
- Related to a configured key domain and needs action soon.
- Meeting today needs prep soon and the configured user accepted.
- Travel, interview, contract, approval, or escalation issue that can block progress.

### P1

Handle soon.

- Likely needs a reply within 48 hours.
- Important meeting tomorrow that needs prep today.
- Follow-up with meaningful downside if delayed.
- Medium-term risk, dependency, or unresolved ownership issue.
- VIP involvement that is relevant but not P0.

### P2

Track, can wait.

- Useful context but not urgent.
- Informational update with mild action value.
- Lower-risk follow-up.
- Item can wait beyond the next 2 business days.

## Step 5: Optional SeaTalk Section

SeaTalk is not part of the generic MVP. Include SeaTalk only when the feature flag is enabled and a snapshot is available.

If enabled:

- Follow the generic guidance in `SEATALK.md`.
- Use configured user handle, VIP contacts, friend exceptions, and watch groups.
- If the snapshot is unavailable, note that SeaTalk data is unavailable and continue the briefing.

If disabled:

- Do not include a SeaTalk section.
- Do not treat missing SeaTalk data as an error.

## Step 6: Produce The Briefing

The briefing should be crisp, action-oriented, and easy to skim.

Use this structure:

### 1. Executive Brief

Write 2 to 4 sentences that answer:

- What matters most today.
- The single biggest risk.
- The most important reply, decision, or prep item.

### 2. Prioritized Checklist

Use checkboxes grouped by priority:

- `P0`
- `P1`
- `P2`

Each item should be phrased as an action, not just an observation.

### 3. Open Action Items

Always render this section.

Load `.claude/state/open-action-items.json`. Display every item where `done: false` as a color-coded table, sorted by urgency.

Color coding rule:

- `Chase now`: ETA is today or overdue, or no ETA and urgency is `high`.
- `Chase soon`: ETA is 1 to 3 days away.
- `Watch`: ETA is 4 to 7 days away.
- `Can wait`: ETA is 8 or more days away.
- `When possible`: no ETA and urgency is `low`, `medium`, or `null`.

Table format:

```markdown
## Open Action Items

| Status | Action | Source | ETA | Chase? |
|---|---|---|---|---|
| Chase now | [action text] | Email: [thread] | overdue / today | Chase now |
| Chase soon | [action text] | Email: [thread] | May 29 (2 days) | Chase soon |
| Watch | [action text] | Calendar: [meeting] | Jun 5 (9 days) | Watch |
| When possible | [action text] | Manual | - | When possible |
```

If the file does not exist or has no open items, write:

```text
No open action items.
```

When adding a new local action item, use this schema:

```json
{
  "id": "unique-kebab-slug",
  "source": "email subject, calendar event, or manual note",
  "source_type": "email | calendar | seatalk | manual",
  "date_identified": "YYYY-MM-DD",
  "action": "one-sentence description of what the configured user needs to do",
  "eta": "YYYY-MM-DD or null",
  "urgency": "high | medium | low | null",
  "done": false
}
```

### 4. Today's Schedule

Use a markdown table with these columns:

- Time.
- Meeting.
- Why it matters.
- Prep or owner note.

### 5. Meeting Prep

Include this section when important meetings exist today.

For each important meeting:

- Meeting name and time.
- Why it matters.
- Known prep material or context from email/calendar.
- Action items or open questions.
- `No pre-read found in the review window` if nothing relevant was found.

Skip this section only if no important meetings exist today.

### 6. Action Sections

Include these sections when relevant:

- `What matters today`
- `What can wait`
- `What to reply to`
- `Follow-ups`
- `Risks / watchouts`
- `Suggested priorities`
- `Prep needed for meetings`
- `Short reply suggestions`

Rules:

- Keep bullets tight and explicit.
- Use dates and times in the configured timezone.
- Distinguish facts from inference.
- Note uncertainty plainly.
- For reply suggestions, provide short suggested responses or talking points unless the user explicitly asks for a full draft.

## Step 7: Delta Comparison

Before saving, check whether this is a refresh run.

If a previous briefing exists and was completed more than 1 hour ago, compare it with the new briefing and insert a `What Changed Since Last Brief` section immediately after the Executive Brief.

Only include changes that are real and useful, such as:

- New direct asks.
- VIP replies.
- Meeting additions, cancellations, or reschedules.
- New deadlines.
- Material change in risk, owner, or timing.

If the last briefing was less than 1 hour ago, or no previous briefing file exists, skip this step.

## Step 8: Save And Sync State

After producing the briefing:

1. Ensure `briefings/` exists.
2. Save the briefing to `briefings/YYYY-MM-DD HH:mm.md` using the configured timezone.
3. Include metadata in the saved file:
   - generated timestamp
   - effective review window
   - explicit user override, if any
4. Update `.claude/state/daily-brief.json` only after the save succeeds.
5. If action-item sync is configured, run:

```bash
python scripts/sync_action_items.py
```

If sync fails because local environment variables are not set, note it but do not block the briefing output.

Recommended checkpoint update:

- `last_briefing_at`: current timestamp in configured timezone.
- `last_successful_run_at`: current timestamp in configured timezone.
- `last_briefing_file`: saved markdown path.

## Step 9: End-State Quality Check

Before finishing, verify that the briefing answers:

- What must the configured user do today?
- Who needs a reply?
- Which meetings matter?
- What needs prep?
- What is risky or slipping?
- What can safely wait?
- Is the Open Action Items table complete and correctly sorted?

If any answer is missing and the source tools could answer it, check once more before concluding.
