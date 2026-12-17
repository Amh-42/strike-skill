# Loom script format

The shortlist shows a legend once, then for each job: a header, the URL, and **5 short lines**. 60 words or fewer, 60 to 90 seconds spoken.

```markdown
# strike · 2026-12-17 14:05 · stage: first · 20 jobs
H hook · S screen to show · P proof · O offer · A ask

## 1 · Automate QBO + Xero bank rec · $1.5k fixed · 5m · <5
upwork.com/jobs/~022133557989796875221
H Month-end takes days. Let's make it hours.
S places-crm/lib/places.js: the dedup rule
P 18,228 rows down to 4,566 clean. Same matching problem.
O Pilot on 5 files in 72h, or refund.
A Send one client's export?
```

| Line | Rule |
|---|---|
| **H** hook | Names *their* pain, in their words from the post. Never about you. |
| **S** screen | One real file, repo, commit or demo to open on screen, as a path. From the brain. |
| **P** proof | One number or result from the brain. No adjectives. |
| **O** offer | The user's offer and guarantee (`offer` in the config, or the profile). |
| **A** ask | One small yes/no question that starts a reply. |

## Never
- "I am", "I have X years", "Dear", "Hope you're well".
- A number, client or project that isn't in the brain or the profile. A gap is `[add: what's missing]`.
- Lines over 90 characters.

`S check <file>` checks all of this and prints `"ok": true` when the file is clean. `[add: …]` gaps are counted, not failed.

## More examples

```markdown
## 2 · n8n flow to sync Shopify orders to HubSpot · $600 fixed · 40m · <5
upwork.com/jobs/~01…
H Orders land in Shopify, sales never sees them.
S n8n/shopify-hubspot.json: the order trigger
P 3 stores synced, 0 missed orders in 30 days.
O Working flow in 48h, or you don't pay.
A Can you share a test store?

## 3 · Stripe webhooks failing on renewals · $45/hr · 2h · 5-10
upwork.com/jobs/~01…
H Renewals fail and nobody knows until churn.
S payments-api/webhooks/handler.go: the retry queue
P ~2,200 requests in a QA run, 0 server errors.
O Fix and test in 72h, or refund.
A Is this on Stripe Billing or custom?
```

## How to cut
1. Read the line aloud. If a word can go and the meaning stays, cut it.
2. Numbers beat adjectives: "4,566 clean rows" beats "a very clean dataset".
3. One idea per line.
