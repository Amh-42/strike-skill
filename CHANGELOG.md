# Changelog

## 1.1.0 · 2026-12-17

- Apply panel: `strike.py panel [n]` serves a local page (127.0.0.1, token-guarded, standard library only) with each job's proposals against your max, Connects cost and balance, bid range and suggested bid, client checks, the Loom script with a copy button, the by-hand checks, and editable search limits.
- `detail.js` reads the bid range and the "Hires" count from each job page. A job with a hire is dropped.
- 32 unit tests.

## 1.0.0 · 2026-12-17

First release.

- `strike` skill: config, stage, terms, scan, detail, rank, proof, write, check, hand over. Read-only on Upwork.
- `strike.py` engine, standard library only: `init`, `config`, `stage`, `terms`, `clip`, `stash`, `rank`, `proof`, `brain find`, `render`, `check`, `seen`.
- `scan.js`, `detail.js`, `copy.js` for the browser tab. Results stay in the page and reach disk through the clipboard, because browser tool results are cut at about 1 KB.
- Bid range (high, average, low) from each job page, shown in every job's `why`.
- Hard filters per stage, plus client rules from real bidding: countries to avoid, low spend per hire, low ratings given to freelancers, 50+ proposals, language and location demands, off-topic jobs.
- Scoring on freshness, competition, client, fit and size, with weights per stage that the config can override.
- Proof search over one or more Obsidian or markdown vaults, ranking the user's own work above notes about other people.
- Loom script format: 5 lines, 60 words or fewer, checked by `strike.py check`.
- Tested live on 2026-12-17: 15 terms, 205 tiles, 23 job pages, 4 jobs shortlisted. 29 unit tests.
