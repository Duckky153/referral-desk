"""Checks every record against data/rules.md: value formats, plainly fake numbers, ages and dates, the reason list,
the letters' prose (and the test-half letter templates), the planted cases, unique last four digits across every
number, one NPI per provider, fax stamps on or after the date sent, no urgency word in any drawn string but the
urgency line, and that nothing names a real health system or insurer, or anything on the private word list.

    python3 check_records.py      # exit 1 on any failure
"""
import datetime as dt
import json
import pathlib
import re

import plan_slots as ps

HERE = pathlib.Path(__file__).resolve().parent
URGENCY_WORDS = re.compile(r"\b(urgent|urgently|soon|routine|asap|promptly|stat|quickly|earliest|priority)\b", re.I)
FIELDS = [f["id"] for f in json.loads((HERE / "rules" / "fields.json").read_text())["fields"]]
BANNED_NAMES = ["Stanford", "Medicare", "Blue Cross", "Aetna", "Cigna", "Humana", "UnitedHealthcare", "Epic", "athena"]
_PRIVATE = HERE / "local" / "private-words.json"
if _PRIVATE.exists():
    _p = json.loads(_PRIVATE.read_text())
    BANNED_NAMES += [w for w in _p.get("internal", []) if w[:1].isalpha() and not w.startswith("/")]


def luhn_ok(digits):
    return ps.luhn_ok(digits)


def letter_for(r, letters):
    if r["id"] in letters:
        return letters[r["id"]]
    order = letters.get("_test_order")
    if not order or r["id"] not in order:
        return None
    slot = "T" + str(sorted(order).index(r["id"]) + 1)
    v = r["values"]
    return letters[slot].replace("{name}", f"{v['first_name']} {v['last_name']}").replace("{reason}", r["reason"])


def check_record(r, letters):
    v, errs = r["values"], []
    if set(v) != set(FIELDS):
        errs.append("fields differ from rules/fields.json")
    for f in ("phone", "referring_fax"):
        if not re.fullmatch(r"\((330|419|740)\) 555-01\d\d", v[f]):
            errs.append(f"{f} not in 555-0100 to 555-0199")
    if not re.fullmatch(r"[A-Z]{2}-\d{8}", v["insurance_id"]):
        errs.append("insurance ID shape")
    if not re.fullmatch(r"\d{10}", v["npi"]) or luhn_ok("80840" + v["npi"]):
        errs.append("NPI could be issued")
    if not re.fullmatch(r"\d{5,6}", v["group_number"]):
        errs.append("group number")
    sent, dob = dt.date.fromisoformat(v["date_sent"]), dt.date.fromisoformat(v["dob"])
    age = (sent - dob).days / 365.25
    if not 30 <= age <= 85.5:
        errs.append(f"age {age:.1f}")
    if sent.year != 2026:
        errs.append("date sent not in 2026")
    if v["insurance_company"] not in [n for n, _ in ps.INSURERS]:
        errs.append("insurance company not on the list")
    if v["urgency"] not in ("Urgent", "Soon", "Routine", "Not marked", "unclear"):
        errs.append("urgency value")
    if r["reason"] not in ps.REASONS:
        errs.append("reason not on the allow-list")
    if v["first_name"] not in ps.FIRST or v["last_name"] not in ps.LAST:
        errs.append("patient name not from the lists")
    kinds = {p["kind"] for p in r["planted"]}
    if "tick_between" in kinds and v["urgency"] != "unclear":
        errs.append("tick between boxes without key 'unclear'")
    if "no_urgency" in kinds and v["urgency"] != "Not marked":
        errs.append("no mark without key 'Not marked'")
    if "day_first" in kinds and dt.date.fromisoformat(v["dob"]).day <= 12:
        errs.append("day-first date with day 12 or less")
    for p in r["planted"]:
        if p.get("field") and p["field"] not in FIELDS:
            errs.append(f"planted case on unknown field {p['field']}")
    if "fax_header" in kinds:
        stamp = next(p["distractor"] for p in r["planted"] if p["kind"] == "fax_header")
        if stamp <= v["date_sent"]:
            errs.append("fax stamp not after the date sent")
    blob = json.dumps(r) + " " + (letter_for(r, letters or {}) or "")
    for b in BANNED_NAMES:
        if re.search(r"\b" + re.escape(b) + r"\b", blob):
            errs.append(f"names {b}")
    if r["kind"] == "typed":
        body = letter_for(r, letters or {})
        if not body:
            errs.append("typed letter has no prose")
        else:
            if r["reason"] not in body:
                errs.append("prose doesn't hold the reason word for word")
            rest = body.replace(r["reason"], " ")
            for n in (v["first_name"], v["last_name"]):
                rest = rest.replace(n, " ")
            if re.search(r"\d", rest):
                errs.append("a number in the prose")
            if URGENCY_WORDS.search(rest):
                errs.append("an urgency word in the prose")
            others = [n for n in ps.FIRST + ps.LAST if n not in (v["first_name"], v["last_name"])
                      and re.search(r"\b" + re.escape(n) + r"\b", rest)]
            provider_names = [w for o in ps.OFFICES for f, l, _ in o["providers"] for w in (f, l)] + ["Quennell", "Lowery"]
            others += [n for n in provider_names if re.search(r"\b" + re.escape(n) + r"\b", rest)]
            if others:
                errs.append("an unplanned name in the prose")
            n_sent = len(re.findall(r"[.!?](\s|$)", re.sub(r"\b(Mr|Ms|Mrs|Dr)\.", r"\1", body.strip())))
            if not 2 <= n_sent <= 4:
                errs.append(f"{n_sent} sentences")
    return errs


