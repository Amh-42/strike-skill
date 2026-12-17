# Second brain

strike takes proof from the user's own notes: an Obsidian vault or any folder of markdown.

## Find one
`S brain find` looks in `~/Desktop`, `~/Documents` and `~` (2 levels deep) for folders with `.obsidian/`, or with `CLAUDE.md` or `AGENTS.md` plus a `wiki/` folder. It prints each with its note count. Several vaults can be searched together:

```bash
S config set brain="~/Desktop/Work Brain,~/Documents/Notes"
```

## How proof search works
`S proof "<terms>"` reads every `.md` file in each brain and returns the top 3 passages (`file:line` plus up to 4 lines).
- Skips `.obsidian`, `.git`, `node_modules`, hidden folders and files over 2 MB.
- Skips `raw/` unless nothing else matches.
- Ranks by term matches (BM25-lite), with a bonus for numbers, code paths and commit-like lines.
- Ranks folders like `proof/`, `projects/`, `portfolio/` higher, and `sources/`, `transcripts/`, `clippings/` lower: those hold other people's work, not proof.

## If there is none
Tell the user in 3 lines: strike works without one, but scripts will have `[add: …]` gaps; a 20-minute setup fixes that; here it is.

1. Make a folder, for example `~/Desktop/Brain`, and open it in Obsidian (free) as a vault.
2. Make `wiki/proof/` with one note per project, for example `payments-api.md`:
   ```markdown
   ---
   title: Payment APIs
   tags: [payments, webhooks, go]
   ---
   - Repo: payments-api (531 commits). Built v1/v2 backward-compatible payment API.
   - Number: ~2,200-request QA run, 0 server errors.
   - Show: export-service/docs/SCHEDULED_REPORTS.md
   - Link: (public demo or case study)
   ```
3. Add `wiki/offer.md` (the offer and guarantees) and `wiki/profile.md` (title, rate, stage).
4. Add `CLAUDE.md` at the root: "This vault holds my work proof. Facts only. Every number needs a source."
5. `S config set brain=~/Desktop/Brain`

Until then, take proof from the Upwork profile text (portfolio, employment, overview) and mark gaps `[add: …]`.
