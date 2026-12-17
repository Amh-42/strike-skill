#!/usr/bin/env python3
"""strike: find fresh Upwork jobs you can win, rank them, and write tiny Loom scripts.

Engine for the strike agent skill. Python 3.9+, standard library only.
State lives in ~/.config/strike/ (override with the STRIKE_HOME environment variable).

Commands: init, config show|set, stage, terms, clip, stash, rank, proof, brain find, render, check, seen, panel.
"""
import argparse
import datetime as dt
import json
import math
import os
import re
import sys
from pathlib import Path

VERSION = "1.0.0"
SKILL_DIR = Path(__file__).resolve().parent.parent
STAGES = ("first", "early", "rising", "top")

DEFAULTS = {
    "version": 1,
    "name": "",
    "browser": {"name": "", "deviceId": "", "note": "Chrome profile signed in to Upwork"},
    "skills": [],
    "terms": [],
    "exclude_words": ["wordpress theme", "logo", "data entry", "virtual assistant"],
    "stage": "auto",
    "stage_detected": "first",
    "max_hours": 24,
    "target": 20,
    "pre_detail": 45,
    "connects_left": 0,
    "max_connects_per_job": 16,
    "min_budget_fixed": 100,
    "min_rate_hourly": 15,
    "min_fit": 0.2,
    "avoid_countries": [],
    "min_spend_per_hire": 100,
    "min_given_rating": 4.5,
    "languages": ["english"],
    "country": "",
    "offer": "",
    "brain": [],
    "out": "~/Documents/strike",
    "searches_saved": False,
    "weights": {},
}

# Scoring weights per stage (section 9 of the spec). Config "weights" overrides these.
WEIGHTS = {
    "first": {"fresh": 30, "competition": 25, "client": 15, "fit": 25, "size": 5},
    "early": {"fresh": 25, "competition": 20, "client": 15, "fit": 25, "size": 15},
    "rising": {"fresh": 20, "competition": 15, "client": 20, "fit": 25, "size": 20},
    "top": {"fresh": 15, "competition": 10, "client": 20, "fit": 25, "size": 30},
}
# Highest proposals tier allowed per stage (upper bound of the tier).
# Fresh AI/automation jobs pass 20 proposals within hours (measured 2026-12-17: of 26 fresh on-topic jobs,
# 20 had 20+). So only 50+ is a hard drop; fewer proposals still rank higher through the competition score.
# Override with "max_proposals" in the config.
MAX_PROPOSALS = {"first": 50, "early": 50, "rising": 50, "top": 50}
STRICT = ("first", "early")  # stages that drop JSS/Top Rated requirements and expensive Connects

RED_FLAGS = [
    ("unpaid test", r"\bunpaid (?:test|trial|task|sample)"),
    ("free sample", r"\bfree (?:sample|test|trial work|work sample)"),
    ("lowest bid", r"\blowest (?:bid|bidder|price|rate)"),
    ("cheapest", r"\bcheapest\b"),
    ("off-platform contact", r"\b(?:contact|message|text|reach|add|dm|ping|email)\s+(?:me\s+)?(?:on|via|at|through)\s+(?:telegram|whatsapp|skype|discord|signal)\b"),
    ("outside upwork", r"\boutside (?:of )?upwork\b|\boff[- ]upwork\b"),
    ("crypto only", r"\bcrypto(?:currency)?(?: payment)? only\b|\bpa(?:y|id|yment) (?:only )?in crypto\b"),
    ("commission only", r"\bcommission[- ](?:only|based only)\b"),
    ("equity only", r"\bequity[- ]only\b|\b(?:paid|payment|compensation) in equity\b"),
    ("needs many reviews", r"\b(?:need|needs|require[sd]?|must have|at least)\s+\d{2,}\+?\s+(?:5[- ]star\s+)?reviews\b"),
    ("$5 job", r"(?<![\d,.])\$5(?:\.00)?(?![\d,.kKmM]|\.\d)"),
]
TOP_RATED_ONLY = r"\b(?:must|should|only)\s+(?:be\s+)?(?:a\s+)?(?:top[- ]rated|expert[- ]vetted)\b|\btop[- ]rated (?:only|required|freelancers only)\b"
TEST_TASK = r"\btest task\b"
PAID_TEST = r"\bpaid (?:test|trial)\b|\btest task (?:is |will be )?paid\b|\bwill be (?:paid|compensated)\b"

SYNONYMS = {
    "golang": "go", "llm": "ai", "llms": "ai", "openai": "ai", "gpt": "ai", "chatgpt": "ai",
    "claude": "ai", "anthropic": "ai", "gemini": "ai", "postgres": "postgresql", "psql": "postgresql",
    "js": "javascript", "nodejs": "node", "node.js": "node", "make": "make.com", "integromat": "make.com",
    "automate": "automation", "automated": "automation", "automations": "automation",
    "agents": "agent", "chatbots": "chatbot", "webhooks": "webhook", "apis": "api",
    "integrations": "integration", "integrate": "integration", "payments": "payment",
}
STOP = set("""a an and or the to for of in on with from by at as is are be we our us you your my i me need
needed needs looking help expert developer development dev freelancer project job work task build
create setup set up new simple small quick fast urgent long term short ongoing using use via based
want who can will should must have has get make it this that into across""".split())

BUYER_PATTERNS = ["{s} automation", "{s} integration", "{s} developer", "fix {s}", "{s} bug"]
# Broad buyer phrases first: they catch the most fresh jobs, and `rank` drops the off-topic ones.
PHRASES = [
    ({"ai", "agent", "rag", "openai", "chatbot", "langchain", "claude", "gpt", "llm"},
     ["ai automation", "ai agent", "ai chatbot", "openai api"]),
    ({"n8n", "zapier", "make.com", "automation", "workflow"},
     ["automation", "workflow automation", "n8n workflow", "zapier to n8n"]),
    ({"python", "go", "golang", "fastapi", "postgresql", "api", "backend", "webhook"},
     ["api integration", "backend developer", "python developer"]),
    ({"stripe", "payment", "gateway", "webhook", "paypal", "checkout"}, ["payment integration", "stripe webhook"]),
]
SEARCH_URL = "https://www.upwork.com/nx/search/jobs/?q={q}&sort=recency&per_page=50"
# Measured 2026-12-17 (logged in): adding &proposals=0-4,5-9,10-14 cut fresh "n8n" results from 10 to 1,
# because it overrides sort=recency. So the URL only asks for verified payment; `rank` filters the rest.
STAGE_EXTRA = {s: "&payment_verified=1" for s in ("first", "early", "rising", "top")}


SKIP_DIRS = {".obsidian", "node_modules", ".git", ".trash", "graphify-out", "__pycache__", ".venv"}
MAX_FILE = 2 * 1024 * 1024


# ---------------------------------------------------------------- helpers

def die(msg, code=1):
    print(f"strike: {msg}", file=sys.stderr)
    sys.exit(code)


def home():
    return Path(os.environ.get("STRIKE_HOME") or "~/.config/strike").expanduser()


def state(name):
    return home() / name


def load_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as e:
        die(f"{path} is not valid JSON: {e}")


def save_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def out(obj):
    print(json.dumps(obj, indent=2, ensure_ascii=False) if not isinstance(obj, str) else obj)


def now():
    return dt.datetime.now().astimezone()


def load_config(required=True):
    p = state("config.json")
    if not p.exists():
        if required:
            die("no config yet. Run: strike.py init")
        return dict(DEFAULTS)
    cfg = dict(DEFAULTS)
    cfg.update(load_json(p, {}))
    return cfg


