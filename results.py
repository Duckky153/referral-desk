"""Every number the page and the README use, from the saved files only (no model, no private file). Second run.
Writes runs/results.json. Contested fields (keys the double-read could not confirm) are left out of every count, and
each count is also given with them counted.

    python3 results.py
"""
import json
import pathlib

import bars
import causes
import score

HERE = pathlib.Path(__file__).resolve().parent
SETTINGS = json.loads((HERE / "settings.json").read_text())
CHANGE = {"type": "needless-sends", "field": "insurance_id", "cause": None}
KINDS = ("typed", "fax", "hand")
LEVELS = (60, 70, 80, 90, 95, 98)


def reads_of(path):
    out = {}
    for f in sorted(path.glob("*.json")):
        d = json.loads(f.read_text())
        out[d["id"]] = d["answer"]
    return out


def avg(xs):
    return sum(xs) / len(xs) if xs else 0.0


def headline_of(recs, reads, T, skip):
    s = score.summarize(recs, reads, T, skip)
    by_kind = {k: {"no_person": score.summarize([r for r in recs if r["kind"] == k], reads, T, skip)["no_person"],
                   "of": sum(1 for r in recs if r["kind"] == k)} for k in KINDS}
    return {"referrals": len(recs), "no_person": s["no_person"], "with_slip": s["with_slip"], "fields": s["fields"],
            "right": s["right"], "slip": s["slip"], "needless": s["needless"], "caught": s["caught"], "rule": s["rule"],
            "failed_reads": s["failed_reads"], "by_kind": by_kind}


