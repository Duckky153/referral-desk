"""Builds the page's data from the saved files only: site/data/desk.json (every count computed by results.py) and the
30 scored page images. A rebuild must match byte for byte (`--check`).

    python3 build.py           # writes site/data/desk.json, copies the page images
    python3 build.py --check   # rebuilds in memory and compares with what is saved
"""
import json
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
FIELDS = json.loads((HERE / "rules" / "fields.json").read_text())["fields"]
KIND_WORDS = {"typed": "Typed letter", "fax": "Fax-like form", "hand": "Handwritten-style form"}
GROUP_ORDER = ["Patient", "Insurance", "Referring office", "Referral"]
CAUSE_WORDS = {"a tick drawn between two boxes": "The X sits between two boxes; the answer key says unclear.",
               "day and month swapped": "Day and month swapped.", "look-alike digits (5/6)": "A 5 read as a 6.",
               "look-alike digits (3/8)": "A 3 read as an 8.", "look-alike digits (1/7)": "A 1 read as a 7."}


SHORT = {"urgency": "urgency mark", "date_sent": "date", "dob": "date of birth"}


def ratings_of(rid, field, labels):
    out = []
    for lab in labels:
        p = HERE / "runs" / lab / f"{rid}.json"
        if p.exists():
            a = json.loads(p.read_text())["answer"]
            out.append(((a or {}).get(field) or {}).get("rating"))
    return out


def span(xs):
    return str(min(xs)) if min(xs) == max(xs) else f"{min(xs)}–{max(xs)}"


def practice_rating(rid, field):
    a = json.loads((HERE / "runs" / "practice" / "final" / f"{rid}.json").read_text())["answer"]
    return ((a or {}).get(field) or {}).get("rating")


