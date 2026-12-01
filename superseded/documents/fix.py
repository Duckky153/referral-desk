"""The one change, second run (PLAN-v6). The change is fixed in advance: prompts/read-v2.txt, unchanged from the first
run, aimed at insurance IDs sent to a person needlessly. The locked rule still runs on the choosing half and its pick
is reported; the trial is judged by the locked bars; the test reads come after the fix lock, in an order shuffled from
the test half's seed.

    python3 fix.py target                 # the rule's pick from the choosing half's first reads -> runs/fix-target.json
    python3 fix.py trial                  # judge runs/choosing/trial (read-v2.txt) against runs/choosing/first
    python3 fix.py after                  # the test half: v1a-c (read.txt) and v2a-c (read-v2.txt), mixed order
"""
import json
import pathlib
import random
import sys

import ask
import bars
import causes
import plan_slots
import read as reader
import score

HERE = pathlib.Path(__file__).resolve().parent
CHANGE = {"type": "needless-sends", "field": "insurance_id", "cause": None, "prompt": "prompts/read-v2.txt",
          "rule": "fixed in advance (PLAN-v6): the first run's change, tested unchanged on new referrals"}
LABELS = ["v1a", "v1b", "v1c", "v2a", "v2b", "v2c"]


def choosing():
    pub = json.loads((HERE / "data" / "slots.json").read_text())
    return [r for r in pub["records"] if r["set"] == "choosing"], pub["practice"]["fax"]


def reads_of(path):
    out = {}
    for f in sorted(path.glob("*.json")):
        d = json.loads(f.read_text())
        out[d["id"]] = d["answer"]
    return out


def target():
    T = ask.bar()
    recs, pfax = choosing()
    reads = reads_of(HERE / "runs" / "choosing" / "first")
    skip = bars.contested_fields()
    t = bars.choose_target(recs, reads, T, pfax, skip=skip)
    misses = []
    for r in recs:
        a = reads[r["id"]]
        for f, o in score.score_read(r["values"], a, T).items():
            if o in ("slip", "caught"):
                got = (a or {}).get(f) or {}
                misses.append({"id": r["id"], "field": f, "outcome": o, "key": r["values"][f], "read": got.get("value"),
                               "rating": got.get("rating"), "contested": (r["id"], f) in skip,
                               "cause": causes.likely_cause(r, f, got.get("value"), pfax)})
    same = t.get("type") == CHANGE["type"] and t.get("field") == CHANGE["field"]
    out = {"T": T, "rule_pick": t, "change_tested": CHANGE, "rule_pick_matches_change": same, "misses": misses,
           "contested_left_out": sorted(map(list, skip)), "summary": score.summarize(recs, reads, T, skip),
           "summary_contested_counted": score.summarize(recs, reads, T)}
    (HERE / "runs" / "fix-target.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({"rule_pick": t, "matches_change": same}))


def trial():
    T = ask.bar()
    recs, _ = choosing()
    first = reads_of(HERE / "runs" / "choosing" / "first")
    tri = reads_of(HERE / "runs" / "choosing" / "trial")
    skip = bars.contested_fields()
    j = bars.judge(recs, [first], [tri], T, CHANGE, skip)
    jc = bars.judge(recs, [first], [tri], T, CHANGE)
    s1, s2 = score.summarize(recs, first, T, skip), score.summarize(recs, tri, T, skip)
    res = {"note": "chosen on these, not a test; one read each way, so the run-to-run swing is 0",
           "judged": j, "judged_contested_counted": jc,
           "insurance_id_needless": [s1["needless_by_field"].get("insurance_id", 0), s2["needless_by_field"].get("insurance_id", 0)],
           "sure_but_wrong": [s1["slip"], s2["slip"]],
           "sure_but_wrong_fields_after": [{"id": r["id"], "field": f} for r in recs
                                           for f, o in score.score_read(r["values"], tri.get(r["id"]), T).items() if o == "slip"]}
    (HERE / "runs" / "fix-trial.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({"trial": j["result"], "contested_counted": jc["result"], "sure_but_wrong": res["sure_but_wrong"]}))


def after():
    """The test half's six reads per page in one order shuffled from the test seed (which postdates the fix lock)."""
    recs = json.loads((HERE / "data" / "test-set" / "slots-test.json").read_text())["records"]
    jobs = [(lab, r) for r in recs for lab in LABELS]
    random.Random(plan_slots.test_seed() + "|order").shuffle(jobs)
    prompts = {"v1": (HERE / "prompts" / "read.txt").read_text(), "v2": (HERE / "prompts" / "read-v2.txt").read_text()}
    work = pathlib.Path(ask.SETTINGS["work_root"]) / "reads"
    pages = HERE / "data" / "test-set" / "pages"
    done = failed = 0
    for lab, r in jobs:
        out = HERE / "runs" / "test" / lab
        out.mkdir(parents=True, exist_ok=True)
        dest, img = out / f"{r['id']}.json", pages / f"{r['id']}.png"
        if reader.current(dest, r, img):
            continue
        prompt = prompts[lab[:2]]
        answer, meta, attempt = None, None, 0
        for attempt in (1, 2):
            ask.cap_check("claude")
            try:
                answer, meta = ask.claude_read(img, prompt, reader.SCHEMA, work / "page", "read", f"test-{lab}-{r['id']}-a{attempt}")
                break
            except ask.Retry:
                continue
        dest.write_text(json.dumps({"id": r["id"], "answer": answer, "attempts": attempt, "prompt_sha": ask.sha(prompt),
                                    "page_sha": ask.sha(img.read_bytes()), "record_sha": reader.record_sha(r),
                                    "notional_usd": (meta or {}).get("notional_usd")}, indent=1))
        done += 1
        failed += answer is None
    print(f"test reads: {done} done ({failed} failed)")


if __name__ == "__main__":
    {"target": target, "trial": trial, "after": after}[sys.argv[1]]()
