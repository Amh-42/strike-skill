<div align="center">

<img src="assets/banner.svg" alt="strike: strike while it's hot" width="100%">

<h3>An agent skill that finds fresh Upwork jobs you can win, and writes a 60-word Loom script for each.</h3>

<p>
  <a href="#install">Install</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#what-you-get">Output</a> ·
  <a href="#filters">Filters</a> ·
  <a href="#config">Config</a> ·
  <a href="#command-line">CLI</a> ·
  <a href="https://github.com/Amh-42/strike-skill/releases/latest">Download</a>
</p>

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-F97316?style=flat-square" alt="MIT license"></a>
  <a href="#install"><img src="https://img.shields.io/badge/works_in-Claude_·_Codex_·_Cursor-FB923C?style=flat-square" alt="Works in Claude, Codex and Cursor"></a>
  <a href="#command-line"><img src="https://img.shields.io/badge/python-3.9+_·_stdlib_only-FBBF24?style=flat-square" alt="Python 3.9+, standard library only"></a>
  <a href="https://github.com/Amh-42/strike-skill/releases/latest"><img src="https://img.shields.io/github/v/release/Amh-42/strike-skill?style=flat-square&color=EA580C&label=release" alt="Latest release"></a>
</p>

</div>

---

Jobs posted in the last few hours with few proposals get read first. Most hires go to the earliest good proposals. **strike reads Upwork for you in your own logged-in Chrome**, keeps only the fresh jobs someone at your stage can actually win, ranks them, and writes a 5-line Loom script for each. Every number in a script comes from your own notes.

> [!IMPORTANT]
> strike is read-only. It never applies, never spends or buys Connects, never boosts, never messages a client and never logs in. Those stay with you.

## Install

