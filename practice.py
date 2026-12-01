"""Reads the practice round field by field, shows what each bar would give, and sets the bar by the written rule.

    python3 practice.py <label>             # every wrong or low-rated field, then the bar table
    python3 practice.py bar <label>         # applies the rule (settings.json "T_rule") and writes runs/bar.json

The rule: the lowest of 60, 70, 80, 90, 95, 98 at which the round, with contested practice fields left out, has no
sure-but-wrong field in harm tiers 1 to 3 and sure-but-wrong fields are at most 2% of the fields rated at or over the
bar; if none qualifies, 98. The bar is also reported with contested fields counted, and with each single practice
field taken out in turn (which one, if any, the bar rests on).
"""
import json
import pathlib
import sys

import bars
import score

HERE = pathlib.Path(__file__).resolve().parent
BARS = [60, 70, 80, 90, 95, 98]


def load(round_):
    recs = {r["id"]: r for r in json.loads((HERE / "data" / "slots.json").read_text())["records"] if r["set"] == "practice"}
    reads = {}
    for f in sorted((HERE / "runs" / "practice" / round_).glob("*.json")):
        d = json.loads(f.read_text())
        reads[d["id"]] = d["answer"]
    return recs, reads


def main(round_):
    recs, reads = load(round_)
    print(f"practice {round_}: {len(reads)} reads, {sum(1 for v in reads.values() if v is None)} failed")
    ratings = []
    for rid in sorted(reads):
        r, a = recs[rid], reads[rid]
        if a is None:
            print(f"{rid} FAILED READ")
            continue
        for f in score.MATCH:
            key = r["values"][f]
            got = a.get(f) or {}
            ok = (key == "unclear" and False) or score.matches(f, got.get("value"), key) if key != "unclear" else False
            ratings.append((got.get("rating", 0), ok))
            if not ok or got.get("rating", 0) < 95:
                planted = [p["kind"] for p in r["planted"] if p.get("field") == f or (f in ("first_name", "last_name") and p["kind"] == "family_member")]
                print(f"{rid} {r['kind']:5} {f:18} key={key!r:32} read={got.get('value')!r:32} rating={got.get('rating')} "
                      f"{'RIGHT' if ok else 'WRONG'} {planted or ''}")
    print("\nbar  no-person  with-slip  slips(t1-3)  slips  sure  slips/sure")
    for T in BARS:
        s = score.summarize(list(recs.values()), reads, T)
        t13 = sum(s["slips_by_tier"][t] for t in ("1", "2", "3"))
        sure = s["right"] + s["slip"]
        print(f"{T:>3}  {s['no_person']:>5}/12   {s['with_slip']:>5}      {t13:>5}       {s['slip']:>4}  {sure:>4}  "
              f"{(s['slip'] / sure * 100 if sure else 0):.1f}%")
    wrong = [x for x in ratings if not x[1]]
    print(f"\nwrong fields: {len(wrong)}; their ratings: {sorted(x[0] for x in wrong)}")
    print(f"ratings of right fields: min {min((x[0] for x in ratings if x[1]), default=None)}, "
          f"share at 100: {sum(1 for x in ratings if x[1] and x[0] == 100)}/{sum(1 for x in ratings if x[1])}")


def qualifies(recs, reads, T, skip):
    s = score.summarize(recs, reads, T, skip)
    t13 = sum(s["slips_by_tier"][t] for t in ("1", "2", "3"))
    sure = s["right"] + s["slip"]
    return t13 == 0 and (s["slip"] <= 0.02 * sure), s


def rule(recs, reads, skip):
    for T in BARS:
        ok, _ = qualifies(recs, reads, T, skip)
        if ok:
            return T
    return 98


def set_bar(label):
    recs_d, reads = load(label)
    recs = list(recs_d.values())
    contested = {x for x in bars.contested_fields() if x[0].startswith("P")}
    T = rule(recs, reads, contested)
    counted = rule(recs, reads, frozenset())
    # leave-one-out: which single sure-but-wrong practice field, if any, the bar rests on
    rests_on = []
    wrong = []
    for r in recs:
        a = reads.get(r["id"])
        for f, o in score.score_read(r["values"], a, 60, {f for (i, f) in contested if i == r["id"]}).items():
            if o == "slip":
                wrong.append((r["id"], f))
    for w in wrong:
        if rule(recs, reads, contested | {w}) < T:
            rests_on.append({"id": w[0], "field": w[1], "bar_without_it": rule(recs, reads, contested | {w})})
    out = {"T": T, "rule": json.loads((HERE / "settings.json").read_text())["T_rule"], "label": label,
           "contested_left_out": sorted(map(list, contested)), "T_with_contested_counted": counted,
           "rests_on": rests_on, "fallback_used": not any(qualifies(recs, reads, b, contested)[0] for b in BARS)}
    (HERE / "runs" / "bar.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "bar":
        set_bar(sys.argv[2])
    else:
        main(sys.argv[1])
