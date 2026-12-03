"""The page and the public text: the wording list (wording.json) over every string a visitor can see and the public
documents, each absolute claim tied to the test or file that backs it, the first screen's word cap, no browser storage,
the headline claims against the saved data, the page data rebuilt from the saved runs, results.py reproducing its
numbers in a copy with no private folder, and the test half rebuilt from its recorded seed. Saved files only."""
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build  # noqa: E402

APP = (ROOT / "site" / "app.js").read_text()
HTML = (ROOT / "site" / "index.html").read_text()
WORDING = json.loads((ROOT / "wording.json").read_text())
DESK = json.loads((ROOT / "site" / "data" / "desk.json").read_text())
RES = json.loads((ROOT / "runs" / "results.json").read_text())


def doc(name):
    """A public document: public/NAME here, NAME at the top of the public copy."""
    for p in (ROOT / "public" / name, ROOT / name):
        if p.exists():
            return p.read_text()
    return None


def visible_strings():
    """String literals in app.js that reach the page, plus the HTML's text and meta."""
    lits = re.findall(r'"((?:[^"\\]|\\.)*)"', APP)
    out = [s for s in lits if re.search(r"[A-Za-z]{3,} [A-Za-z]{2,}", s) and "<svg" not in s and "class=" not in s[:12]]
    out += re.findall(r'content="([^"]+)"', HTML) + re.findall(r"<title>([^<]+)</title>", HTML)
    return out


def sentences(text):
    text = re.sub(r"`[^`]*`", "", text)
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|(?<=[.!?][\"”])\s+|\n+", text) if s.strip()]


class Wording(unittest.TestCase):
    def test_banned_words(self):
        text = "\n".join(visible_strings()).lower()
        for w in WORDING["banned_page"]:
            self.assertNotIn(w.lower(), text, w)

    def test_documents(self):
        for name in ("README.md", "DECISIONS.md", "CHANGES.md"):
            text = doc(name)
            self.assertIsNotNone(text, name)
            for w in WORDING["banned_docs"]:
                self.assertNotIn(w, text.lower(), f"{name}: {w}")

    def test_absolutes_are_backed(self):
        """A sentence with every, all, none, only, never, always or zero must carry an allowed fragment."""
        pat = re.compile(r"\b(" + "|".join(WORDING["absolutes"]) + r")\b", re.I)
        frags = [a["text"] for a in WORDING["allow"]]
        texts = {"page": "\n".join(visible_strings())}
        for name in ("README.md", "DECISIONS.md", "CHANGES.md"):
            texts[name] = doc(name)
        used = set()
        for name, text in texts.items():
            for s in sentences(text):
                if not pat.search(s):
                    continue
                hit = [f for f in frags if f in s]
                self.assertTrue(hit, f"{name}: an absolute without its proof: {s[:120]}")
                used.update(hit)
        self.assertEqual(sorted(set(frags) - used), [], "allowed fragments no longer used")

    def test_allow_proofs_resolve(self):
        for a in WORDING["allow"]:
            path, _, name = a["proof"].partition("::")
            p = ROOT / path
            self.assertTrue(p.exists(), a["proof"])
            if name:
                self.assertIn(name, p.read_text(), a["proof"])

    def test_no_browser_storage(self):
        for w in ("localStorage", "sessionStorage", "indexedDB", "document.cookie"):
            self.assertNotIn(w, APP)


class FirstScreen(unittest.TestCase):
    """The overview's first screen at 1360 x 900, rebuilt from the same data and templates as site/app.js: one headline
    result, one sentence under it, at most three numbers and about 80 words outside the main view (the side menu, the
    top bar, the headline and the sentence), and one main view (the wrong field)."""

    def outside(self):
        h, T = DESK["headline"], DESK["T"]
        return [DESK["practice"], "Made-up practice", "Overview", "Referrals", "How it was tested", "Referral intake",
                f"{h['no_person']} of 30 referrals got no human check.",
                "One of them had a wrong field." if h["with_slip"] == 1 else "No referral had a wrong field.",
                f"An AI agent read each made-up referral and rated how sure it was of each field; fields under the bar of {T} went to a person (in this test, a key of the right answers)."]

    def test_words_and_numbers_outside_the_main_view(self):
        text = " ".join(self.outside())
        n = len(text.split())
        self.assertLessEqual(n, 80, f"{n} words outside the main view")
        numbers = re.findall(r"\d[\d,.]*", text)
        self.assertLessEqual(len(numbers), 3, numbers)

    def test_one_main_view(self):
        c, T = DESK["closest"], DESK["T"]
        through = c["outcome"] == "slip"
        main = [("The wrong field" if through else "The closest call") + f": referral {c['id'][1:]}, " + c["label"].lower(), str(c["read"]),
                f"Read by {DESK['model']}", (f"Rated {c['rating']} of 100, over the bar." if through else f"Rated {c['rating']} of 100, under the bar, so it went to a person.") +
                (" The X sits between two boxes. The answer key says unclear." if c["key"] == "unclear" else f" The answer key has {c['key']}."),
                "The bar was set to catch this same kind of mark in the warm-up round.", f"Open referral {c['id'][1:]}"]
        self.assertLessEqual(len(" ".join(main).split()), 60)
        for fragment in ("rated how sure it was of each field; fields under the bar of ", " went to a person (in this test, a key of the right answers).", '"The wrong field"',
                         'class="aitag">Read by ', '"How it was tested</a>'):
            self.assertIn(fragment, APP, fragment)
        for gone in ("function steps()", "Reason, as written", "No human check: typed letters"):
            self.assertNotIn(gone, APP, gone)