def stage_of(cfg):
    s = cfg.get("stage", "auto")
    return s if s in STAGES else (cfg.get("stage_detected") if cfg.get("stage_detected") in STAGES else "first")


def weights_of(cfg, stage):
    w = dict(WEIGHTS[stage])
    w.update({k: float(v) for k, v in (cfg.get("weights") or {}).items() if k in w})
    return w


def hours_ago(s):
    """Python port of hoursAgo() in scan.js."""
    s = (s or "").lower()
    if re.search(r"just now|second", s):
        return 0.0
    m = re.search(r"(\d+(?:\.\d+)?)", s)
    n = float(m.group(1)) if m else 1.0
    if "minute" in s:
        return round(n / 60, 2)
    if "hour" in s:
        return n
    if "yesterday" in s:
        return 24.0
    if "day" in s:
        return n * 24
    if "week" in s:
        return (1 if "last" in s else n) * 168
    if "month" in s:
        return (1 if "last" in s else n) * 720
    return 999.0


def money(text):
    """All dollar amounts in a string, as floats. '$1.5K' -> 1500."""
    vals = []
    for num, mult in re.findall(r"\$\s*([\d,]+(?:\.\d+)?)\s*([kKmM])?(?![a-zA-Z])", str(text or "")):
        try:
            v = float(num.replace(",", ""))
        except ValueError:
            continue
        vals.append(v * (1e3 if mult.lower() == "k" else 1e6 if mult.lower() == "m" else 1) if mult else v)
    return vals


def num(x):
    if x is None or x == "":
        return None
    if isinstance(x, (int, float)):
        return float(x)
    m = re.search(r"([\d.]+)\s*([kKmM])?", str(x).replace(",", ""))
    if not m:
        return None
    try:
        v = float(m.group(1))
    except ValueError:
        return None
    if m.group(2):
        v *= 1e3 if m.group(2).lower() == "k" else 1e6
    return v


def proposals_range(s):
    """'Less than 5' -> (0,5); '5 to 10' -> (5,10); '50+' -> (50, inf). None if unknown."""
    s = str(s or "").lower().strip()
    if not s:
        return None
    ns = [int(n) for n in re.findall(r"\d+", s)]
    if not ns:
        return None
    if "less than" in s or "fewer than" in s:
        return (0, ns[0])
    if "+" in s or "more than" in s or len(ns) == 1:
        return (ns[0], math.inf) if ("+" in s or "more" in s) else (ns[0], ns[0])
    return (ns[0], ns[1])


def proposals_label(rng):
    if not rng:
        return "?"
    lo, hi = rng
    if lo == 0:
        return f"<{hi}"
    if hi == math.inf:
        return f"{lo}+"
    return f"{lo}-{hi}"


def short_money(v):
    if v is None:
        return "?"
    if v >= 1000:
        k = v / 1000
        return f"${k:.1f}k".replace(".0k", "k")
    return f"${v:.0f}"


def norm_token(t):
    t = t.lower().strip(".,:;()[]{}!?\"'`/")
    return SYNONYMS.get(t, t)


def tokens(text):
    raw = re.findall(r"[a-zA-Z0-9][a-zA-Z0-9.+#-]*", str(text or "").lower())
    return [norm_token(t) for t in raw if t]


def tok_match(a, b):
    if a == b:
        return True
    if len(a) >= 4 and len(b) >= 4 and (a.startswith(b) or b.startswith(a)):
        return True
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n >= 6


# ---------------------------------------------------------------- jobs

def job_hours(job):
    h = job.get("hours")
    h = float(h) if isinstance(h, (int, float)) else (hours_ago(h) if h else 999.0)
    scanned = job.get("scanned_at")
    if scanned and h < 999:
        try:
            h += max(0.0, (now() - dt.datetime.fromisoformat(scanned)).total_seconds() / 3600)
        except ValueError:
            pass
    return round(h, 2)


def job_budget(job):
    """(kind, value): kind 'fixed' with the budget, or 'hourly' with the top of the range."""
    kind = job.get("type") or ("fixed" if "fixed" in str(job.get("rate", "")).lower() else "hourly")
    if kind == "fixed":
        vals = money(job.get("budget"))
        return kind, (vals[0] if vals else None)
    vals = money(job.get("rate")) or money(job.get("budget"))
    return kind, (max(vals) if vals else None)


def merge(tile, detail):
    j = dict(tile)
    d = detail or {}
    for k, v in d.items():
        if k in ("id", "error") or v is None or v == "":
            continue
        if k == "desc":
            if len(str(v)) > len(str(j.get("desc", ""))):
                j["desc"] = v
            continue
        if k == "spent":
            j["spent_usd"] = v
            continue
        if k == "rating":
            j["client_rating"] = v
            continue
        if k == "location" and j.get("location"):
            continue
        j[k] = v
    j["detailed"] = bool(detail) and not d.get("error")
    if j.get("spent_usd") is None:
        vals = money(tile.get("spent"))
        j["spent_usd"] = vals[0] if vals else None
    if j.get("client_rating") is None:
        rt = str(tile.get("rating") or "")
        m = re.search(r"Rating is\s+([\d.]+)", rt)
        r = float(m.group(1)) if m else num(rt)
        j["client_rating"] = r if r and r <= 5 and "no feedback" not in rt.lower() else None
    return j


def text_of(job):
    return " ".join([str(job.get("title", "")), str(job.get("desc", "")), " ".join(job.get("skills") or [])]).lower()


LANGS = {
    "english": r"english", "spanish": r"spanish|espa[ñn]ol|castellano", "german": r"german|deutsch",
    "french": r"french|fran[çc]ais", "portuguese": r"portuguese|portugu[êe]s", "italian": r"italian|italiano",
    "dutch": r"dutch|nederlands", "arabic": r"arabic", "japanese": r"japanese|日本語", "chinese": r"chinese|mandarin|cantonese",
    "korean": r"korean", "russian": r"russian", "polish": r"polish", "turkish": r"turkish", "hebrew": r"hebrew",
    "hindi": r"hindi", "swedish": r"swedish", "norwegian": r"norwegian", "danish": r"danish", "finnish": r"finnish",
}
STOPWORDS = {
    "english": "the and to of for with is we you our are this that will".split(),
    "german": "und der die das ich nicht mit für ist ein eine auf sie wir".split(),
    "spanish": "el los las y que para con una por es del se como".split(),
    "french": "le les et des pour avec une est nous vous dans sur qui".split(),
    "portuguese": "os e que para com uma não em do da são".split(),
    "italian": "il gli e che per con una non sono della".split(),
    "dutch": "het en een van voor met niet zijn wij jullie".split(),
}
LOCATED = re.compile(r"(?:only|exclusively)\s+(?:freelancers|candidates|applicants|talent|people)\s+(?:located|based|living)\s+in\s+([^.;\n]{2,60})"
                     r"|(?:must|should)\s+be\s+(?:located|based|living)\s+in\s+([^.;\n]{2,60})"
                     r"|(?:ubicad[oa]s|residentes)\s+en\s+([^.;\n]{2,60})|(?:wohnhaft|ansässig)\s+in\s+([^.;\n]{2,60})"
                     r"|\bim\s+(DACH)[- ]raum", re.I)


def post_language(text):
    words = re.findall(r"[a-zà-ÿ]+", text.lower())
    counts = {lang: sum(1 for w in words if w in sw) for lang, sw in STOPWORDS.items()}
    if re.search(r"[\u3040-\u30ff]", text):
        counts["japanese"] = 99
    elif re.search(r"[\u4e00-\u9fff]", text):
        counts["chinese"] = 99
    top = max(counts, key=counts.get)
    return top if counts[top] >= 3 and counts[top] >= 2 * counts.get("english", 0) else "english"