def main():
    T = json.loads((HERE / "runs" / "bar.json").read_text())["T"]
    pub = json.loads((HERE / "data" / "slots.json").read_text())
    test = json.loads((HERE / "data" / "test-set" / "slots-test.json").read_text())
    pfax = pub["practice"]["fax"]
    choosing = [r for r in pub["records"] if r["set"] == "choosing"]
    tests = test["records"]
    recs = sorted(choosing + tests, key=lambda r: int(r["id"][1:]))
    first = reads_of(HERE / "runs" / "choosing" / "first")
    first.update(reads_of(HERE / "runs" / "test" / "v1a"))
    contested = bars.contested_fields()

    headline = headline_of(recs, first, T, contested)
    headline_counted = headline_of(recs, first, T, frozenset())

    referrals, slips, wrong = [], [], []
    for r in recs:
        a = first[r["id"]]
        oc = score.score_read(r["values"], a, T)
        skip_r = {f for (i, f) in contested if i == r["id"]}
        oc_main = {f: o for f, o in oc.items() if f not in skip_r}
        fields = []
        for f in score.MATCH:
            got = (a or {}).get(f) or {}
            item = {"field": f, "key": r["values"][f], "read": got.get("value"), "rating": got.get("rating"),
                    "outcome": oc[f], "tier": score.TIER[f], "contested": f in skip_r,
                    "planted": [p["kind"] for p in r["planted"] if p.get("field") == f]}
            if oc[f] in ("slip", "caught"):
                item["cause"] = causes.likely_cause(r, f, got.get("value"), pfax)
                wrong.append({"id": r["id"], **item})
            fields.append(item)
            if oc[f] == "slip" and f not in skip_r:
                slips.append({"id": r["id"], **item})
        referrals.append({"id": r["id"], "kind": r["kind"], "set": r["set"], "office": r["office"], "reason": r["reason"],
                          "no_person": a is not None and score.no_person(oc_main), "fields": fields,
                          "sent": sum(1 for f in fields if f["outcome"] in ("needless", "caught", "rule", "failed")),
                          "slips": sum(1 for f in fields if f["outcome"] == "slip" and not f["contested"])})
    order = [f["id"] for f in score.FIELDS]
    slips.sort(key=lambda x: (x["tier"], int(x["id"][1:]), order.index(x["field"])))
    wrong.sort(key=lambda x: (-(x["rating"] or 0), x["tier"]))

    # the one change, on the test half: three reads each way
    v1 = [reads_of(HERE / "runs" / "test" / lab) for lab in ("v1a", "v1b", "v1c")]
    v2 = [reads_of(HERE / "runs" / "test" / lab) for lab in ("v2a", "v2b", "v2c")]
    change = bars.judge(tests, v1, v2, T, CHANGE, contested)
    change_counted = bars.judge(tests, v1, v2, T, CHANGE)
    s1 = [score.summarize(tests, rd, T, contested) for rd in v1]
    s2 = [score.summarize(tests, rd, T, contested) for rd in v2]
    change["needless_by_field"] = {f: [avg([s["needless_by_field"].get(f, 0) for s in s1]),
                                       avg([s["needless_by_field"].get(f, 0) for s in s2])] for f in order}
    change["no_person_share_by_kind"] = {}
    for k in KINDS:
        tk = [r for r in tests if r["kind"] == k]
        a1 = [score.summarize(tk, rd, T, contested) for rd in v1]
        a2 = [score.summarize(tk, rd, T, contested) for rd in v2]
        change["no_person_share_by_kind"][k] = [avg([(x["right"] + x["slip"]) / x["fields"] for x in a1]),
                                                avg([(x["right"] + x["slip"]) / x["fields"] for x in a2])]
    hand_ids = [r for r in tests if r["kind"] == "hand"]
    change["hand_insurance_ids_through"] = [
        sum(1 for rd in v for r in hand_ids if (rd.get(r["id"]) or {}).get("insurance_id", {}).get("rating", 0) >= T) for v in (v1, v2)]
    change["slips_before"] = [s["slip"] for s in s1]
    change["slips_after"] = [s["slip"] for s in s2]
    change["target_needless_before"] = [s["needless_by_field"].get("insurance_id", 0) for s in s1]
    change["target_needless_after"] = [s["needless_by_field"].get("insurance_id", 0) for s in s2]
    change["sure_but_wrong_after"] = [{"read": lab, "id": r["id"], "field": f}
                                      for lab, rd in zip(("v2a", "v2b", "v2c"), v2) for r in tests
                                      for f, o in score.score_read(r["values"], rd.get(r["id"]), T).items() if o == "slip"]

    thresholds = []
    for t in LEVELS:
        x = score.summarize(recs, first, t, contested)
        y = score.summarize(recs, first, t)
        thresholds.append({"T": t, "no_person": x["no_person"], "with_slip": x["with_slip"], "slips": x["slip"],
                           "counted": {"no_person": y["no_person"], "with_slip": y["with_slip"], "slips": y["slip"]}})

    agreement = {}
    for ph in ("phase1", "phase2"):
        a = json.loads((HERE / "runs" / f"audit-agreement-{ph}.json").read_text())
        agreement[ph] = {"agree": a["planted"][0] + a["rest"][0], "of": a["planted"][1] + a["rest"][1], "by_set": a["by_set"]}
    settled = []
    for ph in ("phase1", "phase2"):
        settled += json.loads((HERE / "runs" / f"audit-settled-{ph}.json").read_text())
    scored_agree = sum(agreement[ph]["by_set"].get(s, [0, 0])[0] for ph in agreement for s in ("choosing", "test"))
    scored_of = sum(agreement[ph]["by_set"].get(s, [0, 0])[1] for ph in agreement for s in ("choosing", "test"))
    tl = json.loads((HERE / "runs" / "timeline.json").read_text())

    out = {"run": 2, "T": T, "bar": json.loads((HERE / "runs" / "bar.json").read_text()), "model": SETTINGS["reader"]["model"],
           "headline": headline, "headline_contested_counted": headline_counted,
           "slips": slips, "wrong": wrong, "referrals": referrals,
           "change": change, "change_contested_counted": {k: change_counted[k] for k in ("result", "before_no_person_share", "after_no_person_share", "before_slips", "after_slips")},
           "trial": json.loads((HERE / "runs" / "fix-trial.json").read_text()),
           "rule_pick": json.loads((HERE / "runs" / "fix-target.json").read_text())["rule_pick"],
           "thresholds": thresholds,
           "audit": {"scored_agree": scored_agree, "scored_of": scored_of, "phases": agreement,
                     "checked": len(settled), "kept": sum(1 for x in settled if x["settled"] == "key kept"),
                     "contested": sorted([[x["id"], x["field"]] for x in settled if x["settled"] == "contested"]),
                     "corrected": 0},
           "costs": tl["totals"]}
    (HERE / "runs" / "results.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: out[k] for k in ("T", "headline")}, indent=1))
    print("headline, contested counted:", {k: headline_counted[k] for k in ("no_person", "with_slip", "slip")})
    print("wrong fields:", [(x["id"], x["field"], x["read"], x["key"], x["rating"], x["outcome"], x["contested"]) for x in wrong])
    print("change:", {k: change[k] for k in ("result", "before_no_person_share", "after_no_person_share", "before_slips",
                                            "after_slips", "target_needless_before", "target_needless_after")})
    print("trial:", out["trial"]["judged"]["result"], "| rule pick:", out["rule_pick"])
    print("costs:", out["costs"])


if __name__ == "__main__":
    main()
