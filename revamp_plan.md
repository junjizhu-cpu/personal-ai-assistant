# Revamp Plan: Generalize Daily Assistant

## Goal

Turn this project from a highly customized assistant for one person into a reusable daily-assistant tool that other team members can configure for themselves.

The end state should:

- Remove hardcoded personal names, email addresses, VIP lists, domains, and private meeting context.
- Move user-specific settings into config or environment variables.
- Keep sensitive/generated data out of git.
- Make onboarding clear through examples, templates, and setup docs.
- Preserve the existing core capabilities: Gmail/calendar briefing, action tracking, optional SeaTalk summaries, and web view.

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

Phase 0 decision:

- Generic version does not need the PDF Q&A feature.
- Keep `pdf_reader/domain_knowledge.md` as shared team business-domain knowledge, after removing Ian/Ian Ho references, comments, and person-specific opinions.
- Also preserve the useful `Domain Glossary` section at the end of `pdf_reader/system_prompt.md`, after sanitizing it and moving it into the shared domain-knowledge material.
- Remove or private-archive the Ian-specific PDF Q&A persona, meeting memory, worked examples, anomaly extractor, API endpoint, and UI tab.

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
  - PDF Q&A, for removal/private archive only.

#### Phase 0 Scope Decision

Generic version should keep:

- Gmail briefing.
- Calendar briefing.
- Web view.
- Action item tracking.
- Shared business-domain knowledge.
- Optional SeaTalk support, only after it becomes configurable and platform-aware.

Generic version does not need:

- PDF Q&A generation.
- Ian Ho persona/question-prediction workflow.
- Ian-specific meeting memory.
- Ian-specific worked examples.
- Hardcoded Shuning identity, VIPs, allowed accounts, or key domains.
- Generated briefing history or local assistant state.

Reusable domain context to preserve:

- Keep `pdf_reader/domain_knowledge.md`, after sanitizing Ian/Ian Ho references and person-specific comments.
- Preserve the useful `Domain Glossary` section from the end of `pdf_reader/system_prompt.md`, after sanitizing and moving it into shared domain knowledge.

#### Phase 0 File Decision Table

| Path | Decision | Notes |
|---|---|---|
| `CLAUDE.md` | `KEEP_BUT_GENERALIZE` | Root assistant instructions are useful, but must remove Shuning-specific account, VIP, domain, and workflow assumptions. |
| `daily-brief.md` | `MERGED_REMOVE_DUPLICATE` | Merged into `.claude/commands/daily-brief.md` so the repo has one daily-brief workflow source. |
| `.claude/commands/daily-brief.md` | `KEEP_CANONICAL_GENERIC` | Kept because it powers the slash-command workflow; rewritten to use config-driven language instead of hardcoded user/VIP/domain rules. |
| `.claude/state/` | `PRIVATE_LOCAL_ONLY` | Contains real briefing state, open action items, and pending questions. Ignore/remove from shared repo. |
| `.claude/worktrees/` | `PRIVATE_LOCAL_ONLY` | Local tool/runtime data. Ignore/remove from shared repo. |
| `.claude/launch.json` | `REVIEW` | Likely project/tool config. Keep only if generic and safe. |
| `settings.local.json` | `PRIVATE_OR_EXAMPLE` | Contains local Claude/GWS permissions. Convert to example or ignore. |
| `briefings/` | `PRIVATE_LOCAL_ONLY` | Generated real daily briefings. Should be ignored and removed from shared tracking. |
| `download.txt` | `PRIVATE_LOCAL_ONLY` | Appears to contain extracted internal deck/business content. Remove from generic repo. |
| `COST.md` | `KEEP_BUT_GENERALIZE` | Useful conceptually, but remove Ian-specific PDF Q&A assumptions or rewrite around generic features. |
| `SEATALK.md` | `OPTIONAL_MODULE_GENERALIZE` | Keep only if SeaTalk remains supported; remove Shuning/VIP/friend/path assumptions. |
| `requirements.txt` | `KEEP_BUT_REVIEW` | Remove dependencies only after features are removed. `anthropic` still needed unless model provider changes. |
| `vercel.json` | `KEEP_BUT_UPDATE_LATER` | Remove `api/pdf_qa.py` function when PDF Q&A is removed. |
| `vercel-daily-brief/.env.example` | `KEEP_BUT_EXPAND` | Useful onboarding artifact; update to include generic user config and optional feature flags. |
| `vercel-daily-brief/setup_google_token.py` | `KEEP_BUT_GENERALIZE` | Remove Shuning-specific instruction; review whether Drive scope is still needed. |
| `api/_briefing.py` | `KEEP_BUT_GENERALIZE` | Core pipeline. Extract recipient, user identity, VIPs, key domains, feature flags, and remove PDF Q&A path. |
| `api/_session.py` | `KEEP_BUT_GENERALIZE` | Allowed emails should come from config/env, not hardcoded Shuning accounts. |
| `api/auth.py` | `KEEP_BUT_GENERALIZE` | OAuth redirect URI and access-denied text should be configurable. |
| `api/view.py` | `KEEP_BUT_GENERALIZE` | Remove PDF Q&A tab if PDF Q&A is out; remove Shuning-specific copy/comments. |
| `api/action_items.py` | `KEEP_AS_CORE` | Generic enough conceptually; review naming/state storage later. |
| `api/cron.py` | `KEEP_AS_CORE` | Generic Vercel cron entrypoint. |
| `api/trigger.py` | `KEEP_AS_CORE` | Generic manual trigger endpoint. |
| `api/seatalk_check.py` | `OPTIONAL_MODULE_GENERALIZE` | Keep only if SeaTalk is supported; prompt/config assumptions need extraction. |
| `api/_seatalk.py` | `OPTIONAL_MODULE_GENERALIZE` | Hardcoded user, VIPs, friends, key domains, and pending-reply rules need config extraction. |
| `api/_pdf_reader.py` | `REMOVE_FROM_GENERIC` | Part of PDF Q&A feature, not needed in generic version. |
| `api/pdf_qa.py` | `REMOVE_FROM_GENERIC` | PDF Q&A API endpoint, not needed in generic version. |
| `pdf_reader/domain_knowledge.md` | `KEEP_BUT_SANITIZE` | Keep shared business-unit/domain explanations; remove Ian/person-specific comments. |
| `pdf_reader/system_prompt.md` | `PARTIAL_KEEP` | Preserve only the final `Domain Glossary` section after sanitization; remove PDF Q&A system prompt. |
| `pdf_reader/meeting_memory.md` | `REMOVE_OR_PRIVATE_ARCHIVE` | Ian-specific recurring concerns and meeting memory. |
| `pdf_reader/persona_summary.md` | `REMOVE_OR_PRIVATE_ARCHIVE` | Sensitive Ian Ho persona profile. |
| `pdf_reader/worked_examples.md` | `REMOVE_OR_PRIVATE_ARCHIVE` | Ian-specific question examples and internal deck examples. |
| `pdf_reader/anomaly_extract.py` | `REMOVE_FROM_GENERIC` | Supports PDF Q&A/anomaly workflow; not needed if PDF Q&A is out. |
| `scripts/sync_action_items.py` | `KEEP_BUT_REVIEW` | Useful if local action-item state remains; may need config path cleanup. |
| `scripts/seatalk_snapshot.py` | `OPTIONAL_MODULE_GENERALIZE` | Keep only if SeaTalk remains; remove hardcoded paths and key-domain groups. |
| `scripts/seatalk_summary.py` | `OPTIONAL_MODULE_GENERALIZE` | Keep only if SeaTalk remains; remove hardcoded recipient/user/VIP/friend/domain assumptions. |
| `scripts/seatalk_summary_dispatch.sh` | `OPTIONAL_MODULE_REPLACE_FOR_WINDOWS` | macOS/shell-oriented; Windows users need Task Scheduler or PowerShell alternative. |
| `LaunchAgents/*.plist` | `OPTIONAL_MAC_ONLY_TEMPLATE` | macOS-only scheduling; convert to examples with placeholders if retained. |
| `LaunchAgents/README.md` | `OPTIONAL_MAC_ONLY_GENERALIZE` | Remove Shuning local paths and make macOS-specific setup optional. |
| `templates/daily-brief.html` | `KEEP_BUT_GENERALIZE` | Remove Shuning title/branding; keep reusable styling if still used. |