def language_block(job, cfg):
    """Why the user can't take this job for language or location, or None."""
    langs = {l.strip().lower() for l in cfg.get("languages") or ["english"]}
    text = f"{job.get('title', '')} {job.get('desc', '')}"
    low = text.lower()
    for lang, rx in LANGS.items():
        if lang in langs:
            continue
        if re.search(rf"(?:native|fluent|mother[- ]tongue|nativ[oae]s?|muttersprach\w*)\s+(?:in\s+)?(?:{rx})|(?:{rx})[- ]?(?:native|speaking|speaker|nativ[oae]|sprachig)", low):
            return f"needs {lang}"
    if "german" not in langs and "deutschsprachig" in low:
        return "needs german"
    lang = post_language(text)
    if lang not in langs:
        return f"post in {lang}"
    country = str(cfg.get("country") or "").strip().lower()
    if country:
        m = LOCATED.search(text)
        if m:
            where = next(g for g in m.groups() if g).lower()
            if country not in where and not re.search(r"worldwide|anywhere|any country|global", where):
                return "location requirement"
    return None


def client_place(job):
    loc = re.sub(r"^Location\s*", "", str(job.get("location") or "")).strip()
    return loc, str(job.get("place") or "").strip()


def avoided(job, cfg):
    """True if the client is in a country from avoid_countries (names, or 3-letter codes like IND)."""
    loc, place = client_place(job)
    for c in cfg.get("avoid_countries") or []:
        c = c.strip()
        if not c:
            continue
        if len(c) <= 3 and c.isupper():
            if place.startswith(c) or loc == c:
                return True
        elif c.lower() in f"{loc} {place}".lower():
            return True
    return False


def member_years(job):
    try:
        since = dt.datetime.strptime(str(job.get("memberSince") or ""), "%b %d, %Y").date()
    except ValueError:
        return None
    return (dt.date.today() - since).days / 365.25


def low_payer(job, cfg):
    """An old account with many hires but little spend: it hires and pays little."""
    hires, spent, years = num(job.get("hires")), job.get("spent_usd"), member_years(job)
    if hires is None or hires < 5 or spent is None or years is None or years < 1:
        return False
    return spent / hires < float(cfg.get("min_spend_per_hire", 0) or 0)


def drop_reason(job, cfg, stage, pre=False):
    """Return why a job fails the hard filters, or None if it passes. Missing fields never drop a job."""
    h = job_hours(job)
    if h >= float(cfg["max_hours"]):  # "yesterday" parses to exactly 24
        return "stale"
    if job.get("verified") is False:
        return "payment unverified"
    rng = proposals_range(job.get("proposals"))
    if rng and rng[1] > float(cfg.get("max_proposals") or MAX_PROPOSALS[stage]):
        return "too many proposals"
    text = text_of(job)
    for w in cfg.get("exclude_words") or []:
        if w and w.lower() in text:
            return f"excluded: {w}"
    for name, rx in RED_FLAGS:
        if re.search(rx, text):
            return f"red flag: {name}"
    if re.search(TEST_TASK, text) and not re.search(PAID_TEST, text):
        return "red flag: unpaid test task"
    if stage in STRICT and re.search(TOP_RATED_ONLY, text):
        return "red flag: top rated only"
    kind, val = job_budget(job)
    if val is not None:
        if val <= 10 and kind == "fixed":
            return "budget too low"
        if kind == "fixed" and val < float(cfg["min_budget_fixed"]):
            return "budget too low"
        if kind == "hourly" and val < float(cfg["min_rate_hourly"]):
            return "rate too low"
    if fit_of(job, skill_tokens(cfg)) < float(cfg.get("min_fit", 0) or 0):
        return "off-topic (low fit)"
    lb = language_block(job, cfg)
    if lb:
        return lb
    if avoided(job, cfg) and kind == "fixed":
        return "client region (fixed price)"
    if pre:
        return None
    given = [float(x) for x in (job.get("givenRatings") or []) if isinstance(x, (int, float))]
    if len(given) >= 3 and sum(given) / len(given) < float(cfg.get("min_given_rating", 0) or 0):
        return "client rates freelancers low"
    if stage != "first" and low_payer(job, cfg):
        return "client pays little per hire"
    if stage in STRICT and (num(job.get("jss")) or 0) > 0:
        return "client requires JSS"
    if stage in STRICT and re.search(r"top[- ]rated", str(job.get("talent") or "") + " " + str(job.get("rising") or ""), re.I):
        return "client requires Top Rated"
    posted, rate = num(job.get("jobsPosted")), num(job.get("hireRate"))
    if posted is not None and rate is not None and posted >= 5 and rate < 30:
        return "client rarely hires"
    rating, reviews = num(job.get("client_rating")), num(job.get("reviews"))
    if rating is not None and reviews is not None and reviews >= 3 and rating < 4.0:
        return "client rating low"
    c = num(job.get("connects"))
    if stage in STRICT and c is not None and c > float(cfg["max_connects_per_job"]):
        return "too many connects"
    if (num(job.get("interviewing")) or 0) >= 5:
        return "already interviewing 5+"
    if (num(job.get("jobHires")) or 0) > 0:
        return "hire already made"
    return None


def skill_tokens(cfg):
    toks = set()
    for s in cfg.get("skills") or []:
        toks.add(norm_token(s))
        toks.update(tokens(s))
    return {t for t in toks if t and t not in STOP}


PHRASE_SYN = [("artificial intelligence", "ai"), ("generative ai", "ai"), ("large language model", "llm"),
              ("natural language processing", "nlp"), ("machine learning", "ml"), ("ai agent", "agent")]
# Words that match too much on their own: they count half.
WEAK = {"ai", "api", "automation", "integration", "webhook", "workflow", "payment", "gateway", "development"}


def _strength(text, skills):
    low = str(text or "").lower()
    for a, b in PHRASE_SYN:
        low = low.replace(a, b)
    best = 0.0
    for t in tokens(low):
        if t in STOP or len(t) < 2:
            continue
        if any(tok_match(t, s) for s in skills):
            best = max(best, 0.5 if t in WEAK else 1.0)
    return best


def fit_of(job, skills):
    """0..1. Half from the job's skill tags, half from its title. 2 solid matches in each fills it."""
    if not skills:
        return 0.5
    skill_pts = sum(_strength(x, skills) for x in (job.get("skills") or []) if x)
    seen, title_pts = set(), 0.0
    for t in tokens(job.get("title")):
        if t not in seen:
            seen.add(t)
            title_pts += _strength(t, skills)
    return round(0.5 * min(1.0, skill_pts / 2) + 0.5 * min(1.0, title_pts / 2), 2)


def signals(job, cfg, stage):
    h = job_hours(job)
    mh = float(cfg["max_hours"]) or 24
    fresh = max(0.0, 1 - h / mh)

    rng = proposals_range(job.get("proposals"))
    if not rng:
        comp = 0.5
    else:
        hi = rng[1]
        comp = 1.0 if hi <= 5 else .75 if hi <= 10 else .45 if hi <= 15 else .25 if hi <= 20 else .1 if hi <= 50 else 0.0
    if num(job.get("interviewing")) == 0 and num(job.get("invites")) == 0:
        comp += 0.1

    verified = job.get("verified") is True
    spent = job.get("spent_usd")
    rate, rating, posted = num(job.get("hireRate")), num(job.get("client_rating")), num(job.get("jobsPosted"))
    client = 0.0
    client += .3 if verified else 0
    client += .2 if (spent or 0) > 0 else 0
    client += .2 if (rate or 0) >= 50 else 0
    client += .15 if (rating or 0) >= 4.5 else 0
    is_new = spent == 0 or (posted is not None and posted <= 1) or num(job.get("hires")) == 0
    well_written = len(str(job.get("desc") or "")) >= 300
    if verified and is_new and well_written and not avoided(job, cfg):
        client += .15  # a new client is a gamble worth taking only with a clear post from a low-risk region
    if avoided(job, cfg):
        client -= .3
    if low_payer(job, cfg):
        client -= .3

    kind, val = job_budget(job)
    if val is None:
        size = 0.3
    elif kind == "fixed":
        size = (val - 100) / (3000 - 100)
    else:
        size = (val - 15) / (80 - 15)

    clamp = lambda v: round(max(0.0, min(1.0, v)), 3)
    return {"fresh": clamp(fresh), "competition": clamp(comp), "client": clamp(client),
            "fit": clamp(fit_of(job, skill_tokens(cfg))), "size": clamp(size)}