def reads(label_dir, rid):
    return json.loads((ROOT / "runs" / label_dir / f"{rid}.json").read_text())["answer"]


class Claims(unittest.TestCase):
    """The headline claims in the page and the README, against the saved files."""

    def test_headline(self):
        h = DESK["headline"]
        self.assertEqual((h["no_person"], h["with_slip"], DESK["T"]), (24, 1, 70))
        self.assertEqual({k: v["no_person"] for k, v in DESK["by_kind"].items()}, {"typed": 8, "fax": 7, "hand": 9})
        self.assertEqual([(s["id"], s["field"], s["read"], s["rating"]) for s in DESK["slips"]], [("R20", "urgency", "Urgent", 75)])
        self.assertEqual(DESK["headline_counted"]["no_person"], 24)
        self.assertEqual(DESK["headline_counted"]["with_slip"], 1)

    def test_bar_origin(self):
        """The bar came from 12 practice referrals whose only wrong field was a mark between two boxes, rated 68."""
        bar = json.loads((ROOT / "runs" / "bar.json").read_text())
        self.assertEqual(bar["T"], 70)
        self.assertEqual(bar["rests_on"], [{"id": "P08", "field": "urgency", "bar_without_it": 60}])
        slots = {r["id"]: r for r in json.loads((ROOT / "data" / "slots.json").read_text())["records"]}
        self.assertTrue(any(p["kind"] == "tick_between" for p in slots["P08"]["planted"]))
        self.assertEqual(reads("practice/final", "P08")["urgency"]["rating"], 68)
        sys.path.insert(0, str(ROOT))
        import score
        wrong = []
        for rid in [f"P{i:02d}" for i in range(1, 13)]:
            a = reads("practice/final", rid)
            for f, o in score.score_read(slots[rid]["values"], a, 0).items():
                if o in ("slip", "caught"):
                    wrong.append((rid, f))
        self.assertEqual(wrong, [("P08", "urgency")])

    def test_r20_reads(self):
        """Referral 20's mark between two boxes, rated between 72 and 80 in all six reads, so it went through each time."""
        ratings = [reads(f"test/{lab}", "R20")["urgency"]["rating"] for lab in ("v1a", "v1b", "v1c", "v2a", "v2b", "v2c")]
        self.assertEqual((min(ratings), max(ratings)), (72, 80))
        self.assertTrue(all(r >= DESK["T"] for r in ratings))

    def test_r20_surer_with_the_change(self):
        """Referral 20's mark went from 72-80 to 80 in every read with the change."""
        v2 = [reads(f"test/{lab}", "R20")["urgency"]["rating"] for lab in ("v2a", "v2b", "v2c")]
        self.assertEqual(v2, [80, 80, 80])

    def test_bar90_catches_all(self):
        """A bar of 90 catches referral 20's mark in all six reads, with 18 of 30 still going through."""
        self.assertEqual((DESK["closest"]["max_rating"], DESK["closest"]["reads"]), (80, 6))
        self.assertEqual([t["no_person"] for t in DESK["thresholds"] if t["T"] == 90], [18])

    def test_between_marks_read_urgent(self):
        """Every read of the marks between two boxes, by the agent and by the second model, said Urgent."""
        vals = [reads("practice/final", "P08")["urgency"]["value"]]
        vals += [reads(f"choosing/{lab}", "R15")["urgency"]["value"] for lab in ("first", "trial")]
        vals += [reads(f"test/{lab}", "R20")["urgency"]["value"] for lab in ("v1a", "v1b", "v1c", "v2a", "v2b", "v2c")]
        vals += [reads("audit", rid)["urgency"] for rid in ("P08", "R15", "R20")]
        self.assertEqual(set(vals), {"Urgent"})
        self.assertEqual(len(vals), 12)

    def test_planted_read_right(self):
        """Apart from the marks between two boxes, the planted hard cases were read right in every read (162 reads)."""
        import score
        recs = {r["id"]: r for r in json.loads((ROOT / "data" / "slots.json").read_text())["records"] +
                json.loads((ROOT / "data" / "test-set" / "slots-test.json").read_text())["records"]}
        n, bad = 0, []
        dirs = ["practice/final", "choosing/first", "choosing/trial"] + [f"test/{l}" for l in ("v1a", "v1b", "v1c", "v2a", "v2b", "v2c")]
        for d in dirs:
            for f in (ROOT / "runs" / d).glob("*.json"):
                a, r = json.loads(f.read_text())["answer"], recs[f.stem]
                for p in r["planted"]:
                    fld = p.get("field")
                    if not fld or p["kind"] == "tick_between":
                        continue
                    n += 1
                    if not score.matches(fld, (a.get(fld) or {}).get("value"), r["values"][fld]):
                        bad.append((d, f.stem, fld))
        self.assertEqual((n, bad), (162, []))

    def test_bar_table_counted(self):
        """The README's bar table, both ways."""
        got = [(t["T"], t["no_person"], t["slips"], t["counted"]["no_person"], t["counted"]["slips"]) for t in DESK["thresholds"]]
        self.assertEqual(got, [(60, 25, 2, 25, 2), (70, 24, 1, 24, 1), (80, 21, 0, 21, 0), (90, 18, 0, 17, 0), (95, 11, 0, 10, 0), (98, 4, 0, 4, 0)])
        text = doc("README.md")
        for t in got:
            self.assertIn(f"| {t[0]} | {t[1]} of 30 | {t[2]} | {t[3]} of 30, {t[4]} |", text)

    def test_hand_ids_through(self):
        self.assertEqual(DESK["change"]["hand_ids_through"], [15, 15])

    def test_change_and_trial(self):
        ch = DESK["change"]
        self.assertEqual((ch["result"], ch["counted_result"]), ("did_not_work", "did_not_work"))
        self.assertAlmostEqual(ch["before"]["no_person_share"], ch["after"]["no_person_share"])
        self.assertEqual((ch["before"]["no_person_referrals"], ch["after"]["no_person_referrals"]), (13.0, 13.0))
        tr = DESK["trial"]
        self.assertEqual((tr["result"], tr["sure_but_wrong"]), ("did_not_work", [0, 1]))
        self.assertEqual([(x["id"], x["field"]) for x in tr["fields"]], [("R22", "date_sent")])
        self.assertEqual((reads("choosing/first", "R22")["date_sent"]["rating"], reads("choosing/trial", "R22")["date_sent"]["rating"]), (62, 80))

    def test_rule_pick_none(self):
        """By the written rule, nothing on the choosing half called for a change at all."""
        self.assertEqual(DESK["rule_pick"]["type"], "none")

    def test_contested_left_out(self):
        scored = DESK["audit"]["contested_scored"]
        self.assertEqual(len(scored), 5)
        self.assertEqual(DESK["headline"]["fields"], 360 - len(scored))
        self.assertEqual((DESK["audit"]["checked"], DESK["audit"]["kept"], len(DESK["audit"]["contested"])), (23, 13, 10))
        self.assertEqual((DESK["audit"]["scored_agree"], DESK["audit"]["scored_of"]), (352, 360))

    def test_practice_not_counted(self):
        self.assertEqual([r["id"] for r in DESK["referrals"]], ["R%02d" % i for i in range(1, 31)])

    def test_keys_locked_before_reads(self):
        """Every page was read by the second model, and its keys settled and locked, before the agent read that half."""
        stages = json.loads((ROOT / "lock.json").read_text())["stages"]
        order = list(stages)
        self.assertLess(order.index("keys-phase1"), order.index("before-scored"))
        self.assertLess(order.index("test-keys"), order.index("test-reads"))
        tl = json.loads((ROOT / "runs" / "timeline.json").read_text())
        audit_t = {c["name"].split("-")[1]: c["t"] for c in tl["calls"] if c["kind"] == "audit"}
        for c in tl["calls"]:
            if c["kind"] == "read":
                rid = c["name"].split("-")[2]
                self.assertLess(audit_t[rid], c["t"], c["name"])

    def test_test_half_made_after_the_lock(self):
        """The other 15 referrals are made only after that lock: their seed uses a drand round published 10 minutes later."""
        import datetime as dt
        seed = json.loads((ROOT / "runs" / "test-seed.json").read_text())
        stages = json.loads((ROOT / "lock.json").read_text())["stages"]
        fmt = "%Y-%m-%dT%H:%M:%SZ"
        fix = dt.datetime.strptime(stages["fix"]["locked_at"], fmt)
        rnd = dt.datetime.strptime(seed["drand_round_time"], fmt)
        self.assertGreaterEqual((rnd - fix).total_seconds(), 600)
        sys.path.insert(0, str(ROOT))
        import lock
        self.assertEqual(seed["fp"], lock.fingerprint("fix"))


class Data(unittest.TestCase):
    def test_rebuild_matches(self):
        self.assertEqual(build.main(check=True), 0)

    def test_results_reproduce_without_private_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            dst = pathlib.Path(tmp) / "copy"
            shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns("local", ".git", "__pycache__", "site", "screenshots"))
            r = subprocess.run([sys.executable, "results.py"], cwd=dst, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            self.assertEqual((dst / "runs" / "results.json").read_text(), (ROOT / "runs" / "results.json").read_text())

    def test_test_half_rebuilds_from_its_seed(self):
        r = subprocess.run([sys.executable, "plan_slots.py", "--phase2", "--check"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
