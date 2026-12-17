# Scoring

`score = Σ weight × signal / Σ weights × 100`. Each signal is 0 to 1, so the score is 0 to 100.

| Signal | How it's measured | first | early | rising | top |
|---|---|---|---|---|---|
| fresh | `1 − hours / max_hours` | 30 | 25 | 20 | 15 |
| competition | proposals tier: <5 → 1, 5–10 → .75, 10–15 → .45, 15–20 → .25, 20–50 → .1, 50+ → 0. +.1 if interviewing and invites are both 0. Unknown → .5 | 25 | 20 | 15 | 10 |
| client | verified +.3, spent > 0 +.2, hire rate ≥ 50% +.2, rating ≥ 4.5 +.15, new client +.15 (only with a clear post of 300+ characters and not in `avoid_countries`); client in `avoid_countries` −.3; low spend per hire −.3 | 15 | 15 | 20 | 20 |
| fit | half from the job's skill tags, half from its title. Each matching word counts 1 (generic words like "ai", "api", "automation" count .5); 2 points fills each half. Synonyms: golang→go, llm→ai, "artificial intelligence"→ai | 25 | 25 | 25 | 25 |
| size | fixed $100 → 0, $3k+ → 1; hourly $15 → 0, $80+ → 1. Unknown → .3 | 5 | 15 | 20 | 30 |

Override any weight in the config, never in the code:

```bash
S config set weights.size=40 weights.fresh=20
```

## Config keys that change filtering

| Key | Default | Does |
|---|---|---|
| `max_hours` | 24 | Older jobs are dropped. Upwork shows 24 to 48 h as "yesterday", which counts as 24, so it drops at 24. |
| `max_proposals` | 50 | Highest proposals tier kept. |
| `min_fit` | 0.2 | Off-topic jobs below this are dropped. |
| `min_budget_fixed`, `min_rate_hourly` | 100, 15 | Budget floors. |
| `max_connects_per_job` | 16 | Higher Connects prices drop at first and early. |
| `languages` | english | A post that demands, or is written in, another language is dropped. |
| `country` | empty | When set, "only freelancers located in …" posts elsewhere are dropped. |
| `avoid_countries` | empty | Client countries to avoid: names or Upwork's 3-letter codes (`IND`). Fixed price drops, hourly scores −.3. |
| `min_spend_per_hire` | 100 | Clients older than 1 year with 5+ hires and less spend per hire pay little. |
| `min_given_rating` | 4.5 | Average rating a client gives freelancers (3+ ratings). Below it, expect the same. |
| `exclude_words` | 4 phrases | Substring match on title, description and skills. |

## Red flags
Any of these drops the job (title, description and skills are checked):
- "unpaid test", "free sample", "test task" with no mention of pay
- "lowest bid", "cheapest"
- "contact me on telegram / whatsapp / skype / discord", "outside Upwork"
- "crypto payment only", "commission only", "equity only"
- "need 100 reviews" (any 2-digit-plus review demand)
- "must be top rated" or "expert-vetted only" (first and early stages)
- "$5", or a fixed budget of $10 or less

Add your own with `exclude_words` (substring match): `S config set exclude_words="logo,data entry,wordpress theme"`.

## The `why` line
Each ranked job carries one, for example:

```text
2h old · <5 props · $1.2k fixed · client $8k spent, 80% hire · fit 0.7
```

## Reading `dropped`
`S rank` prints how many jobs each filter removed. If most are `stale`, scan more often or raise `max_hours`. If most are `too many proposals`, scan earlier in the day (US morning) or add narrower terms.