def score_job(job, cfg, stage):
    sig = signals(job, cfg, stage)
    w = weights_of(cfg, stage)
    total = sum(w[k] * sig[k] for k in w) / max(1.0, sum(w.values())) * 100
    return round(total, 1), sig


def why_of(job, sig):
    h = job_hours(job)
    age = f"{max(1, round(h * 60))}m" if h < 1 else f"{round(h)}h"
    kind, val = job_budget(job)
    budget = f"{short_money(val)} fixed" if kind == "fixed" else (f"{short_money(val)}/hr" if val else "hourly ?")
    if kind == "fixed" and val is None:
        budget = "fixed ?"
    spent, rate = job.get("spent_usd"), num(job.get("hireRate"))
    if spent is None and rate is None:
        client = "client ?"
    elif not spent and num(job.get("hires")) in (None, 0):
        client = "new client"
    else:
        client = f"client {short_money(spent)} spent" + (f", {rate:.0f}% hire" if rate is not None else "")
    loc, place = client_place(job)
    where = (place[:3] if place[:3].isupper() else loc or place.split(" ")[0])[:14]
    parts = [f"{age} old", f"{proposals_label(proposals_range(job.get('proposals')))} props", budget, client + (f" ({where})" if where else ""), f"fit {sig['fit']:.1f}"]
    if num(job.get("bidAvg")):
        parts.insert(3, f"avg bid {short_money(num(job.get('bidAvg')))}")
    return " · ".join(parts)


# ---------------------------------------------------------------- commands

def cmd_init(a):
    p = state("config.json")
    if p.exists():
        print(p)
        print("exists already; left unchanged", file=sys.stderr)
        return
    save_json(p, DEFAULTS)
    print(p)


def parse_value(raw, existing):
    if isinstance(existing, list):
        return [v.strip() for v in raw.split(",") if v.strip()]
    low = raw.strip().lower()
    if low in ("true", "yes", "on"):
        return True
    if low in ("false", "no", "off"):
        return False
    if low in ("null", "none"):
        return None
    if re.fullmatch(r"-?\d+", raw.strip()):
        return int(raw)
    if re.fullmatch(r"-?\d+\.\d+", raw.strip()):
        return float(raw)
    return raw


def cmd_config(a):
    if a.action == "show":
        p = state("config.json")
        if not p.exists():
            die("no config yet. Run: strike.py init")
        out(load_config())
        return
    if not a.pairs:
        die("config set needs key=value pairs")
    cfg = load_config()
    for pair in a.pairs:
        if "=" not in pair:
            die(f"not key=value: {pair}")
        key, raw = pair.split("=", 1)
        parts = key.strip().split(".")
        node = cfg
        for p in parts[:-1]:
            if not isinstance(node.get(p), dict):
                node[p] = {}
            node = node[p]
        leaf = parts[-1]
        node[leaf] = parse_value(raw, node.get(leaf, DEFAULTS.get(leaf) if len(parts) == 1 else None))
        if key == "stage" and node[leaf] not in STAGES + ("auto",):
            die(f"stage must be auto or one of {', '.join(STAGES)}")
    save_json(state("config.json"), cfg)
    keys = [pr.split("=", 1)[0].strip() for pr in a.pairs]
    out({k: _get(cfg, k) for k in keys})


def _get(cfg, dotted):
    node = cfg
    for p in dotted.split("."):
        node = node.get(p) if isinstance(node, dict) else None
    return node


def detect_stage(jobs, jss, earned, badge):
    b = (badge or "").lower()
    if "top rated" in b or "expert-vetted" in b or "expert vetted" in b:
        return "top", f"badge: {badge}"
    if not jobs:
        return "first", "0 completed jobs"
    if jobs >= 5 and jss is not None and jss >= 90:
        return "rising", f"{jobs} jobs, JSS {jss:.0f}"
    why = f"{jobs} jobs" + (f", JSS {jss:.0f}" if jss is not None else ", no JSS yet")
    return "early", why


def cmd_stage(a):
    cfg = load_config()
    s, why = detect_stage(a.jobs or 0, a.jss, a.earned, a.badge)
    cfg["stage_detected"] = s
    save_json(state("config.json"), cfg)
    note = "" if cfg.get("stage", "auto") == "auto" else f" (config forces stage={cfg['stage']})"
    out({"stage": s, "why": why + note, "active": stage_of(cfg)})


def build_terms(cfg, stage):
    seen, result = set(), []

    def add(t):
        t = re.sub(r"\s+", " ", t.strip().lower())
        if t and t not in seen and len(result) < 15:
            seen.add(t)
            result.append(t)

    for t in cfg.get("terms") or []:
        add(t)
    skills = [s.strip().lower() for s in cfg.get("skills") or [] if s.strip()]
    stoks = skill_tokens(cfg)
    top = skills[:3]
    pairs = []
    for pat in BUYER_PATTERNS:
        word = pat.replace("{s}", "").strip()
        for s in top:
            if word in s:
                continue
            pairs.append(pat.format(s=s))
    phrases = []
    for trig, ps in PHRASES:
        if stoks & trig or any(t in s for s in skills for t in trig):
            phrases += ps
    # Short terms find the most fresh jobs: "n8n" found 10 posted in the last hours, "n8n quick fix" found 2.
    # So: broad buyer phrases and bare skill names first, skill + buyer-word pairs last.
    bare = [s for s in skills if len(s.split()) <= 2][:8]
    queues = [phrases, bare]
    while any(queues) and len(result) < 15:
        for q in queues:
            if q:
                add(q.pop(0))
    for t in pairs:  # only if room is left
        add(t)
    return result


def cmd_terms(a):
    cfg = load_config()
    stage = stage_of(cfg)
    terms = build_terms(cfg, stage)
    if not terms:
        die("no terms: add skills first (strike.py config set skills=python,n8n)")
    from urllib.parse import quote_plus
    extra = STAGE_EXTRA[stage]
    if a.plain:
        print("\n".join(terms))
        return
    out({"stage": stage, "extra": extra, "terms": terms,
         "urls": [SEARCH_URL.format(q=quote_plus(t)) + extra for t in terms]})


# ---------------------------------------------------------------- clipboard
# Browser tool results are cut at about 1 KB, so copy.js puts the JSON on the clipboard and
# `stash --clip` reads it. `clip save` first backs up whatever the user had copied; stash restores it.

def _clip_cmds():
    import shutil
    if sys.platform == "darwin":
        return ["pbpaste"], ["pbcopy"]
    if os.name == "nt":
        return (["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"],
                ["powershell", "-NoProfile", "-Command", "$input | Set-Clipboard"])
    if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-paste"):
        return ["wl-paste", "--no-newline"], ["wl-copy"]
    if shutil.which("xclip"):
        return ["xclip", "-selection", "clipboard", "-o"], ["xclip", "-selection", "clipboard"]
    if shutil.which("xsel"):
        return ["xsel", "-ob"], ["xsel", "-ib"]
    die("no clipboard tool found (need pbpaste, wl-paste, xclip or xsel). Use the get_page_text fallback.")


