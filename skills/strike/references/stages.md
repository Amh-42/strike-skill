# Stages

Read the user's profile: completed jobs, Job Success Score (JSS), total earned, badges. Then:

```bash
S stage --jobs 0 --jss 0 --earned 0 --badge ""
```

| Stage | Rule | Strategy |
|---|---|---|
| `first` | 0 completed jobs | Win **any** first review. Small, fast, low competition, clients who hire new people. |
| `early` | 1 to 4 jobs, or no JSS yet | Stack reviews. Small to medium jobs, still low competition. |
| `rising` | 5+ jobs and JSS 90 or more | Raise deal size. Medium competition is fine. |
| `top` | "Top Rated", "Top Rated Plus" or "Expert-Vetted" badge | Big budgets and long contracts. Competition matters less. |

The result is saved as `stage_detected`. To force a stage: `S config set stage=rising`. Back to automatic: `stage=auto`.

## Hard filters
A job is dropped if any one fails.

| Filter | first | early | rising | top |
|---|---|---|---|---|
| posted within `max_hours` | ✔ | ✔ | ✔ | ✔ |
| payment verified (unknown is fine when logged out) | ✔ | ✔ | ✔ | ✔ |
| proposals tier at most (`max_proposals`) | 20 to 50 | 20 to 50 | 20 to 50 | 20 to 50 |
| client requires JSS > 0 or Top Rated | drop | drop | keep | keep |
| client has 5+ jobs posted and hire rate under 30% | drop | drop | drop | drop |
| client rating under 4.0 with 3+ reviews | drop | drop | drop | drop |
| Connects > `max_connects_per_job` | drop | drop | keep | keep |
| fixed budget < `min_budget_fixed`, or hourly max < `min_rate_hourly` | drop | drop | drop | drop |
| 5+ interviewing, or a hire already made | drop | drop | drop | drop |
| any `exclude_words` or red flag ([scoring.md](scoring.md)) | drop | drop | drop | drop |
| job fit under `min_fit` (0.2) | drop | drop | drop | drop |
| post demands a language not in `languages`, or is written in one | drop | drop | drop | drop |
| post demands a location that isn't `country` | drop | drop | drop | drop |
| client in `avoid_countries`, fixed price | drop | drop | drop | drop |
| client gave freelancers an average under `min_given_rating` (3+ ratings) | drop | drop | drop | drop |
| client 1+ year old, 5+ hires, spend per hire under `min_spend_per_hire` | score −.3 | drop | drop | drop |

Why proposals stop at 50 and not lower: fresh AI and automation jobs pass 20 proposals within hours. In a live check on 2026-12-17, 20 of 26 fresh on-topic jobs already had 20 or more. A cap of 15 left 3 jobs a day. Fewer proposals still rank higher through the competition score. Set `max_proposals=15` for a stricter list.

## First job: a shortcut
If you already work with a client outside Upwork, ask them to move the contract onto Upwork. Upwork takes its fee, but the first review and earnings count from day one, and the `first` stage ends.

`S rank --pre` applies the filters that tiles can answer (age, payment, proposals, budget, words). `S rank` applies all of them after the job pages are read.
