"""The rule that chooses the one change, and the bars that judge it (plan section 7). Written and locked before the
first scored read. Code only."""
import json
import pathlib

import causes
import score

HERE = pathlib.Path(__file__).resolve().parent
BARS = json.loads((HERE / "bars.json").read_text())
FIELD_ORDER = [f["id"] for f in score.FIELDS]


def contested_fields():
    """(id, field) pairs the double-read left contested (runs/audit-settled-phase1.json and -phase2.json). One treatment
    everywhere: the bar rule, the change rule, the judge and the headline leave them out, and each is also reported
    with them counted."""
    out = set()
    for ph in ("phase1", "phase2"):
        path = HERE / "runs" / f"audit-settled-{ph}.json"
        if path.exists():
            out |= {(d["id"], d["field"]) for d in json.loads(path.read_text()) if d.get("settled") == "contested"}
    return out


def choose_target(records, reads, T, practice_fax, skip=frozenset()):
    """From the choosing set's first reads: the most harmful field with at least 2 slips sharing a cause (tie: more
    slips, then field order); else the most harmful single slip; else the field with the most needless sends
    (sent-by-rule and unclear excluded). Returns {"type", "field", "cause", "slips", "needless"}."""
    slips = {}
    needless = {}
    for r in records:
        a = reads.get(r["id"])
        oc = score.score_read(r["values"], a, T)
        for f, o in oc.items():
            if (r["id"], f) in skip:
                continue
            if o == "slip":
                c = causes.likely_cause(r, f, (a.get(f) or {}).get("value"), practice_fax)
                slips.setdefault(f, []).append(c)
            elif o == "needless" and r["values"][f] not in ("unclear",):
                needless[f] = needless.get(f, 0) + 1

    def rank(f):
        return (score.TIER[f], FIELD_ORDER.index(f))

    shared = []
    for f, cs in slips.items():
        for c in set(cs):
            if cs.count(c) >= 2:
                shared.append((f, c, cs.count(c)))
    if shared:
        f, c, n = sorted(shared, key=lambda x: (rank(x[0])[0], -x[2], rank(x[0])[1]))[0]
        return {"type": "slip-cutting", "field": f, "cause": c, "slips": n, "rule": "at least 2 slips sharing a cause"}
    if slips:
        f = sorted(slips, key=rank)[0]
        return {"type": "slip-cutting", "field": f, "cause": slips[f][0], "slips": len(slips[f]),
                "rule": "the most harmful single slip"}
    if needless:
        f = sorted(needless, key=lambda x: (-needless[x], rank(x)))[0]
        return {"type": "needless-sends", "field": f, "cause": None, "needless": needless[f],
                "rule": "no slips: the field with the most needless sends"}
    return {"type": "none", "field": None, "rule": "no slips and no needless sends"}


def _avg(xs):
    return sum(xs) / len(xs) if xs else 0.0


def _swing(xs):
    return max(xs) - min(xs) if xs else 0


def judge(records, v1_reads, v2_reads, T, target, skip=frozenset()):
    """v1_reads, v2_reads: lists of {id: answer} (3 each, or 2 if the pre-run cap rule cut them). Returns the result
    key, the numbers behind it, and the guards."""
    def per(reads_list):
        return [score.summarize(records, rd, T, skip) for rd in reads_list]
    s1, s2 = per(v1_reads), per(v2_reads)
    slips1, slips2 = [s["slip"] for s in s1], [s["slip"] for s in s2]
    nop_share1 = [(s["right"] + s["slip"]) / s["fields"] for s in s1]
    nop_share2 = [(s["right"] + s["slip"]) / s["fields"] for s in s2]
    failed1, failed2 = sum(s["failed_reads"] for s in s1), sum(s["failed_reads"] for s in s2)
    SW = _swing(slips1)
    f = target["field"]
    out = {"before_slips": _avg(slips1), "after_slips": _avg(slips2), "swing": SW,
           "before_no_person_share": _avg(nop_share1), "after_no_person_share": _avg(nop_share2),
           "before_no_person_referrals": _avg([s["no_person"] for s in s1]),
           "after_no_person_referrals": _avg([s["no_person"] for s in s2]),
           "before_failed": failed1, "after_failed": failed2, "reads_each": len(v1_reads), "guards": {}}
    if target["type"] == "slip-cutting":
        g = out["guards"]
        for fld in FIELD_ORDER:
            if score.TIER[fld] <= 3:
                a1 = [s["slips_by_field"].get(fld, 0) for s in s1]
                a2 = [s["slips_by_field"].get(fld, 0) for s in s2]
                if _avg(a2) - _avg(a1) >= 1 + _swing(a1):
                    g[f"tier 1-3 field worse: {fld}"] = True
        if (_avg(nop_share1) - _avg(nop_share2)) * 100 > BARS["share_drop_points"]:
            g["share of fields with no person fell more than 5 points"] = True
        n1 = [s["needless_by_field"].get(f, 0) for s in s1]
        n2 = [s["needless_by_field"].get(f, 0) for s in s2]
        if _avg(n2) - _avg(n1) > max(BARS["target_needless_rise"], _swing(n1)):
            g["the target field's needless sends rose too much"] = True
        if failed2 > failed1:
            g["more failed reads after the change"] = True
        if _avg(slips1) < BARS["too_few_slips"]:
            res = "too_few"
        elif _avg(slips2) >= _avg(slips1) or any(g.values()):
            res = "did_not_work"
        elif _avg(slips2) <= _avg(slips1) / 2 and (_avg(slips1) - _avg(slips2)) > SW:
            res = "met"
        else:
            res = "missed"
    elif target["type"] == "needless-sends":
        rise = (_avg(nop_share2) - _avg(nop_share1)) * 100
        if rise <= 0 or (_avg(slips2) - _avg(slips1)) > SW or failed2 > failed1:
            res = "did_not_work"
        elif rise >= BARS["share_rise_points"]:
            res = "met"
        else:
            res = "missed"
    else:
        res = "too_few"
    out["result"] = res
    out["sentence"] = BARS["sentences"][res]
    return out