def clip_read():
    import subprocess
    r = subprocess.run(_clip_cmds()[0], capture_output=True)
    if r.returncode:
        die(f"could not read the clipboard: {r.stderr.decode(errors='ignore').strip()}")
    return r.stdout.decode("utf-8", errors="replace")


def clip_write(text):
    import subprocess
    subprocess.run(_clip_cmds()[1], input=text.encode("utf-8"), check=False)


def cmd_clip(a):
    p = state("clip-backup.txt")
    if a.action == "save":
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(clip_read(), encoding="utf-8")
        out({"saved": True})
    else:
        restore_clip()
        out({"restored": True})


def restore_clip():
    p = state("clip-backup.txt")
    if p.exists():
        clip_write(p.read_text(encoding="utf-8"))
        p.unlink()


def _read_payload(src):
    if src == "@clip":
        raw = clip_read()
    else:
        raw = sys.stdin.read() if src == "-" else Path(src).expanduser().read_text(encoding="utf-8")
    data = json.loads(raw)
    while isinstance(data, str):  # the browser tool returns a JSON string; it may arrive double-encoded
        data = json.loads(data)
    flat = []
    for item in data if isinstance(data, list) else [data]:
        if isinstance(item, str):
            item = json.loads(item)
        if isinstance(item, list):
            flat.extend(item)
        elif isinstance(item, dict):
            flat.append(item)
    return flat


def cmd_stash(a):
    name = {"tiles": "tiles.json", "details": "details.json"}[a.kind]
    if a.clip:
        a.file = "@clip"
    if not a.file:
        die("give a file, - for stdin, or --clip")
    try:
        items = _read_payload(a.file)
    except (OSError, json.JSONDecodeError) as e:
        die(f"could not read {'the clipboard' if a.clip else a.file}: {e}")
    finally:
        if a.clip:
            restore_clip()
    stamp = now().isoformat(timespec="seconds")
    cur = {} if a.reset else {j["id"]: j for j in load_json(state(name), []) if j.get("id")}
    added = errors = 0
    for it in items:
        if it.get("error") or not it.get("id"):
            errors += 1
            continue
        it.setdefault("scanned_at", stamp)
        if a.kind == "tiles" and not it.get("url"):
            it["url"] = f"https://www.upwork.com/jobs/{it['id']}"
        old = cur.get(it["id"])
        if old is None:
            added += 1
            if a.kind == "tiles":
                it["terms"] = list(dict.fromkeys(([it["term"]] if it.get("term") else []) + (it.pop("also", None) or [])))
            cur[it["id"]] = it
            continue
        if a.kind == "tiles":
            terms = list(dict.fromkeys((old.get("terms") or []) + ([it["term"]] if it.get("term") else []) + (it.pop("also", None) or [])))
            newer = it if job_hours(it) <= job_hours(old) else old
            cur[it["id"]] = dict(newer, terms=terms)
        else:
            cur[it["id"]] = it
    # Drop tiles that have gone stale since they were stashed, so old scans never look fresh.
    if a.kind == "tiles":
        mh = float(load_config(required=False)["max_hours"])
        cur = {k: v for k, v in cur.items() if job_hours(v) <= max(mh, 24) * 2}
    save_json(state(name), list(cur.values()))
    out({"file": str(state(name)), "received": len(items), "new": added, "errors": errors, "total": len(cur)})


def rank_jobs(cfg, pre=False):
    stage = stage_of(cfg)
    tiles = load_json(state("tiles.json"), [])
    if not tiles:
        die("no tiles yet. Run scan.js, then: strike.py stash tiles <file>")
    details = {d["id"]: d for d in load_json(state("details.json"), []) if d.get("id")}
    seen = load_json(state("seen.json"), {})
    kept, drops = [], {}
    for t in tiles:
        if t.get("id") in seen:
            drops["seen before"] = drops.get("seen before", 0) + 1
            continue
        job = merge(t, None if pre else details.get(t["id"]))
        r = drop_reason(job, cfg, stage, pre=pre)
        if r:
            key = r.split(":")[0] if r.startswith(("excluded", "red flag")) else ("language" if r.startswith(("needs ", "post in")) else r)
            drops[key] = drops.get(key, 0) + 1
            continue
        score, sig = score_job(job, cfg, stage)
        job["score"], job["signals"] = score, sig
        job["hours_now"] = job_hours(job)
        job["why"] = why_of(job, sig)
        job["partial"] = not job.get("detailed") or any(job.get(k) is None for k in ("hireRate", "connects", "client_rating"))
        kept.append(job)
    kept.sort(key=lambda j: (-j["score"], j["hours_now"]))
    return stage, tiles, kept, drops


def cmd_rank(a):
    cfg = load_config()
    stage, tiles, kept, drops = rank_jobs(cfg, pre=a.pre)
    if a.pre:
        urls = [j["url"] for j in kept[: int(cfg["pre_detail"])]]
        out({"stage": stage, "tiles": len(tiles), "passed": len(kept), "dropped": drops,
             "urls": urls, "batches": [urls[i:i + 10] for i in range(0, len(urls), 10)]})
        return
    top = kept[: int(cfg["target"])]
    terms = sorted({t for j in tiles for t in (j.get("terms") or [])})
    data = {"generated": now().isoformat(timespec="seconds"), "stage": stage, "terms": terms,
            "tiles": len(tiles), "kept": len(kept), "dropped": drops, "jobs": top}
    save_json(state("ranked.json"), data)
    out({"file": str(state("ranked.json")), "stage": stage, "tiles": len(tiles), "kept": len(kept),
         "shortlisted": len(top), "dropped": drops,
         "jobs": [f"{i + 1}. {j['score']:.0f} · {j.get('title', '')[:60]} · {j['why']}" for i, j in enumerate(top)]})


# ---------------------------------------------------------------- proof

RX_NUMBER = re.compile(r"(?:\$\s?\d|\d[\d,.]*\s?(?:%|k\b|x\b|ms\b|h\b|hrs?\b|rows|users|requests|commits)|\b\d{2,}[\d,]*\b)", re.I)
RX_PATH = re.compile(r"(?:[\w.-]+/)+[\w.-]+\.\w{1,5}\b|`[^`]+\.(?:py|go|js|ts|md|sql|json|yml|yaml)`")
RX_COMMIT = re.compile(r"\b[0-9a-f]{7,40}\b|\bcommits?\b|\bPR\s?#\d+|\bpull request\b", re.I)


def md_files(root, include_raw):
    root = Path(root).expanduser()
    if not root.exists():
        return
    for dirpath, dirnames, filenames in os.walk(root):
        rel = Path(dirpath).relative_to(root)
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        if not include_raw and rel.parts[:1] == ("raw",):
            dirnames[:] = []
            continue
        if include_raw == "only" and rel.parts[:1] != ("raw",):
            continue
        for f in filenames:
            if f.endswith(".md"):
                p = Path(dirpath) / f
                try:
                    if p.stat().st_size <= MAX_FILE:
                        yield p
                except OSError:
                    pass


# Proof is the user's own work. Notes about other people's work (sources, transcripts, clippings) rank lower.
OWN_WORK = re.compile(r"(?:^|/)(?:proof|projects?|portfolio|case[- ]stud(?:y|ies)|work|clients?|repos?|experience)(?:/|$)", re.I)
NOT_OWN = re.compile(r"(?:^|/)(?:sources?|transcripts?|clippings?|inbox|raw|references?|books?|highlights|readwise)(?:/|$)|transcript", re.I)