**Any agent, one command** ([Agent Skills](https://agentskills.io) format)

```bash
npx skills add Amh-42/strike-skill
```

<details>
<summary><b>Claude Code</b>: plugin, with automatic updates</summary>

```text
/plugin marketplace add Amh-42/strike-skill
/plugin install strike@strike
```
</details>

<details>
<summary><b>Claude app or claude.ai</b></summary>

Download `strike.skill` from the [latest release](https://github.com/Amh-42/strike-skill/releases/latest), then upload it in **Settings → Capabilities → Skills**. strike needs the Claude in Chrome extension, signed in to the same Claude account, in the Chrome profile where you use Upwork.
</details>

<details>
<summary><b>Codex, Cursor and others</b></summary>

```bash
git clone https://github.com/Amh-42/strike-skill.git
# this project only
mkdir -p .agents/skills && cp -r strike-skill/skills/strike .agents/skills/
# or every project (Claude Code)
mkdir -p ~/.claude/skills && cp -r strike-skill/skills/strike ~/.claude/skills/
```

Your agent needs a browser tool that can run JavaScript in a page (Claude in Chrome, or Playwright's `page.evaluate`).
</details>

**Needs:** Python 3.9+ (standard library only, nothing to install), Chrome logged in to Upwork, and optionally an Obsidian or markdown vault with your work.

Then say: *"find me Upwork jobs"*, *"strike"*, or *"what should I bid on today?"*

## How it works

| Step | The agent |
|:-:|---|
| **1. Config** | Asks once, in one message: skills, hours fresh, how many jobs, your notes folder, your offer, languages, country. Saves `~/.config/strike/config.json`. |
| **2. Stage** | Checks you're logged in, reads your profile and sets your stage: `first`, `early`, `rising` or `top`. |
| **3. Terms** | Builds 15 search terms: broad buyer phrases first ("ai automation"), then your skills. Offers to save them as Upwork saved searches, once. |
| **4. Scan** | Reads the search pages and the most promising job pages in your tab: about 60 page loads, paced, one at a time. |
| **5. Rank** | Drops what you can't win, scores the rest, skips jobs you've already seen. |
| **6. Proof** | Searches your vault for one real file, repo or number per job. |
| **7. Write** | Fills a 5-line Loom script per job and lints it with `strike.py check`. |
| **8. Hand over** | The file path, the top 5, the 1 or 2 to apply to first, and what to check by hand before you spend Connects. |
| **9. Apply panel** | Say *"apply to 3"*: a local page opens with that job's proposals against your max, Connects cost, the bid range, client checks, the Loom script to copy, and your search limits to edit. You click Apply on Upwork. |

## Apply panel

<img src="assets/panel.png" alt="The strike apply panel: shortlist, job checks, Loom script and search limits" width="100%">

`strike.py panel 3` serves a small page from your own machine (127.0.0.1, standard library only, closes after 30 idle minutes) and opens it in your browser. It shows each shortlisted job against your limits: proposals against your max, Connects cost and what's left after, the bid range with a suggested bid, the client's hire rate, spend and the ratings they give. The Loom script has a copy button. Edit your search limits on the right and save them for the next run. A random token in the URL guards the page's API.

## What you get

One markdown file per run, in `~/Documents/strike/`:

```markdown
# strike · 2026-12-17 17:31 · stage: first · 4 jobs
H hook · S screen to show · P proof · O offer · A ask

## 3 · fully integrated AI marketing automation system · hourly · 11h · 20-50
upwork.com/jobs/~02…
H You write the Claude agent. I wire it to approvals and publishing.
S agentic-commerce/mcp-servers: the 2 MCP servers
P 10-agent QA run, about 2,200 requests, zero server errors.
O Working prototype in 72h, or the milestone back.
A Which channel should publish first?
```

**H** their pain, in their words. **S** one real thing to open on screen. **P** one number from your notes. **O** your offer and guarantee. **A** one small yes/no question. 60 words, under 90 seconds spoken. A gap is written `[add: …]`, never invented. Full example: [`examples/shortlist.example.md`](examples/shortlist.example.md).

## Filters

A job is dropped if any one fails. The numbers are config keys.

| Rule | Why |
|---|---|
| Posted within `max_hours` (24) | Fresh jobs get read first. |
| Payment verified | Unverified clients rarely pay. |
| Fewer than 50 proposals | Past 50 your proposal is rarely opened. Fewer proposals also rank higher. |
| Fit to your skills ≥ `min_fit` | Broad searches bring noise; this removes it. |
| Client hire rate ≥ 30% (5+ jobs posted) | Some clients post and never hire. |
| Client rating ≥ 4.0, and the ratings they give freelancers average ≥ 4.5 | A client who rates everyone 3 to 4 stars will rate you the same. |
| Spend per hire ≥ `min_spend_per_hire` (after 1 year, 5+ hires) | Old accounts with many hires and little spend pay little. |
| Client country not in `avoid_countries` (fixed price) | Your own list, from your own experience. Hourly jobs only lose score. |
| No language or location demand you can't meet | "Native Spanish", "located in the US", posts in German. |
| No red flags | Unpaid tests, "cheapest", "contact me on Telegram", crypto or equity only, $5 budgets. |
| Stage rules | At `first` and `early`: no JSS or Top Rated requirement, Connects ≤ 16. |

Scoring then weighs freshness, competition, client quality, fit and budget, with different weights per stage. See [`references/scoring.md`](skills/strike/references/scoring.md) and [`references/stages.md`](skills/strike/references/stages.md).

## Config

Everything about you lives in `~/.config/strike/config.json`. Nothing in the skill is tied to one person.

```json
{
  "skills": ["n8n", "python", "golang", "ai agent", "rag", "stripe", "fastapi"],
  "max_hours": 24,
  "target": 20,
  "languages": ["english"],
  "country": "Kenya",
  "avoid_countries": [],
  "offer": "Working prototype in 72h, or the milestone back.",
  "brain": ["~/Desktop/Brain"],
  "weights": {}
}
```

Full file: [`examples/config.example.json`](examples/config.example.json). No notes folder yet? [`references/second-brain.md`](skills/strike/references/second-brain.md) sets one up in 20 minutes.

## Command line

The skill drives this for you, but it works on its own too:

```bash
S="python3 skills/strike/scripts/strike.py"
$S init                                   # create the config
$S config set skills=n8n,python max_hours=12 weights.size=30
$S stage --jobs 0                         # first, early, rising or top
$S terms                                  # search terms and URL filter
$S stash tiles --clip --reset             # after copy.js in the browser
$S rank --pre                             # which job pages to read
$S rank                                   # filter, score, write ranked.json
$S proof "stripe webhook retries"         # best passages from your notes
$S brain find                             # find Obsidian vaults
$S render                                 # write the shortlist file
$S check ~/Documents/strike/strike-….md   # lint the filled scripts
$S seen                                   # remember them for next time
$S panel 3                                # open the apply panel at job 3
```

## Repository

```text
skills/strike/
├── SKILL.md                      the workflow the agent follows
├── scripts/strike.py             the engine (single file, standard library only)
├── scripts/scan.js               search pages → job tiles, in the browser tab
├── scripts/detail.js             job pages → client and competition details
├── scripts/copy.js               moves results to the clipboard for strike.py
├── assets/shortlist.md           the output template
├── assets/panel.html             the apply panel page, served by strike.py panel
└── references/                   upwork, stages, scoring, loom, second brain, troubleshooting
examples/                         a config and a real, anonymised shortlist
tests/                            32 unit tests and 33 fixture jobs (python3 -m unittest discover tests)
.claude-plugin/marketplace.json   Claude Code plugin manifest
```

## Contributing

Issues and pull requests are welcome, especially when Upwork changes its pages (only the `SEL` block in `scan.js` and the `RX` block in `detail.js` should need a change). Keep `SKILL.md` short: every word is read by the model.

## License

[MIT](LICENSE) © Anwar Misbah. Not affiliated with Upwork.

<div align="center">
<br>
<img src="assets/mark.svg" alt="" width="40">
<br>
<sub>Scan fresh · Win at your stage · Strike while it's hot</sub>
</div>
