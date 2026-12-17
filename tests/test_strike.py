"""Tests for strike.py. Run: python3 -m unittest discover tests"""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = Path(__file__).resolve().parent / "fixtures"
spec = importlib.util.spec_from_file_location("strike", ROOT / "skills/strike/scripts/strike.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)

SKILLS = "n8n,python,golang,ai agent,rag,llm,api integration,webhook,payment gateway,stripe,fastapi,postgresql,automation,zapier,make.com"


def run(*argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        S.main(list(argv))
    text = buf.getvalue()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text.strip()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        os.environ["STRIKE_HOME"] = str(self.tmp / "state")
        run("init")
        run("config", "set", f"skills={SKILLS}", f"out={self.tmp / 'out'}", "offer=72h prototype or refund", "avoid_countries=India,IND")
        run("stash", "tiles", str(FIX / "tiles.json"))
        run("stash", "details", str(FIX / "details.json"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)
        os.environ.pop("STRIKE_HOME", None)

    def ranked_titles(self):
        run("rank")
        data = json.loads((self.tmp / "state" / "ranked.json").read_text())
        return [j["title"] for j in data["jobs"]], data


class HoursAgo(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(S.hours_ago("5 minutes ago"), 0.08)
        self.assertEqual(S.hours_ago("Posted yesterday"), 24)
        self.assertEqual(S.hours_ago("last week"), 168)
        self.assertEqual(S.hours_ago("3 hours ago"), 3)
        self.assertEqual(S.hours_ago("2 days ago"), 48)
        self.assertEqual(S.hours_ago("just now"), 0)
        self.assertEqual(S.hours_ago(""), 999)


class Parsing(unittest.TestCase):
    def test_proposals(self):
        self.assertEqual(S.proposals_range("Less than 5"), (0, 5))
        self.assertEqual(S.proposals_range("10 to 15"), (10, 15))
        self.assertEqual(S.proposals_range("50+")[0], 50)
        self.assertIsNone(S.proposals_range(""))

    def test_money(self):
        self.assertEqual(S.money("Est. budget: $1.5K"), [1500])
        self.assertEqual(S.money("Hourly: $15.00 - $35.00"), [15, 35])
        self.assertEqual(S.money("$5K+ spent"), [5000])

    def test_stage(self):
        self.assertEqual(S.detect_stage(0, None, 0, "")[0], "first")
        self.assertEqual(S.detect_stage(3, 95, 900, "")[0], "early")
        self.assertEqual(S.detect_stage(8, None, 900, "")[0], "early")
        self.assertEqual(S.detect_stage(8, 92, 9000, "")[0], "rising")
        self.assertEqual(S.detect_stage(40, 98, 90000, "Top Rated Plus")[0], "top")


class Filters(Base):
    CASES = {
        "STALE": "stale", "UNVERIFIED": "payment unverified", "JSS": "client requires JSS", "RARE HIRER": "client rarely hires",
        "LOW RATING": "client rating low", "CONNECTS": "too many connects", "CHEAP FIXED": "budget too low",
        "CHEAP HOURLY": "rate too low", "INTERVIEWING": "already interviewing 5+", "EXCLUDED": "excluded",
        "UNPAID TEST": "red flag", "OFF PLATFORM": "red flag", "TOP RATED ONLY": "red flag",
        "FIVE DOLLARS": "red flag", "PROPS 50+": "too many proposals", "CHEAPEST": "red flag", "OUTSIDE": "red flag",
        "REGION FIXED": "client region", "HARSH RATER": "client rates freelancers low", "OFF TOPIC": "off-topic",
    }

    def jobs(self):
        cfg = dict(S.load_config(), avoid_countries=["India", "IND"])
        details = {d["id"]: d for d in json.loads((FIX / "details.json").read_text())}
        tiles = json.loads((FIX / "tiles.json").read_text())
        return cfg, [S.merge(t, details.get(t["id"])) for t in tiles]

    def test_each_filter_drops_its_case(self):
        cfg, jobs = self.jobs()
        for j in jobs:
            tag = j["title"].split(":")[0]
            r = S.drop_reason(j, cfg, "first")
            if tag in self.CASES:
                self.assertIsNotNone(r, j["title"])
                self.assertTrue(r.startswith(self.CASES[tag]), f"{j['title']} -> {r}")
            else:
                self.assertIsNone(r, f"{j['title']} dropped: {r}")

    def test_max_proposals_override(self):
        cfg, jobs = self.jobs()
        j = [x for x in jobs if x["title"].startswith("PROPS 20-50")][0]
        self.assertEqual(S.drop_reason(j, dict(cfg, max_proposals=15), "first"), "too many proposals")

    def test_stage_flips(self):
        cfg, jobs = self.jobs()
        by = {j["title"].split(":")[0]: j for j in jobs}
        flips = {  # tag: (first, early, rising, top) kept?
            "PROPS 15-20": (True, True, True, True),
            "PROPS 20-50": (True, True, True, True),
            "PROPS 50+": (False, False, False, False),
            "JSS": (False, False, True, True),
            "CONNECTS": (False, False, True, True),
            "TOP RATED ONLY": (False, False, True, True),
            "RARE HIRER": (False, False, False, False),
            "INTERVIEWING": (False, False, False, False),
        }
        for tag, expect in flips.items():
            got = tuple(S.drop_reason(by[tag], cfg, s) is None for s in S.STAGES)
            self.assertEqual(got, expect, tag)

    def test_rank_keeps_only_good(self):
        titles, data = self.ranked_titles()
        self.assertEqual(len(titles), 13)  # 11 good jobs + the 15-20 and 20-50 proposal jobs
        for t in titles:
            self.assertTrue(":" not in t.split(" ")[0] or t.startswith("PROPS"), t)
        self.assertTrue(all(j["why"] for j in data["jobs"]))
        partial = [j for j in data["jobs"] if j["id"].endswith("11")]
        self.assertTrue(partial and partial[0]["partial"])

    def test_pre_rank_urls(self):
        res = run("rank", "--pre")
        self.assertTrue(res["urls"])
        self.assertLessEqual(len(res["batches"][0]), 15)


class ClientRules(unittest.TestCase):
    def setUp(self):
        self.cfg = dict(S.DEFAULTS, skills=SKILLS.split(","), avoid_countries=["India", "IND", "Pakistan"])
        self.job = dict(id="~01", title="n8n workflow for CRM sync", hours=2, type="hourly", rate="Hourly: $30 - $50",
                        proposals="5 to 10", verified=True, skills=["n8n"], spent_usd=4000, hires=6, hireRate=60,
                        client_rating=4.8, jobsPosted=8, interviewing=0, invites=0, memberSince="Jan 5, 2022",
                        location="Location United States", desc="x" * 400)

    def test_region_hourly_penalised_not_dropped(self):
        risky = dict(self.job, location="", place="INDBengaluru")
        self.assertTrue(S.avoided(risky, self.cfg))
        self.assertIsNone(S.drop_reason(risky, self.cfg, "first"))
        self.assertLess(S.score_job(risky, self.cfg, "first")[0], S.score_job(self.job, self.cfg, "first")[0])

    def test_region_code_does_not_match_inside_names(self):
        self.assertFalse(S.avoided(dict(self.job, location="", place="Indonesia Jakarta"), dict(self.cfg, avoid_countries=["IND"])))

    def test_low_payer(self):
        cheap = dict(self.job, spent_usd=300, hires=12)  # $25 per hire, member for years
        self.assertTrue(S.low_payer(cheap, self.cfg))
        self.assertIsNone(S.drop_reason(cheap, self.cfg, "first"))  # first job: worth the risk
        self.assertEqual(S.drop_reason(cheap, self.cfg, "early"), "client pays little per hire")
        self.assertFalse(S.low_payer(dict(cheap, memberSince="Nov 1, 2026"), self.cfg))  # too new to judge

    def test_hire_made_and_bid_avg(self):
        self.assertEqual(S.drop_reason(dict(self.job, jobHires=1), self.cfg, "top"), "hire already made")
        sig = S.signals(self.job, self.cfg, "first")
        self.assertIn("avg bid $31", S.why_of(dict(self.job, bidAvg=30.84, hours_now=1), sig))

    def test_new_client_bonus_needs_clear_post(self):
        new = dict(self.job, spent_usd=0, hires=0, jobsPosted=1)
        short = dict(new, desc="need help")
        self.assertGreater(S.signals(new, self.cfg, "first")["client"], S.signals(short, self.cfg, "first")["client"])


class Language(unittest.TestCase):
    def setUp(self):
        self.cfg = dict(S.DEFAULTS, skills=SKILLS.split(","), country="Ethiopia")
        self.job = dict(title="n8n automation for our agency", desc="We need an n8n workflow that syncs our leads.")

    def check(self, **kw):
        return S.language_block(dict(self.job, **kw), self.cfg)

    def test_english_ok(self):
        self.assertIsNone(self.check())

    def test_native_language_demand(self):
        self.assertEqual(self.check(desc="Requisito: español nativo. We need an n8n workflow."), "needs spanish")
        self.assertEqual(self.check(desc="Fluent German required for calls with the team."), "needs german")
        self.assertIsNone(S.language_block(dict(self.job, desc="Fluent German required."), dict(self.cfg, languages=["english", "german"])))

    def test_post_language(self):
        de = "Ich suche einen Spezialisten, der mit uns die Pipeline und das System aufsetzt. Es ist wichtig, dass die Arbeit mit n8n ist."
        self.assertEqual(self.check(desc=de), "post in german")
        self.assertEqual(self.check(title="動画コンテンツ AI assistant", desc="Help with video files."), "post in japanese")

    def test_location_demand(self):
        self.assertEqual(self.check(desc="Only freelancers located in the United States may apply."), "location requirement")
        self.assertIsNone(self.check(desc="Only freelancers located in Ethiopia or Kenya."))
        self.assertIsNone(S.language_block(dict(self.job, desc="Only freelancers located in the US."), dict(self.cfg, country="")))


class Scoring(unittest.TestCase):
    def setUp(self):
        self.cfg = dict(S.DEFAULTS, skills=SKILLS.split(","))
        self.base = dict(id="~01", title="n8n workflow for CRM sync", hours=2, type="fixed", budget="$800",
                         proposals="5 to 10", verified=True, skills=["n8n"], spent_usd=1000, hireRate=60,
                         client_rating=4.8, jobsPosted=5, interviewing=0, invites=0)

    def score(self, **kw):
        return S.score_job(dict(self.base, **kw), self.cfg, "first")[0]

    def test_fresher_ranks_higher(self):
        self.assertGreater(self.score(hours=1), self.score(hours=10))

    def test_fewer_proposals_rank_higher(self):
        self.assertGreater(self.score(proposals="Less than 5"), self.score(proposals="10 to 15"))

    def test_fit(self):
        self.assertGreater(self.score(), self.score(title="Shopify theme banner", skills=["Shopify"]))

    def test_weights_override(self):
        cfg = dict(self.cfg, weights={"size": 90})
        self.assertEqual(S.weights_of(cfg, "first")["size"], 90)


class Seen(Base):
    def test_second_run_skips(self):
        first, _ = self.ranked_titles()
        run("seen")
        second, data = self.ranked_titles()
        self.assertTrue(first)
        self.assertEqual(second, [])
        self.assertEqual(data["dropped"].get("seen before"), len(first))
        self.assertIn("shortlisted=", (self.tmp / "state" / "runs.log").read_text())


class Proof(unittest.TestCase):
    def test_finds_planted_line_and_skips_obsidian(self):
        with tempfile.TemporaryDirectory() as d:
            v = Path(d)
            (v / ".obsidian").mkdir()
            (v / ".obsidian" / "cache.md").write_text("zebrafish quokka ledger 999 rows\n")
            (v / "wiki").mkdir()
            (v / "wiki" / "note.md").write_text("# Notes\n\nnothing\n")
            (v / "wiki" / "proof.md").write_text("intro\n\nReconciled zebrafish quokka ledger: 18,228 rows to 4,566.\nmore\n")
            hits = S.search_brain([str(v)], "zebrafish quokka ledger")
            self.assertTrue(hits)
            self.assertTrue(hits[0][1].endswith("proof.md"))
            self.assertEqual(hits[0][2], 3)
            self.assertFalse(any(".obsidian" in h[1] for h in hits))

    def test_raw_only_when_needed(self):
        with tempfile.TemporaryDirectory() as d:
            v = Path(d)
            (v / "raw").mkdir()
            (v / "raw" / "t.md").write_text("platypus transcript\n")
            self.assertEqual(S.search_brain([str(v)], "platypus"), [])
            self.assertTrue(S.search_brain([str(v)], "platypus", include_raw="only"))


class Render(Base):
    def test_render_shape(self):
        self.ranked_titles()
        path = Path(run("render"))
        text = path.read_text()
        lines = text.splitlines()
        self.assertTrue(all(len(l) <= 90 for l in lines), [l for l in lines if len(l) > 90])
        blocks = [b for b in text.split("\n## ")[1:]]
        self.assertEqual(len(blocks), 13)
        for b in blocks:
            codes = [l[0] for l in b.splitlines() if len(l) >= 1 and l[:2] in ("H ", "S ", "P ", "O ", "A ")]
            self.assertEqual(codes, list("HSPOA"))
        self.assertIn("O 72h prototype or refund", text)

    def test_check_flags_empty_then_passes(self):
        self.ranked_titles()
        path = Path(run("render"))
        with self.assertRaises(SystemExit):
            run("check", str(path))
        filled = path.read_text()
        for c, v in zip("HSP A", ["Month-end takes days.", "repo/lib/x.py", "18,228 rows to 4,566.", "", "Send one export?"]):
            if c != " ":
                filled = filled.replace(f"\n{c} \n", f"\n{c} {v}\n")
        path.write_text(filled)
        self.assertTrue(run("check", str(path))["ok"])


class Panel(Base):
    def test_panel_data(self):
        self.ranked_titles()
        path = Path(run("render"))
        text = path.read_text().replace("\nH \n", "\nH Month-end takes days.\n", 1)
        path.write_text(text)
        data = S.panel_data(S.load_config())
        self.assertEqual(len(data["jobs"]), 13)
        first = data["jobs"][0]
        self.assertEqual(first["stats"]["maxProposals"], 50)
        self.assertTrue(first["checks"])
        self.assertIn("H Month-end takes days.", first["script"])
        self.assertEqual([f["key"] for f in data["settings"]][0], "max_proposals")

    def test_apply_settings_validates(self):
        cfg = S.load_config()
        self.assertEqual(S.apply_settings(cfg, {"max_proposals": 20, "avoid_countries": ["Pakistan", " PAK "]}),
                         {"max_proposals": 20, "avoid_countries": ["Pakistan", "PAK"]})
        self.assertEqual(S.load_config()["max_proposals"], 20)
        for bad in ({"name": "x"}, {"max_hours": -1}, {"min_fit": 3}, {"target": "20"}, {"avoid_countries": "India"}):
            with self.assertRaises(ValueError):
                S.apply_settings(S.load_config(), bad)

    def test_server_needs_token(self):
        import threading
        import urllib.error
        import urllib.request
        self.ranked_titles()
        srv, token = S.make_server(0, 1)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        try:
            self.assertIn(b"apply panel", urllib.request.urlopen(base + "/").read())
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(base + "/api/data")
            req = urllib.request.Request(base + "/api/data", headers={"X-Strike-Token": token})
            self.assertEqual(len(json.loads(urllib.request.urlopen(req).read())["jobs"]), 13)
            post = urllib.request.Request(base + "/api/config", data=b'{"max_hours": 12}', method="POST",
                                          headers={"X-Strike-Token": token, "Content-Type": "application/json"})
            self.assertEqual(json.loads(urllib.request.urlopen(post).read())["saved"], {"max_hours": 12})
            evil = urllib.request.Request(base + "/api/config", data=b'{"max_hours": 99}', method="POST")
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(evil)
        finally:
            srv.shutdown()
            srv.server_close()


class Terms(Base):
    def test_terms(self):
        res = run("terms")
        t = res["terms"]
        self.assertTrue(10 <= len(t) <= 15, t)
        self.assertEqual(len(t), len(set(t)))
        self.assertEqual(res["extra"], "&payment_verified=1")
        self.assertEqual(t[:2], ["ai automation", "n8n"])  # broad phrase, then bare skill
        run("config", "set", "terms=my custom term")
        self.assertEqual(run("terms")["terms"][0], "my custom term")

    def test_config_set_types(self):
        run("config", "set", "max_hours=12", "searches_saved=true", "browser.name=Upwork Gmail", "weights.fresh=40")
        cfg = S.load_config()
        self.assertEqual(cfg["max_hours"], 12)
        self.assertIs(cfg["searches_saved"], True)
        self.assertEqual(cfg["browser"]["name"], "Upwork Gmail")
        self.assertEqual(cfg["weights"]["fresh"], 40)


if __name__ == "__main__":
    unittest.main()
