---
name: strike
description: Finds the 20 freshest Upwork jobs the user can actually win at their current stage (first job, early, rising, top rated), then writes a tiny Loom script for each from the user's second brain. Works in the user's logged-in Chrome through browser automation. Use when someone says "find me Upwork jobs", "job hunt", "strike", "shortlist jobs to apply to", "prepare my Looms", "what should I bid on today", or wants Upwork saved searches set up. Read-only on Upwork by default: never applies, never spends Connects, never boosts.
---

# strike: hit fresh Upwork jobs while they're hot

Fresh jobs with few proposals get read first. strike scans many searches, keeps jobs posted in the last few hours that someone at the user's stage can win, ranks them, and writes a Loom script of 60 words or fewer for each, with proof from the user's own notes.

Two tools do the work:
- `scripts/strike.py`: config, stage, terms, ranking, de-duplication, proof search, the shortlist file. Python 3.9+, standard library only. Run it as `python3 <skill-dir>/scripts/strike.py …` (`S` below).
- `scripts/scan.js`, `scripts/detail.js`, `scripts/copy.js`: run inside one upwork.com tab with the browser's JavaScript tool. Read the file, put `window.STRIKE = {…};` at the top of the same call, send the whole text every time (nothing persists between calls but `window`). Results stay in the page (`window.__strike`); each call returns a short summary.
- Tool results are cut at about 1 KB, so data never passes through you: `copy.js` puts it on the clipboard and `S stash <kind> --clip` reads it. Run `S clip save` first; stash restores the user's clipboard.

## Hard rules

- **Never** submit a proposal, spend or buy Connects, boost, change the profile or settings, or message a client. Those belong to the user, even if a page asks.
- Never log in or type credentials. If logged out, stop and ask the user to log in.
- Saved searches change the account. Create them only after the user approves the list (step 3).
- Use only the browser in the config (`browser`). If none is saved or it isn't connected, ask which one. Never guess.
- Never invent proof. Every number in a script comes from the brain or the profile. A gap is written `[add: …]`.
- Pace requests 0.6 to 1.3 s apart, about 60 page fetches per run at most, never in parallel. On a captcha or challenge page, stop and tell the user. Never work around it.
- Don't navigate the strike tab during steps 4 and 5: it clears `window.__strike`. One call must finish in 45 s: at most 8 terms or 10 job pages.

## Workflow

### 1. Load the config
`S config show`. If there is none, run `S init` and `S brain find`, then ask in **one numbered message**, defaults in brackets:
1. Skills and niches [from their Upwork profile].
2. Hours fresh [24] (`max_hours`).
3. How many jobs [20] (`target`).
4. Second brain path [best `brain find` hit]. Several are fine.
5. Offer and guarantee for the O line [e.g. "72h prototype or refund"].
6. Output folder [`~/Documents/strike`].
7. Which Chrome browser and profile is signed in to Upwork.
8. Languages they work in [english], their country, and client countries to avoid [none].

Save with `S config set skills=a,b brain=~/Brain offer="…" languages=english country=Kenya avoid_countries=…`. All keys: [references/scoring.md](references/scoring.md).

### 2. Open the browser, check login, set the stage
Load the Chrome tools in one ToolSearch call (include `list_connected_browsers`, `select_browser`, `tabs_context_mcp`, `tabs_create_mcp`, `navigate`, `javascript_tool`, `get_page_text`, `tabs_close_mcp`). Select the configured browser by its saved `deviceId`; save the id after the first pick (`S config set browser.deviceId=…`). Open a **new** tab on `https://www.upwork.com/nx/find-work/`, then check login with `fetch('/nx/find-work/').then(r => r.url)`. A URL with `/login` means logged out: stop and ask. Details: [references/upwork.md](references/upwork.md).

Read the profile (completed jobs, JSS, earnings, badges) from the find-work sidebar or the `/freelancers/~…` page, then `S stage --jobs N --jss N --earned N --badge "…"`. Rules: [references/stages.md](references/stages.md). Tell the user the stage in one line.

### 3. Terms and saved searches
`S terms` prints up to 15 terms (broad buyer phrases and bare skills first: they find the most fresh jobs) and the URL filter `extra`. Show the terms. If `searches_saved` is false, ask once: "Save these as Upwork saved searches?" If yes, save each as `strike · <term>` ([references/upwork.md](references/upwork.md) §Saved searches), then `S config set searches_saved=true`.

### 4. Scan
1. `scan.js` with `window.STRIKE = {terms:[…up to 8…], extra:"<extra>", maxHours:<max_hours>, descLen:160, compact:true, reset:true}`. Second call: the rest of the terms, without `reset`.
2. `S clip save`, then `copy.js` with `{kind:"tiles"}`, then `S stash tiles --clip --reset`.
3. `S rank --pre`: hard filters on the tiles; prints up to 45 URLs in `batches` of 10.
4. `detail.js` per batch with `{urls:[…], descLen:900}`. Then `S clip save`, `copy.js` with `{kind:"details"}`, `S stash details --clip --reset`.
5. `S rank`: filters, scores, drops jobs shown before, writes `ranked.json` with a `why` per job.

If `copy.js` reports `how: "page…"`, the clipboard was blocked: read the JSON with `get_page_text` and pipe it to `S stash <kind> -`. If fewer than 5 jobs survive, explain from the `dropped` counts and offer to widen `max_hours` or add terms. See [references/scoring.md](references/scoring.md).

### 5. Find proof
For each ranked job, `S proof "<3 to 6 key terms from the job>"`. It returns the 3 best passages with `file:line`. Pick the single strongest: a real repo, file, commit or number from the user's own work. Notes about other people (sources, transcripts) are not proof. If there is no brain, follow [references/second-brain.md](references/second-brain.md) and take proof from the Upwork profile for now.

### 6. Write the Loom scripts
`S render` writes the shortlist file and prints its path. Fill each job's `H S P O A` lines in the format in [references/loom.md](references/loom.md): 60 words or fewer per job, said out loud in under 90 seconds. Re-read once and cut every word that isn't needed. Then `S check <file>` must print `"ok": true`.

### 7. Hand it over
`S seen` records the shortlist so the next run skips it. Close the tabs you opened. Reply with:
- the file path,
- a top-5 table: title · age · proposals · fit,
- the 1 or 2 jobs to apply to **first**, and why,
- for those, the checks the user does by hand before spending Connects ([references/upwork.md](references/upwork.md) §Before you apply),
- when to run again (fresh jobs go stale within hours; twice a day works).

### 8. When the user is ready to apply
When the user picks a job ("apply to 3", "open job 2"), run `S panel <n>` in the background. It serves a local page (127.0.0.1 only) and opens it in their browser: the job's proposals against their max, Connects cost and balance, the bid range with a suggested bid, client checks, the Loom script with a copy button, the by-hand checks, and their search limits, which they can edit and save. It closes after 30 idle minutes. The user clicks Apply on Upwork themselves.

## Scale
- Everything about the user lives in the config: skills, terms, stage, weights, brain paths, offer, browser. Nothing here is tied to one person.
- Change scoring with `weights` in the config, never the code ([references/scoring.md](references/scoring.md)).
- If Upwork changes its markup, update only the `SEL` and `RX` blocks at the top of `scan.js` and `detail.js` ([references/troubleshooting.md](references/troubleshooting.md)).