def path_weight(p):
    s = str(p).replace(os.sep, "/")
    w = 1.0
    if OWN_WORK.search(s):
        w *= 1.5
    if NOT_OWN.search(s):
        w *= 0.35
    if p.name.lower() in ("log.md", "index.md"):
        w *= 0.6
    return w


def search_brain(brains, query, k=3, include_raw=False):
    q = []
    for t in tokens(query):
        if t not in STOP and len(t) > 1 and t not in q:
            q.append(t)
    if not q:
        return []
    files, df = [], {t: 0 for t in q}
    for b in brains:
        for p in md_files(b, include_raw):
            try:
                lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
            except OSError:
                continue
            low = [l.lower() for l in lines]
            present = {t for t in q if any(t in l for l in low)}
            if not present:
                continue
            for t in present:
                df[t] += 1
            files.append((p, lines, low))
    n = max(1, len(files))
    idf = {t: math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5)) for t in q}
    cands = []
    for p, lines, low in files:
        in_fm = bool(lines) and lines[0].strip() == "---"
        for i, l in enumerate(low):
            if in_fm:
                if i > 0 and l.strip() == "---":
                    in_fm = False
                continue
            if not any(t in l for t in q):
                continue
            win = lines[i:i + 4]
            text = " ".join(low[i:i + 4])
            score = 0.0
            hit = 0
            for t in q:
                tf = len(re.findall(r"(?<![a-z0-9])" + re.escape(t), text))
                if tf:
                    hit += 1
                    score += idf[t] * tf * 2.2 / (tf + 1.2)
            score *= 1 + 0.5 * (hit - 1)
            joined = " ".join(win)
            score += 0.8 if RX_NUMBER.search(joined) else 0
            score += 0.6 if RX_PATH.search(joined) else 0
            score += 0.4 if RX_COMMIT.search(joined) else 0
            if any(t in p.stem.lower() for t in q):
                score += 0.5
            score *= path_weight(p)
            cands.append((score, str(p), i + 1, win))
    cands.sort(key=lambda c: -c[0])
    picked = []
    for c in cands:
        if any(c[1] == o[1] and abs(c[2] - o[2]) < 6 for o in picked):
            continue
        if sum(1 for o in picked if o[1] == c[1]) >= 2:
            continue
        picked.append(c)
        if len(picked) == k:
            break
    return picked


def brains_of(cfg, override):
    b = override or cfg.get("brain") or []
    return [str(Path(x).expanduser()) for x in ([b] if isinstance(b, str) else b)]


def cmd_proof(a):
    cfg = load_config(required=False)
    brains = brains_of(cfg, a.brain)
    if not brains:
        die("no brain configured. Run: strike.py brain find, then config set brain=<path>")
    hits = search_brain(brains, a.query, k=a.k)
    if not hits:
        hits = search_brain(brains, a.query, k=a.k, include_raw="only")
    if not hits:
        print("no proof found. Write the gap as [add: ...]")
        return
    homes = str(Path.home())
    for score, path, line, win in hits:
        shown = path.replace(homes, "~", 1)
        print(f"{shown}:{line}  (score {score:.1f})")
        for w in win:
            w = w.rstrip()
            if w.strip():
                print("  " + (w[:180] + "…" if len(w) > 180 else w))
        print()


def cmd_brain(a):
    roots = [Path(r).expanduser() for r in (a.root or ["~/Desktop", "~/Documents", "~"])]
    found = []
    def is_brain(d):
        if (d / ".obsidian").is_dir():
            return True
        return ((d / "CLAUDE.md").exists() or (d / "AGENTS.md").exists()) and (d / "wiki").is_dir()
    def scan(d, depth):
        try:
            entries = [e for e in os.scandir(d) if e.is_dir(follow_symlinks=False)]
        except OSError:
            return
        for e in entries:
            if e.name.startswith(".") or e.name in ("Library", "node_modules", "Applications", "Pictures", "Music", "Movies"):
                continue
            p = Path(e.path)
            if is_brain(p) and str(p) not in found:
                found.append(str(p))
            if depth > 1:
                scan(p, depth - 1)
    for r in roots:
        scan(r, 2)
    res = []
    for f in found:
        try:
            count = sum(1 for _ in md_files(f, True))
        except OSError:
            count = 0
        res.append({"path": f, "notes": count, "obsidian": (Path(f) / ".obsidian").is_dir()})
    res.sort(key=lambda r: -r["notes"])
    out(res)


# ---------------------------------------------------------------- render, check, seen

def fit_line(s, width=90):
    return s if len(s) <= width else s[: width - 1].rstrip() + "…"


def cmd_render(a):
    cfg = load_config()
    ranked = load_json(state("ranked.json"), None)
    if not ranked:
        die("nothing ranked yet. Run: strike.py rank")
    jobs = ranked["jobs"]
    tpl_path = SKILL_DIR / "assets" / "shortlist.md"
    tpl = tpl_path.read_text(encoding="utf-8")
    t = now()
    blocks = []
    offer = str(cfg.get("offer") or "").strip()
    for i, j in enumerate(jobs, 1):
        kind, val = job_budget(j)
        budget = (f"{short_money(val)} fixed" if kind == "fixed" else f"{short_money(val)}/hr") if val else kind
        h = j.get("hours_now", job_hours(j))
        age = f"{max(1, round(h * 60))}m" if h < 1 else f"{round(h)}h"
        props = proposals_label(proposals_range(j.get("proposals")))
        tail = f" · {budget} · {age} · {props}"
        head = f"## {i} · "
        room = 90 - len(head) - len(tail)
        title = re.sub(r"\s+", " ", str(j.get("title", "")).strip())
        if len(title) > room:
            title = title[: max(8, room - 1)].rstrip() + "…"
        url = str(j.get("url", "")).replace("https://www.", "").replace("https://", "")
        lines = [head + title + tail, url, "H ", "S ", "P ", "O " + fit_line(offer, 88), "A "]
        blocks.append("\n".join(lines))
    body = tpl.replace("{{date}}", t.strftime("%Y-%m-%d %H:%M")).replace("{{stage}}", ranked.get("stage", "?"))
    body = body.replace("{{count}}", str(len(jobs))).replace("{{jobs}}", "\n\n".join(blocks))
    folder = Path(a.out or cfg.get("out") or "~/Documents/strike").expanduser()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"strike-{t.strftime('%Y-%m-%d-%H%M')}.md"
    path.write_text(body.rstrip("\n") + "\n", encoding="utf-8")
    print(path)


BANNED = [r"\bI am\b", r"\bI'm a\b", r"\bI have \d+\+? years\b", r"\byears of experience\b", r"\bDear\b", r"\bHope you(?:'re| are) well\b"]


def cmd_check(a):
    text = Path(a.file).expanduser().read_text(encoding="utf-8")
    problems, gaps = [], 0
    jobs = re.split(r"^(?=## \d+ · )", text, flags=re.M)
    count = 0
    for block in jobs:
        if not block.startswith("## "):
            continue
        count += 1
        n = block.split("·")[0].replace("#", "").strip()
        codes = {}
        for line in block.splitlines():
            if len(line) > 90:
                problems.append(f"job {n}: line over 90 chars: {line[:40]}…")
            m = re.match(r"^([HSPOA]) (.*)$", line) or re.match(r"^([HSPOA])$", line)
            if m:
                codes[m.group(1)] = (m.group(2) if m.lastindex and m.lastindex >= 2 else "").strip()
        for c in "HSPOA":
            if not codes.get(c):
                problems.append(f"job {n}: {c} line is empty")
        words = sum(len(v.split()) for v in codes.values())
        if words > 60:
            problems.append(f"job {n}: {words} words (max 60)")
        joined = " ".join(codes.values())
        for rx in BANNED:
            if re.search(rx, joined, re.I if "Dear" not in rx else 0):
                problems.append(f"job {n}: banned phrase /{rx}/")
        gaps += len(re.findall(r"\[add:", joined))
    out({"jobs": count, "problems": problems, "gaps_marked": gaps, "ok": not problems})
    if problems:
        sys.exit(1)