def check_templates(letters):
    """The five test-half letters, written in phase 1 with {name} and {reason}."""
    errs = []
    for k in ("T1", "T2", "T3", "T4", "T5"):
        body = letters.get(k)
        if not body or "{reason}" not in body:
            errs.append(f"{k}: no {{reason}} placeholder")
            continue
        rest = body.replace("{reason}", " ").replace("{name}", " ")
        if re.search(r"\d", rest) or URGENCY_WORDS.search(rest) or re.search(r"\{[a-z]+\}", rest):
            errs.append(f"{k}: a number, urgency word or unknown placeholder")
        if re.search(r"\b(he|she|him|her|his|hers)\b", rest, re.I):
            errs.append(f"{k}: a pronoun (the name isn't known yet)")
    return errs


def drawn_strings_ok(log_path):
    """No urgency word in any drawn string except the form's box labels and the letter's urgency line."""
    if not log_path.exists():
        return []
    errs = []
    for rid, e in json.loads(log_path.read_text()).items():
        for s in e["strings"]:
            if s in ("Urgent", "Soon", "Routine") or re.fullmatch(r"Urgency: (Urgent|Soon|Routine)\.", s) or s == "Urgency":
                continue
            if URGENCY_WORDS.search(s):
                errs.append(f"{rid}: an urgency word in a drawn string")
    return errs


def load_all():
    pub = json.loads((HERE / "data" / "slots.json").read_text())
    letters = json.loads((HERE / "data" / "letters.json").read_text())
    tpath = HERE / "data" / "test-set" / "slots-test.json"
    test = json.loads(tpath.read_text()) if tpath.exists() else {"records": []}
    if test["records"]:
        letters = dict(letters)
        letters["_test_order"] = [r["id"] for r in test["records"] if r["kind"] == "typed"]
    return pub, test, letters


def main():
    pub, test, letters = load_all()
    bad, msgs = 0, []
    for r in pub["records"] + test["records"]:
        e = check_record(r, letters)
        if e:
            bad += 1
            msgs.append(f"{r['id']}: " + "; ".join(e))
    msgs += check_templates(letters)
    allr = pub["records"] + test["records"]
    nums = [r["values"]["phone"] for r in allr] + [ps.PRACTICE["phone"], ps.PRACTICE["fax"]] + \
        [o[k] for o in ps.OFFICES for k in ("phone", "fax")]
    dup4 = len(nums) - len({n[-4:] for n in nums})
    npi = {}
    for r in allr:
        npi.setdefault(ps.provider_key(r), set()).add(r["values"]["npi"])
    multi = [k for k, s in npi.items() if len(s) > 1]
    if test["records"] and test["npis"] != pub["npis"]:
        multi.append("the test half's NPI table differs")
    msgs += drawn_strings_ok(HERE / "data" / "drawlog.json") + drawn_strings_ok(HERE / "data" / "test-set" / "drawlog-test.json")
    for m in msgs:
        print(m)
    print(f"records: {len(allr) - bad} of {len(allr)} pass; numbers sharing a last four: {dup4}; "
          f"providers with more than one NPI: {len(multi)}; other problems: {len(msgs) - bad}")
    return 1 if msgs or dup4 or multi else 0


if __name__ == "__main__":
    raise SystemExit(main())
