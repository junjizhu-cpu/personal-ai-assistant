# Daily Assistant Cost Plan

This document estimates the operating cost for the generic daily assistant after removing the PDF Q&A feature.

Prices are estimates. Check the official provider pages before making budget decisions:

- Compass LLM: check the internal Compass owner or company docs for quota and chargeback policy.
- Anthropic API pricing: https://platform.claude.com/docs/en/about-claude/pricing
- Vercel pricing: https://vercel.com/pricing
- Upstash pricing: https://upstash.com/pricing

## Current Cost Per Daily Run

The generic MVP now makes one main LLM call per run:

| Call | What it does | Typical input | Typical output | Estimated cost |
|---|---|---:|---:|---:|
| Daily briefing with a company gateway model, such as Compass Max (`compass-max`), Qwen3, or Claude via Compass | Reads Gmail summaries, calendar events, optional action-item state, optional SeaTalk snapshot, then writes briefing markdown | 15k-25k tokens | 2k-4k tokens | Internal/company pricing |
| Daily briefing with Claude Sonnet 4.6 | Reads Gmail summaries, calendar events, optional action-item state, optional SeaTalk snapshot, then writes briefing markdown | 15k-25k tokens | 2k-4k tokens | ~$0.08-$0.14 |
| Daily briefing with Claude Haiku 4.5 | Same task, cheaper model | 15k-25k tokens | 2k-4k tokens | ~$0.03-$0.05 |
| Gmail / Calendar API | Read-only email and calendar fetch | n/a | n/a | Usually free within Google quota |
| Upstash Redis | Store briefing, action items, locks, optional SeaTalk state | n/a | n/a | Usually free or low-cost at small usage |
| Vercel | Serve API routes and web view | n/a | n/a | Usually free or low-cost at small usage |
| Optional email delivery | Send brief by SendGrid or SMTP when enabled | n/a | n/a | Depends on provider plan |

Based on the current model defaults, the first successful configured model handles the run. The generic default tries Compass Max first, then Claude Haiku, then Claude Sonnet. Users can put any company-supported model ID before or after `compass-max`. If the company gateway is unavailable or not configured, expect the cost of the first successful direct Claude fallback.

## Monthly Estimate

Assuming one run per day:

| Model route | 22 working days | 30 calendar days |
|---|---:|---:|
| Compass Max primary | Check internal pricing | Check internal pricing |
| Sonnet 4.6 primary | ~$1.75-$3.10 | ~$2.40-$4.20 |
| Haiku 4.5 primary | ~$0.65-$1.10 | ~$0.90-$1.50 |

These estimates exclude unusual retries, very large email payloads, unusually large SeaTalk snapshots, and paid provider tiers.

## What Changed After Removing PDF Q&A

Removed from the generic MVP:

- Native PDF reading.
- Persona-style Q&A generation.
- Large PDF-specific prompt context.
- PDF attachment metadata storage for the web Q&A tab.

The old PDF Q&A path was the main cost driver because it could send tens of thousands of extra input tokens per run. After removal, the expected LLM cost is mostly the single daily briefing request.

## Cost Drivers That Remain

The remaining cost depends mainly on:

- Number of Gmail messages included in the prompt.
- Whether full email bodies or image attachments are included for key-domain messages.
- Number of calendar events.
- Size of the open action-item list.
- Whether SeaTalk is enabled and how large the snapshot is.
- Chosen model route: Compass uses internal pricing; Sonnet costs more than Haiku.
- Retries after model/API failures.

## Recommended Model Routing

| Task | Recommended model | Reason |
|---|---|---|
| Daily Gmail/calendar briefing | A company-preferred gateway model first, then Haiku 4.5 and Sonnet 4.6 as fallbacks | The task is mostly triage, summarization, and prioritization |
| Complex high-stakes briefing review | Sonnet 4.6 | Better reasoning when context is ambiguous or sensitive |
| Optional SeaTalk-heavy summary | Haiku 4.5 or Sonnet 4.6 depending on quality needs | Cost scales with snapshot size |

For the company-preferred default, set:

```env
BRIEFING_MODELS=compass-max,claude-haiku-4-5-20251001,claude-sonnet-4-6
```

To try another company-supported model first, put that model ID at the front:

```env
BRIEFING_MODELS=Qwen3-Next-80B-A3B-Thinking,compass-max,claude-haiku-4-5-20251001
```

For Claude-only lowest cost, set:

```env
BRIEFING_MODELS=claude-haiku-4-5-20251001,claude-sonnet-4-6
```

For highest quality, keep Sonnet first:

```env
BRIEFING_MODELS=claude-sonnet-4-6,claude-haiku-4-5-20251001
```

## Cost Controls

Recommended safeguards:

1. Keep the Gmail fetch limit modest.
2. Fetch full email bodies only for configured key-domain or pre-read-like messages.
3. Keep SeaTalk disabled unless needed.
4. Keep email sending disabled unless needed.
5. Use Redis run locks to avoid duplicate cron/trigger runs.
6. Put Compass first when company quota or chargeback makes it preferred.
7. Put Haiku first in `BRIEFING_MODELS` for Claude-only cost-sensitive deployments.
8. Review token usage in the active provider console after real runs and update this estimate.

## Provider Notes

- Company gateway models are called through Compass using the matching SDK shape. `claude-*` model IDs use the Anthropic messages client, preferring `COMPASS_API_KEY`/`COMPASS_BASE_URL` and falling back to direct `ANTHROPIC_API_KEY` only if no Compass key is set. All other model IDs in `BRIEFING_MODELS` use the OpenAI-compatible chat completions client. The company OpenAI-compatible path is text-only in this implementation; Claude/Anthropic-compatible calls still support the existing image attachment path.
- Anthropic charges per input and output token. As of the pricing page checked during this cleanup, Claude Sonnet 4.6 is listed at $3 per million input tokens and $15 per million output tokens, while Claude Haiku 4.5 is listed at $1 per million input tokens and $5 per million output tokens.
- Google Gmail and Calendar APIs are usually free for this usage pattern, subject to Google quota and Workspace policies.
- Vercel and Upstash should remain free or low-cost for a small personal/team assistant, but production/team usage should check provider limits.
- SendGrid or SMTP is optional. The assistant can store and serve briefings without sending email.