def cmd_seen(a):
    ranked = load_json(state("ranked.json"), None)
    if not ranked:
        die("nothing ranked yet. Run: strike.py rank")
    seen = load_json(state("seen.json"), {})
    today = dt.date.today()
    cutoff = today - dt.timedelta(days=30)
    seen = {k: v for k, v in seen.items() if _date(v) and _date(v) >= cutoff}
    for j in ranked["jobs"]:
        seen[j["id"]] = today.isoformat()
    save_json(state("seen.json"), seen)
    line = (f"{now().isoformat(timespec='minutes')} stage={ranked.get('stage')} terms={len(ranked.get('terms', []))} "
            f"tiles={ranked.get('tiles')} kept={ranked.get('kept')} shortlisted={len(ranked['jobs'])}")
    with open(state("runs.log"), "a", encoding="utf-8") as f:
        f.write(line + "\n")
    out({"seen": len(seen), "added": len(ranked["jobs"]), "log": line})


def _date(s):
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


# ---------------------------------------------------------------- panel

# Limits the panel can edit: (key, label, type, hint)
PANEL_SETTINGS = [
    ("max_proposals", "Max proposals on a job", "number", "Jobs past this tier are skipped. Upwork tiers: 5, 10, 15, 20, 50."),
    ("max_hours", "Max hours since posted", "number", "Upwork shows 24 to 48 h as 'yesterday': use 48 to include it."),
    ("max_connects_per_job", "Max Connects per job", "number", "At first and early stages, pricier jobs are skipped."),
    ("min_fit", "Min fit to your skills (0 to 1)", "number", "Lower finds more, with more noise."),
    ("min_budget_fixed", "Min fixed budget ($)", "number", "Fixed-price jobs under this are skipped."),
    ("min_rate_hourly", "Min hourly rate ($)", "number", "Hourly jobs whose top rate is under this are skipped."),
    ("target", "Jobs per shortlist", "number", "How many ranked jobs to keep."),
    ("connects_left", "Your Connects balance", "number", "Shown after each job's cost."),
    ("avoid_countries", "Client countries to avoid", "list", "Names or 3-letter codes, comma-separated."),
]
MANUAL_CHECKS = [
    "Past hires: a mix of countries and ratings. Skip if they hire one country or only Top Rated Plus.",
    "Feedback text from past freelancers reads well, not just the stars.",
    "New client with no history: the post is clear and specific.",
    "You can deliver the offer in the O line on this job.",
]


def latest_shortlist(cfg):
    folder = Path(cfg.get("out") or "~/Documents/strike").expanduser()
    files = sorted(folder.glob("strike-*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0] if files else None


def parse_shortlist(path):
    """{job_id: [coded lines]} from a filled shortlist file."""
    scripts = {}
    if not path:
        return scripts
    for block in re.split(r"^(?=## \d+ · )", path.read_text(encoding="utf-8"), flags=re.M):
        m = re.search(r"~0[0-9a-z]+", block, re.I)
        if block.startswith("## ") and m:
            scripts[m.group(0)] = [l for l in block.splitlines() if re.match(r"^[HSPOA] \S", l)]
    return scripts


def job_checks(j, cfg, stage):
    out = []
    add = lambda level, text: out.append({"level": level, "text": text})
    rng = proposals_range(j.get("proposals"))
    cap = float(cfg.get("max_proposals") or MAX_PROPOSALS[stage])
    if rng:
        hi = rng[1]
        add("ok" if hi <= 15 else "warn" if hi <= cap else "bad",
            f"Proposals {proposals_label(rng)}: your max is {cap:.0f}." + (" Few rivals: apply now." if hi <= 5 else ""))
    c, left = num(j.get("connects")), num(cfg.get("connects_left"))
    if c is not None:
        add("ok" if c <= float(cfg["max_connects_per_job"]) else "warn",
            f"Costs {c:.0f} Connects" + (f", {left - c:.0f} left after." if left else "."))
    if num(j.get("interviewing")):
        add("warn", f"Client is already interviewing {num(j.get('interviewing')):.0f}.")
    avg = num(j.get("bidAvg"))
    if avg:
        add("ok", f"Others bid ${num(j.get('bidLow')) or 0:.0f} to ${num(j.get('bidHigh')) or 0:.0f}, average ${avg:.0f}. "
                  "Bid near the average, not the low.")
    if avoided(j, cfg):
        add("warn", "Client is in a country on your avoid list (hourly, so not dropped).")
    if low_payer(j, cfg):
        add("warn", "Client has hired many but spent little per hire.")
    given = [float(x) for x in (j.get("givenRatings") or []) if isinstance(x, (int, float))]
    if given:
        g = sum(given) / len(given)
        add("ok" if g >= float(cfg.get("min_given_rating") or 0) else "bad",
            f"Client gives freelancers {g:.1f} stars on average ({len(given)} ratings).")
    if j.get("verified") is True:
        add("ok", "Payment verified.")
    if j.get("questions"):
        add("warn", "The proposal asks screening questions. Answer them; the Loom link goes in the cover letter.")
    if j.get("partial"):
        add("warn", "Some client fields were missing on the page.")
    return out


def _n(v, fmt="{:.0f}"):
    v = num(v)
    return fmt.format(v) if v is not None else None


def panel_data(cfg):
    ranked = load_json(state("ranked.json"), {}) or {}
    stage = ranked.get("stage") or stage_of(cfg)
    short = latest_shortlist(cfg)
    scripts = parse_shortlist(short)
    cap = int(cfg.get("max_proposals") or MAX_PROPOSALS[stage])
    jobs = []
    for i, j in enumerate(ranked.get("jobs", []), 1):
        kind, val = job_budget(j)
        h = j.get("hours_now", job_hours(j))
        age = f"{max(1, round(h * 60))}m ago" if h < 1 else f"{round(h)}h ago"
        c, left = num(j.get("connects")), num(cfg.get("connects_left"))
        avg = num(j.get("bidAvg"))
        given = [float(x) for x in (j.get("givenRatings") or []) if isinstance(x, (int, float))]
        loc, place = client_place(j)
        jobs.append({
            "n": i, "id": j.get("id"), "title": j.get("title", ""), "url": j.get("url", ""), "why": j.get("why", ""),
            "score": round(j.get("score", 0)), "age": age,
            "proposals": proposals_label(proposals_range(j.get("proposals"))),
            "script": scripts.get(j.get("id"), []),
            "file": short.name if short else "",
            "checks": job_checks(j, cfg, stage),
            "stats": {
                "proposals": j.get("proposals") or "?", "maxProposals": cap,
                "connects": _n(c) or "?", "connectsAfter": int(left - c) if (c is not None and left) else None,
                "maxConnects": cfg["max_connects_per_job"],
                "suggestedBid": (f"${avg:.0f}" + ("/hr" if kind == "hourly" else "")) if avg else "?",
                "bidRange": f"low ${num(j.get('bidLow')) or 0:.0f} · high ${num(j.get('bidHigh')) or 0:.0f}" if avg else "no bids shown",
                "budget": short_money(val) if val else "?", "type": kind,
                "age": age, "maxHours": cfg["max_hours"],
                "interviewing": _n(j.get("interviewing")) or "?", "invites": _n(j.get("invites")),
                "spent": short_money(j.get("spent_usd")) if j.get("spent_usd") is not None else "?",
                "hires": _n(j.get("hires")), "hireRate": _n(j.get("hireRate"), "{:.0f}%"),
                "rating": f"{num(j.get('client_rating')):.1f}" if num(j.get("client_rating")) else "no reviews",
                "given": f"gives {sum(given) / len(given):.1f} stars" if given else "",
                "country": (place[:3] if place[:3].isupper() else loc or place) or "?",
                "memberSince": j.get("memberSince"),
                "fit": f"{(j.get('signals') or {}).get('fit', 0):.2f}", "minFit": cfg.get("min_fit"),
            },
        })
    settings = [{"key": k, "label": lab, "type": t, "hint": hint,
                 "value": cfg.get(k) if cfg.get(k) is not None else (cap if k == "max_proposals" else "")}
                for k, lab, t, hint in PANEL_SETTINGS]
    return {"generated": (ranked.get("generated") or "")[:16].replace("T", " "), "stage": stage, "jobs": jobs,
            "connectsLeft": cfg.get("connects_left") or 0, "settings": settings, "manual": MANUAL_CHECKS}


def apply_settings(cfg, body):
    """Validate panel edits and write them to the config. Returns the changed keys."""
    allowed = {k: t for k, _, t, _ in PANEL_SETTINGS}
    changed = {}
    if not isinstance(body, dict):
        raise ValueError("expected a JSON object")
    for k, v in body.items():
        if k not in allowed:
            raise ValueError(f"not editable: {k}")
        if allowed[k] == "list":
            if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                raise ValueError(f"{k} must be a list of text")
            v = [x.strip()[:40] for x in v if x.strip()][:30]
        else:
            if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or v < 0 or v > 100000:
                raise ValueError(f"{k} must be a number from 0 to 100000")
            if k == "min_fit" and v > 1:
                raise ValueError("min_fit must be from 0 to 1")
            v = int(v) if float(v).is_integer() and k != "min_fit" else float(v)
        if cfg.get(k) != v:
            cfg[k] = changed[k] = v
    if changed:
        save_json(state("config.json"), cfg)
    return changed


def make_server(port=0, idle_minutes=30):
    """A local-only server for the panel. A random token in the URL guards the API."""
    import http.server
    import secrets
    import threading
    import time
    token = secrets.token_urlsafe(18)
    page = (SKILL_DIR / "assets" / "panel.html").read_text(encoding="utf-8")
    last = [time.time()]

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="application/json"):
            data = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", f"{ctype}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def _authed(self):
            return secrets.compare_digest(self.headers.get("X-Strike-Token", ""), token)

        def do_GET(self):
            last[0] = time.time()
            path = self.path.split("?")[0]
            if path == "/":
                self._send(200, page, "text/html")
            elif path == "/api/data":
                if self._authed():
                    self._send(200, json.dumps(panel_data(load_config())))
                else:
                    self._send(403, json.dumps({"error": "forbidden"}))
            else:
                self._send(404, json.dumps({"error": "not found"}))

        def do_POST(self):
            last[0] = time.time()
            if self.path != "/api/config" or not self._authed():
                return self._send(403, json.dumps({"error": "forbidden"}))
            try:
                n = min(int(self.headers.get("Content-Length", 0) or 0), 20000)
                changed = apply_settings(load_config(), json.loads(self.rfile.read(n) or b"{}"))
                self._send(200, json.dumps({"saved": changed}))
            except (ValueError, json.JSONDecodeError) as e:
                self._send(400, json.dumps({"error": str(e)}))

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)

    def watchdog():
        while True:
            time.sleep(5)
            if time.time() - last[0] > idle_minutes * 60:
                srv.shutdown()
                return

    threading.Thread(target=watchdog, daemon=True).start()
    return srv, token


