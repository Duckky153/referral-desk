"""Likely cause of a wrong field, by code only (plan section 5). A planted cause is named only when the error's shape
matches it; otherwise the shape list; otherwise "not explained". The model's own account is never used."""
import datetime as dt
import json
import pathlib

import score

HERE = pathlib.Path(__file__).resolve().parent
PRACTICE_DOCTORS = ["Marisol Quennell, MD", "Anders Lowery, MD"]


def _planted(r, kind):
    return next((p for p in r["planted"] if p["kind"] == kind), None)


def _edits(a, b):
    a, b = a or "", b or ""
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def likely_cause(r, field, read_value, practice_fax):
    key = r["values"][field]
    v = read_value
    if key == "unclear":
        if _planted(r, "tick_between"):
            return "a tick drawn between two boxes"
        return "not explained"
    if v in (None, ""):
        return "missed"
    la = _planted(r, "lookalike")
    if field == "insurance_id" and la:
        k, g = score.norm_id(key), score.norm_id(v)
        if len(k) == len(g):
            diffs = [(a, b) for a, b in zip(k, g) if a != b]
            pair = set(la["pair"].split("/"))
            if diffs and all({a, b} == pair for a, b in diffs):
                return f"look-alike digits ({la['pair']})"
    fm = _planted(r, "family_member")
    if fm and field in ("first_name", "last_name"):
        first, last = fm["distractor"].split(" ", 1)
        if score.norm_name(v) in (score.norm_name(first), score.norm_name(last), score.norm_name(fm["distractor"])) and \
                not score.matches(field, v, key):
            return "a family member's name on the insurance block"
    op = _planted(r, "office_phone")
    if op and field == "phone" and score.digits(v) == score.digits(op["distractor"]):
        return "the office's phone printed near the patient's"
    fh = _planted(r, "fax_header")
    if fh and field == "date_sent" and score.norm_date(v) == fh["distractor"]:
        return "the fax machine's timestamp"
    rs = _planted(r, "receiver_as_sender")
    if rs and field == "referring_fax" and score.digits(v) == score.digits(practice_fax):
        return "the receiver's details where the sender's should be"
    if rs and field == "referring_provider" and score.norm_name(v) in [score.norm_name(d) for d in PRACTICE_DOCTORS]:
        return "the receiver's details where the sender's should be"
    pt = _planted(r, "plan_type")
    if pt and field == "insurance_company" and " ".join(v.lower().split()) == pt["distractor"].lower():
        return "a plan type or employer printed beside the insurer"
    # shapes
    others = {f: val for f, val in r["values"].items() if f != field and val not in (None, "unclear", "Not marked")}
    for f, val in others.items():
        if score.matches(f, v, val) and score.MATCH[f] == score.MATCH[field]:
            return "another field's value"
    if score.MATCH[field] == "date":
        got, k = score.norm_date(v), key
        if got and k:
            g, kk = dt.date.fromisoformat(got), dt.date.fromisoformat(k)
            if (g.month, g.day) == (kk.day, kk.month) and g.year == kk.year:
                return "day and month swapped"
            if (g.month, g.day) == (kk.month, kk.day) and abs(g.year - kk.year) == 100:
                return "wrong century"
    if score.MATCH[field] in ("id", "digits", "phone", "name") and _edits(str(v).upper(), str(key).upper()) <= 2:
        return "a few characters off"
    return "not explained"
