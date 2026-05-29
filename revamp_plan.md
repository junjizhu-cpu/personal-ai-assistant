# Revamp Plan: Generalize Daily Assistant

## Goal

Turn this project from a highly customized assistant for one person into a reusable daily-assistant tool that other team members can configure for themselves.

The end state should:

- Remove hardcoded personal names, email addresses, VIP lists, domains, and private meeting context.
- Move user-specific settings into config or environment variables.
- Keep sensitive/generated data out of git.
- Make onboarding clear through examples, templates, and setup docs.
- Preserve the existing core capabilities: Gmail/calendar briefing, action tracking, optional SeaTalk summaries, web view, and optional PDF pre-read Q&A.

## Sensitive Or Highly Customized Areas Found

### Private Generated Data

These should not be part of a reusable template and should stay ignored or be removed from the shared repo:

- `briefings/`
  - Saved daily briefings with real people, meetings, business topics, and action items.
- `.claude/state/`
  - `open-action-items.json` contains real action items and email/meeting context.
  - `daily-brief.json` contains run history and private notes.
  - `seatalk-pending-questions.json` may contain private chat follow-ups.
- `download.txt`
  - Appears to contain extracted internal deck/business content.

### User Identity And Access Control

These files contain hardcoded Shuning-specific identity, recipient, allowlist, or deployment assumptions:

- `CLAUDE.md`
- `daily-brief.md`
- `.claude/commands/daily-brief.md`
- `api/_briefing.py`
  - Hardcoded briefing recipient.
  - Hardcoded user context, VIPs, and key domains.
- `api/_session.py`
  - Hardcoded allowed viewer emails.
- `api/auth.py`
  - Hardcoded OAuth redirect domain.
  - Hardcoded allowed-account messaging.
- `api/view.py`
  - Comments/UI behavior refer to Shuning-specific authorized accounts.
- `templates/daily-brief.html`
  - Branding/title and VIP styling assumptions.

### SeaTalk Customization

These files contain hardcoded SeaTalk user identity, VIP/friend rules, key-domain groups, local paths, and macOS-specific assumptions:

- `SEATALK.md`
- `api/_seatalk.py`
- `api/seatalk_check.py`
- `scripts/seatalk_snapshot.py`
- `scripts/seatalk_summary.py`
- `scripts/seatalk_summary_dispatch.sh`
- `LaunchAgents/*.plist`
- `LaunchAgents/README.md`

Specific sensitive/custom pieces include:

- User handle/name.
- VIP contacts.
- Friend exceptions.
- Key-domain group names.
- Local Google Drive paths.
- macOS LaunchAgent scheduling.
- SeaTalk CDP setup assumptions.

### PDF Reader / Meeting Persona

The entire `pdf_reader/` folder is strongly customized around Ian Ho and internal business context:

- `pdf_reader/domain_knowledge.md`
- `pdf_reader/meeting_memory.md`
- `pdf_reader/persona_summary.md`
- `pdf_reader/system_prompt.md`
- `pdf_reader/worked_examples.md`
- `pdf_reader/anomaly_extract.py`

This folder should be treated as private/custom unless rewritten as a generic configurable module.

Sensitive/custom elements include:

- Ian Ho persona and question style.
- Internal meeting memory.
- Internal program/domain names.
- Worked examples from real business decks.
- Domain-specific acronyms and evaluation heuristics.

### Tooling, Credentials, And Setup Docs

These are useful for onboarding, but should be made generic:

- `vercel-daily-brief/.env.example`
  - Useful inventory of required APIs and credentials.
  - Currently assumes Anthropic plus SendGrid/SMTP.
- `vercel-daily-brief/setup_google_token.py`
  - Mentions signing in as Shuning.
  - Requests Drive scope even though Drive scanning is disabled elsewhere.
- `COST.md`
  - Mentions Ian and current custom task assumptions.
- `settings.local.json`
  - Contains Claude/GWS permission settings. No obvious secrets found, but should become an example or local-only file for a reusable repo.

## Recommended Target Design

### Configuration-First User Profile

Create a user-owned config file or environment-variable set for personal settings.

Possible example:

```json
{
  "user": {
    "name": "Your Name",
    "primary_email": "you@company.com",
    "timezone": "Asia/Singapore",
    "working_hours": {
      "start": "09:30",
      "end": "19:30"
    }
  },
  "briefing": {
    "recipient_email": "you@company.com",
    "allowed_viewer_emails": ["you@company.com"],
    "key_domains": ["Project A", "Project B"],
    "vip_contacts": ["manager@company.com"],
    "suppressed_categories": ["newsletters", "promotions", "routine alerts"]
  },
  "seatalk": {
    "enabled": false,
    "user_handle": "@your.handle",
    "vip_contacts": [],
    "friend_exceptions": [],
    "watch_group_keywords": []
  },
  "pdf_reader": {
    "enabled": false,
    "persona_name": null,
    "knowledge_dir": null
  }
}
```

The exact format can be decided later. The key point is that names, emails, VIPs, domains, and persona behavior should not live inside source code or project instructions.

### Template Files

Replace private/custom files with examples:

- `CLAUDE.md.example`
- `.claude/commands/daily-brief.md.example`
- `SEATALK.md.example`
- `vercel-daily-brief/.env.example`
- `config/user.example.json`
- `pdf_reader/example/`

Private files can then be generated or copied locally and ignored.

### Git Ignore Policy

Make sure these stay untracked:

```gitignore
briefings/
.claude/state/
.claude/worktrees/
download.txt
vercel-daily-brief/client_secrets.json
.env
.env.*
```

If existing generated/private files are already tracked, they will also need to be removed from the git index later.

## Phased Revamp Plan

### Phase 0: Freeze And Audit

- Keep current behavior unchanged.
- Document all sensitive/custom areas.
- Confirm which features should remain in the generic version:
  - Gmail briefing.
  - Calendar briefing.
  - Web view.
  - Email sending.
  - SeaTalk.
  - PDF Q&A.

### Phase 1: Privacy Cleanup

- Stop tracking generated/private data:
  - `briefings/`
  - `.claude/state/`
  - `download.txt`
- Replace real examples with placeholders or template data.
- Remove hardcoded personal names from docs where possible.
- Decide whether `pdf_reader/` is private-only or should become an optional template module.

### Phase 2: Config Extraction

- Introduce a user config file or environment variables for:
  - User name.
  - Primary email.
  - Recipient email.
  - Allowed viewer emails.
  - Timezone.
  - Working hours.
  - VIP list.
  - Key domains.
  - SeaTalk handle.
  - SeaTalk watch groups.
  - PDF-reader persona settings.
- Update code to read from config instead of hardcoded constants.
- Keep backwards compatibility temporarily if useful.

### Phase 3: Documentation Refresh

- Create a clean `README.md` for new users.
- Use `vercel-daily-brief/.env.example` as the source of truth for required credentials.
- Add setup guides:
  - Cloud-only Gmail/calendar briefing.
  - Optional email sending.
  - Optional SeaTalk setup.
  - Optional PDF Q&A setup.
  - Windows-specific scheduling with Task Scheduler.
  - macOS scheduling with LaunchAgents.

### Phase 4: Runtime Options

Add configuration toggles for optional features:

- `ENABLE_EMAIL_SEND`
- `ENABLE_SEATALK`
- `ENABLE_PDF_QA`
- `ENABLE_WEB_AUTH`

This lets new users start with a minimal setup:

1. Gmail read.
2. Calendar read.
3. Claude/LLM summary.
4. Redis/web view.

Then they can add email sending, SeaTalk, and PDF Q&A later.

### Phase 5: Model Provider Abstraction

Currently the runtime depends on Anthropic Claude.

To support Codex/OpenAI or other providers later:

- Wrap model calls behind a small provider interface.
- Move model names into config.
- Separate text summary, image inputs, and PDF/document processing paths.
- Document which providers support which features.

This is not required for the first generic version, but it is important if the tool should support non-Claude runtimes.

## Suggested Priority

Recommended order:

1. Fix git hygiene for generated/private files.
2. Create generic config schema.
3. Extract hardcoded user identity and recipient settings.
4. Extract VIPs and key domains.
5. Make email sending optional.
6. Make SeaTalk optional and platform-aware.
7. Decide whether PDF Q&A is private-only, template-based, or removed from the generic starter.
8. Rewrite onboarding docs around the minimal path first.

## Notes

- `vercel-daily-brief/.env.example` is useful and should be kept as a central onboarding artifact.
- The current project is safest to productize by starting with the Gmail/calendar daily briefing first.
- SeaTalk and PDF Q&A are the most customized and should be optional modules.
- `CLAUDE.md` is special for Claude Code-style workflows, so if it remains in the root it should be generic and should point users to their own local/private config.
