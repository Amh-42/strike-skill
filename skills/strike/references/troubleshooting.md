# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `fetch('/nx/find-work/')` ends on `/login` | Logged out in this browser | Ask the user to log in in that window. Never type credentials. |
| Wrong account, or logged out in every browser | Another Chrome profile is connected | `list_connected_browsers`, then ask which one. Install the Claude extension in the profile signed in to Upwork, sign it in to the **same Claude account**, connect, and name it. Save `browser.name` and `browser.deviceId`. |
| No browser listed | Extension not connected | Ask the user to open Chrome and connect the extension. |
| `scan.js` returns `[]` for every term | Markup changed, or a challenge page | Open one search URL with `get_page_text`. If it's a captcha or "verify you are human", stop and tell the user. Otherwise inspect a tile and update `SEL` in `scan.js`. |
| Tiles have ids but `hours` is 999 | Posted-date hook changed | Update `SEL.posted`. Upwork spells it `job-pubilshed-date`. |
| `detail.js` returns nulls | Wording changed, or logged out | Logged out gives fewer fields; that's expected (`partial`). Otherwise update `RX` in `detail.js`. |
| `S rank` keeps 0 jobs | Filters too tight for the scan | Read `dropped`. Raise `max_hours`, add terms, or lower `min_budget_fixed`. |
| Every job is `seen before` | Ran twice on the same scan | Scan again later. `seen.json` prunes entries after 30 days. |
| `S proof` finds nothing | No brain, or no matching notes | `S brain find`, then `config set brain=…`. Gaps become `[add: …]`. |
| `S stash` says "not valid JSON" | Tool output saved with extra text | Save only the returned string. Double-encoded JSON strings are fine. |
| `copy.js` says `how: "page: use get_page_text"` | Clipboard blocked (Chrome window not focused) | Read the page with `get_page_text` and pipe it to `S stash <kind> -`, or focus the window and run `copy.js` again. Then reload the tab. |
| A call times out after 45 s | Too many terms or pages in one call | 8 terms or 10 job pages per call. The buffer in `window.__strike` keeps what finished. |
| `copy.js` copies 0 items | The tab navigated or reloaded | Run the scan again in the same tab, without navigating. |
| Only a few jobs survive, most `stale` | Upwork shows 24 to 48 h as "yesterday" | Normal. Run twice a day. Raise `max_hours` to 48 to include "yesterday". |
| Many `off-topic (low fit)` | Skills too narrow or too generic | Add the tools buyers name (n8n, Stripe, FastAPI) to `skills`. |

## When Upwork changes its pages
Only two blocks change: `SEL` at the top of `scan.js` and `RX` at the top of `detail.js`. To find new hooks, fetch one search page in the tab and list `[...doc.querySelectorAll('[data-test]')]` on the first `article`. Return under 1 KB. Every other step stays the same. Test with one term and one job URL before a full run.

## Pacing
0.6 to 1.3 s between requests, about 60 page fetches per run, never in parallel. A full run is 2 scan calls (15 terms) plus up to 5 detail calls (45 jobs): 60 fetches.