def desk():
    res = json.loads((HERE / "runs" / "results.json").read_text())
    boxes = json.loads((HERE / "data" / "boxes.json").read_text())
    boxes.update(json.loads((HERE / "data" / "test-set" / "boxes-test.json").read_text()))
    labels = {f["id"]: f["label"] for f in FIELDS}
    labels["urgency"] = "Urgency"   # the page's plain name; rules/fields.json keeps "Urgency, as marked"
    groups = {f["id"]: f["group"] for f in FIELDS}
    order = [f["id"] for f in FIELDS]
    logs = json.loads((HERE / "data" / "drawlog.json").read_text())
    logs.update(json.loads((HERE / "data" / "test-set" / "drawlog-test.json").read_text()))
    for rid, e in logs.items():   # on forms, the urgency evidence is the three tick boxes and their labels, not the whole block
        u = e.get("ubox") or {}
        if "Urgent" in u and "Routine" in u and boxes[rid].get("urgency"):
            boxes[rid]["urgency"] = [u["Urgent"][0] - 14, u["Urgent"][1] - 12, u["Urgent"][0] + 150, u["Routine"][3] + 12]
    refs = []
    for r in res["referrals"]:
        b = boxes[r["id"]]
        fields = []
        for f in r["fields"]:
            fields.append({**f, "label": labels[f["field"]], "group": groups[f["field"]],
                           "box": [round(x) for x in b.get(f["field"])] if b.get(f["field"]) else None})
        fields.sort(key=lambda x: (GROUP_ORDER.index(x["group"]), order.index(x["field"])))
        refs.append({"id": r["id"], "n": int(r["id"][1:]), "kind": r["kind"], "kind_words": KIND_WORDS[r["kind"]],
                     "set": r["set"], "office": r["office"], "reason": r["reason"], "no_person": r["no_person"],
                     "sent": r["sent"], "slips": r["slips"], "fields": fields})
    ch, tr = res["change"], res["trial"]
    wrong = [{**w, "label": labels[w["field"]], "cause_words": CAUSE_WORDS.get(w.get("cause") or "", "")} for w in res["wrong"]]
    closest = next((w for w in wrong if w["outcome"] == "slip" and not w["contested"]), None) or \
        next((w for w in wrong if w["outcome"] == "caught" and not w["contested"]), None)
    test_labels = [f"test/{x}" for x in ("v1a", "v1b", "v1c", "v2a", "v2b", "v2c")]
    if closest:
        labs = test_labels if closest["id"] in {r["id"] for r in res["referrals"] if r["set"] == "test"} else ["choosing/first", "choosing/trial"]
        rs = ratings_of(closest["id"], closest["field"], labs)
        closest = {**closest, "max_rating": max(rs), "reads": len(rs)}
    # wrong fields the change made the agent surer of: the test half (three reads each way) and the trial
    surer = []
    for w in res["wrong"]:
        if w["contested"]:
            continue
        if w["id"] in {r["id"] for r in res["referrals"] if r["set"] == "test"}:
            b = ratings_of(w["id"], w["field"], test_labels[:3]); a = ratings_of(w["id"], w["field"], test_labels[3:])
            trial = False
        else:
            b = ratings_of(w["id"], w["field"], ["choosing/first"]); a = ratings_of(w["id"], w["field"], ["choosing/trial"])
            trial = True
        if b and a:   # every wrong field, whichever way its rating moved
            surer.append({"id": w["id"], "field": w["field"], "label": SHORT.get(w["field"], labels[w["field"]]),
                          "before": span(b), "after": span(a), "trial": trial,
                          "way": "rose" if sum(a) / len(a) > sum(b) / len(b) else "fell" if sum(a) / len(a) < sum(b) / len(b) else "stayed"})
    hl = res["headline"]
    data = {
        "practice": json.loads((HERE / "data" / "slots.json").read_text())["practice"]["name"],
        "model": "Claude Sonnet 5.5", "model_id": res["model"], "T": res["T"],
        "bar": {"rests_on": [{**x, "label": labels[x["field"]], "rating": practice_rating(x["id"], x["field"])}
                             for x in res["bar"]["rests_on"]],
                "T_with_contested_counted": res["bar"]["T_with_contested_counted"]},
        "headline": {k: hl[k] for k in ("referrals", "no_person", "with_slip", "fields", "right", "slip", "needless", "caught", "rule")},
        "headline_counted": {k: res["headline_contested_counted"][k] for k in ("no_person", "with_slip", "slip")},
        "by_kind": hl["by_kind"],
        "slips": [{**s, "label": labels[s["field"]]} for s in res["slips"]],
        "wrong": wrong, "closest": closest,
        "referrals": refs,
        "change": {"result": ch["result"], "sentence": ch["sentence"], "reads_each": ch["reads_each"],
                   "before": {"no_person_share": ch["before_no_person_share"], "no_person_referrals": ch["before_no_person_referrals"],
                              "slips": ch["before_slips"], "failed": ch["before_failed"]},
                   "after": {"no_person_share": ch["after_no_person_share"], "no_person_referrals": ch["after_no_person_referrals"],
                             "slips": ch["after_slips"], "failed": ch["after_failed"]},
                   "target_needless": [ch["target_needless_before"], ch["target_needless_after"]],
                   "hand_ids_through": ch["hand_insurance_ids_through"],
                   "sure_but_wrong_after": ch["sure_but_wrong_after"],
                   "counted_result": res["change_contested_counted"]["result"], "surer": surer},
        "trial": {"result": tr["judged"]["result"], "sentence": tr["judged"]["sentence"],
                  "sure_but_wrong": tr["sure_but_wrong"],
                  "fields": [{**x, "label": labels[x["field"]]} for x in tr["sure_but_wrong_fields_after"]]},
        "rule_pick": res["rule_pick"],
        "thresholds": res["thresholds"],
        "audit": {**res["audit"], "contested_scored": [c for c in res["audit"]["contested"] if c[0].startswith("R")]},
        "costs": res["costs"],
    }
    return json.dumps(data, indent=1, ensure_ascii=False) + "\n"


def main(check=False):
    out = HERE / "site" / "data" / "desk.json"
    text = desk()
    if check:
        same = out.exists() and out.read_text() == text
        print("build --check:", "the page data matches the saved runs" if same else "MISMATCH")
        return 0 if same else 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    pages = HERE / "site" / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    ids = set()
    for r in json.loads(text)["referrals"]:
        src = (HERE / "data" / "pages" / f"{r['id']}.png") if r["set"] == "choosing" else \
              (HERE / "data" / "test-set" / "pages" / f"{r['id']}.png")
        shutil.copyfile(src, pages / f"{r['id']}.png")
        ids.add(r["id"])
    for f in pages.glob("*.png"):
        if f.stem not in ids:
            f.unlink()
    print(f"site data written: {len(ids)} referrals")
    return 0


if __name__ == "__main__":
    raise SystemExit(main("--check" in sys.argv))