def cmd_panel(a):
    import webbrowser
    load_config()
    srv, token = make_server(a.port, a.minutes)
    url = f"http://127.0.0.1:{srv.server_address[1]}/?t={token}" + (f"#job-{a.job}" if a.job else "")
    print(url, flush=True)
    if not a.no_open:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    print("panel closed", flush=True)


# ---------------------------------------------------------------- cli

def main(argv=None):
    ap = argparse.ArgumentParser(prog="strike.py", description="Find fresh Upwork jobs you can win.")
    ap.add_argument("--version", action="version", version=f"strike {VERSION}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init", help="create the config").set_defaults(fn=cmd_init)

    c = sub.add_parser("config", help="show or set config")
    c.add_argument("action", choices=["show", "set"])
    c.add_argument("pairs", nargs="*", help="key=value (lists comma-separated, dotted keys ok)")
    c.set_defaults(fn=cmd_config)

    s = sub.add_parser("stage", help="work out the stage from profile numbers")
    s.add_argument("--jobs", type=int, default=0)
    s.add_argument("--jss", type=float)
    s.add_argument("--earned", type=float)
    s.add_argument("--badge", default="")
    s.set_defaults(fn=cmd_stage)

    t = sub.add_parser("terms", help="print the search terms")
    t.add_argument("--plain", action="store_true", help="one term per line")
    t.set_defaults(fn=cmd_terms)

    st = sub.add_parser("stash", help="merge browser JSON into state")
    st.add_argument("kind", choices=["tiles", "details"])
    st.add_argument("file", nargs="?", help="JSON file, or - for stdin")
    st.add_argument("--clip", action="store_true", help="read the clipboard (after copy.js), then restore it")
    st.add_argument("--reset", action="store_true", help="start a fresh file instead of merging")
    st.set_defaults(fn=cmd_stash)

    cl = sub.add_parser("clip", help="back up or restore the clipboard around copy.js")
    cl.add_argument("action", choices=["save", "restore"])
    cl.set_defaults(fn=cmd_clip)

    r = sub.add_parser("rank", help="filter and score jobs")
    r.add_argument("--pre", action="store_true", help="tiles only: print URLs to fetch in detail")
    r.set_defaults(fn=cmd_rank)

    p = sub.add_parser("proof", help="search the brain for proof")
    p.add_argument("query")
    p.add_argument("--brain", action="append", help="brain path (repeatable); default: config")
    p.add_argument("-k", type=int, default=3)
    p.set_defaults(fn=cmd_proof)

    b = sub.add_parser("brain", help="find second-brain vaults")
    b.add_argument("action", choices=["find"])
    b.add_argument("--root", action="append", help="folder to search (repeatable)")
    b.set_defaults(fn=cmd_brain)

    rd = sub.add_parser("render", help="write the shortlist file")
    rd.add_argument("--out", help="output folder; default: config out")
    rd.set_defaults(fn=cmd_render)

    ck = sub.add_parser("check", help="lint a filled shortlist")
    ck.add_argument("file")
    ck.set_defaults(fn=cmd_check)

    sub.add_parser("seen", help="record the shortlist so the next run skips it").set_defaults(fn=cmd_seen)

    pn = sub.add_parser("panel", help="open the apply panel in the browser (local only)")
    pn.add_argument("job", nargs="?", type=int, help="shortlist number to open first")
    pn.add_argument("--port", type=int, default=0, help="default: any free port")
    pn.add_argument("--minutes", type=int, default=30, help="close after this many idle minutes")
    pn.add_argument("--no-open", action="store_true", help="print the URL without opening a browser")
    pn.set_defaults(fn=cmd_panel)

    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