#### Phase 0 Dependency Notes

PDF Q&A removal touches multiple runtime surfaces:

- `api/_briefing.py` imports `_pdf_reader` and calls `_run_pdf_qa`.
- `api/view.py` contains the pre-read / PDF Q&A UI and calls `/api/pdf_qa`.
- `vercel.json` registers `api/pdf_qa.py`.
- `COST.md` discusses PDF Q&A cost.
- `pdf_reader/` contains both removable private persona content and reusable domain glossary content.

SeaTalk is optional but currently deeply personalized:

- Prompts assume Shuning as the user.
- VIP and friend lists are hardcoded.
- Key-domain group names are hardcoded.
- macOS paths and LaunchAgents are assumed.
- Windows support requires separate scheduling guidance.

#### Phase 0 Immediate Next Checklist

Before changing original source files:

- SeaTalk is not part of the generic MVP. Keep it as an optional later module.
- Email sending should be optional first, not required for the initial generic MVP.
- Config style should be JSON config plus environment variables:
  - JSON config for user preferences such as name, timezone, recipient, VIPs, and key domains.
  - Environment variables for secrets and deployment settings.
- Merge `daily-brief.md` and `.claude/commands/daily-brief.md` into one command/workflow source. Completed by keeping `.claude/commands/daily-brief.md` as canonical and removing the root duplicate.
- Sanitized shared business knowledge should follow the proposed `knowledge/domain_knowledge.md` structure.
- Existing private files already tracked by git should be removed from the git index during Phase 1, without deleting local working copies.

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
  - Windows-specific scheduling with Task Scheduler.
  - macOS scheduling with LaunchAgents.

### Phase 4: Runtime Options

Add configuration toggles for optional features:

- `ENABLE_EMAIL_SEND`
- `ENABLE_SEATALK`
- `ENABLE_WEB_AUTH`

This lets new users start with a minimal setup:

1. Gmail read.
2. Calendar read.
3. Claude/LLM summary.
4. Redis/web view.

Then they can add email sending and SeaTalk later.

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
7. Keep PDF Q&A private/removed from the generic starter.
8. Rewrite onboarding docs around the minimal path first.

## Notes

- `vercel-daily-brief/.env.example` is useful and should be kept as a central onboarding artifact.
- The current project is safest to productize by starting with the Gmail/calendar daily briefing first.
- SeaTalk is the most customized remaining optional module; PDF Q&A has been removed from the generic MVP.
- `CLAUDE.md` is special for Claude Code-style workflows, so if it remains in the root it should be generic and should point users to their own local/private config.
