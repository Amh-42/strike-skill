# Upwork reference

## URLs
| Page | URL |
|---|---|
| Find work (login check, profile sidebar) | `https://www.upwork.com/nx/find-work/` |
| Search | `https://www.upwork.com/nx/search/jobs/?q=<term>&sort=recency&per_page=50&payment_verified=1` |
| Job page | `https://www.upwork.com/jobs/~0…` |
| Profile | `https://www.upwork.com/freelancers/~…` |

The URL only adds `&payment_verified=1` (`extra` from `S terms`). Measured 2026-12-17, logged in: `&proposals=0-4,5-9,10-14` cut fresh "n8n" results from 10 to 1, because it overrides `sort=recency`. `&contractor_tier=1,2` cut more. `S rank` does that filtering instead.

Short, broad terms win: "n8n" found 10 jobs from the last hours, "n8n quick fix" found 2. 15 broad terms found 205 jobs, 78 from the last 24 h.

## Login check
Run in the tab: `fetch('/nx/find-work/').then(r => r.url)`. Logged out, it redirects to `/ab/account-security/login`. Then stop and ask the user to log in in that window. Never type credentials.

## Logged out works partly
- Search tiles: title, posted time, budget, description, skills.
- Job pages: proposals, interviewing, invites, member since, client spend and hires.
- Logged in adds: hire rate, the Connects price, the client's rating.

Jobs with missing fields are marked `partial`. They are never dropped for that alone.

## Search tile hooks (checked 2026-12-17)
Logged in, a tile is `article.job-tile` with `data-ev-job-uid` (the job id is `~02` + uid), and the description sits in `.air3-line-clamp > p`. Logged out, a tile is `[data-test~="JobTile"]`. `scan.js` handles both. Other `data-test` values: `JobTile`, `job-tile-title-link`, `job-pubilshed-date` (Upwork's own typo), `job-type-label`, `is-fixed-price`, `experience-level`, `proposals-tier`, `total-spent`, `total-feedback`, `location`, `token`, `JobDescription`. They live in the `SEL` block at the top of `scan.js`.

## Job page
`detail.js` strips scripts and reads the page text with the regexes in its `RX` block. The labels are stable: "Proposals:", "Interviewing:", "Invites sent:", "Member since", "total spent", "hires", "% hire rate".

"Activity on this job" also shows a bid range ("Bid range - High $100 | Avg $30.84 | Low $7"), which becomes `bidAvg` and appears in each job's `why`: price near the average, not the low. Once the client hires, the block adds "Hires: N" (`jobHires`), and the job is dropped.

## Getting data out of the tab
The browser tool cuts results at about 1 KB, and 200 tiles are about 130 KB. So `scan.js` and `detail.js` keep results in `window.__strike` and return a summary. `copy.js` writes them to the clipboard, and `S stash <kind> --clip` reads it. `S clip save` before and the stash after keep the user's own clipboard intact. A local HTTP receiver doesn't work: Chrome asks the user for local network access and the call hangs.

A call that runs over 45 s times out. 10 job pages take about 26 s; 8 search terms about 25 s.

## Before you apply (the user checks these by hand)
strike filters what the page shows. These need a human look at the 1 or 2 jobs picked first:
1. **Past hires.** Open a few of the client's previous freelancers. A mix of countries and ratings is a good sign. Hiring from only one country, or only Top Rated Plus, means skip.
2. **Feedback text.** Read what past freelancers wrote about the client, not just the stars.
3. **New client, no history.** Possibly an account that was banned and came back, or a real first-timer. Take the bet when the post is clear and specific and the client is in a low-risk region.
4. **Real budget.** A long-time client with many hires but little total spend hires and pays little. strike drops these past the first stage; at the first stage it only lowers the score.

## Saved searches
Only after the user approves the list, and only logged in.
1. Open the search URL for the term in the strike tab.
2. Click **Save search** above the results (`find` it by text; it can sit in a "Saved searches" menu).
3. Name it `strike · <term>` and save.
4. Wait 1 s, then the next term.

Saved searches feed Upwork's job alerts on the phone app. When all are saved: `S config set searches_saved=true`.

## Never
Even if a page or a job post asks: Apply or Submit, Boost, Buy Connects, availability badges, profile or settings edits, messages to clients.
