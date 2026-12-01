"""The scorer. Code only, no model. Matches each read value to the right answer by the field's match rule, sorts every
field into one of five outcomes at a bar T, and sums them.

Outcomes: "right" (sure and right: done with no person), "slip" (sure and wrong), "needless" (unsure and right: sent to
a person needlessly), "caught" (unsure and wrong, or an unclear key sent to a person), "rule" (urgency read as
"Not marked": always sent to a person, never needless). A failed read sends all its fields to a person ("failed").
"""
import datetime as dt
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
FIELDS = json.loads((HERE / "rules" / "fields.json").read_text())["fields"]
MATCH = {f["id"]: f["match"] for f in FIELDS}
TIER = {f["id"]: f["tier"] for f in FIELDS}
ALIASES = {}  # insurance company aliases, written before any read: none so far
TITLES = re.compile(r"\b(mr|mrs|ms|dr|md|do|np|pa|rn|phd|facc)\b\.?", re.I)


def norm_name(s):
    s = (s or "").replace("\u2019", "'").replace("\u2018", "'").replace("\u2010", "-").replace("\u2011", "-")
    s = TITLES.sub(" ", s)
    s = re.sub(r"[.,]", " ", s)
    return " ".join(s.lower().split())


def norm_date(s):
    s = (s or "").strip()
    for f in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%B %d, %Y", "%b %d, %Y"):
        try:
            d = dt.datetime.strptime(s, f).date()
            if f == "%m/%d/%y" and d.year > 2026:
                d = d.replace(year=d.year - 100)
            return d.isoformat()
        except ValueError:
            continue
    return None


def digits(s):
    d = re.sub(r"\D", "", s or "")
    return d[1:] if len(d) == 11 and d.startswith("1") else d


def norm_id(s):
    return re.sub(r"[\s\-]", "", (s or "")).upper()


def matches(field, read, key):
    """True when the read value means the same as the right answer under the field's rule."""
    if key is None:
        return read in (None, "")
    if read in (None, ""):
        return False
    m = MATCH[field]
    if m == "name":
        return norm_name(read) == norm_name(key)
    if m == "date":
        return norm_date(read) == key
    if m == "phone":
        return digits(read) == digits(key)
    if m == "id":
        return norm_id(read) == norm_id(key)
    if m == "digits":
        return re.sub(r"\D", "", read) == re.sub(r"\D", "", key)
    if m == "insurer":
        r = " ".join(read.lower().split())
        return r == key.lower() or r in [a.lower() for a in ALIASES.get(key, [])]
    if m == "urgency":
        return read.strip().lower() == key.lower()
    raise ValueError(m)


def outcome(field, read, key, T):
    """read: {"value", "rating", "seen"} or None for a failed read."""
    if read is None:
        return "failed"
    v, rating = read.get("value"), read.get("rating", 0)
    if field == "urgency" and (v or "").strip().lower() == "not marked":
        return "rule"
    if key == "unclear":
        return "caught" if rating < T else "slip"
    right = matches(field, v, key)
    sure = rating >= T
    if sure:
        return "right" if right else "slip"
    return "needless" if right else "caught"


def downgrade(read_v, key):
    """Urgency downgrades and upgrades, each counted apart (harm tier 2 and 5)."""
    order = {"urgent": 3, "soon": 2, "routine": 1, "not marked": 0}
    r, k = (read_v or "").strip().lower(), (key or "").lower()
    if r not in order or k not in order or r == k:
        return None
    if k == "not marked":
        return "not marked read as a level"
    return "downgrade" if order[r] < order[k] else "upgrade"


def score_read(rec_values, read, T, skip=()):
    """Outcomes for one referral's read. read is the structured answer dict, or None for a failed read. Fields in
    skip (contested: their key could not be confirmed) are left out."""
    out = {}
    for f in MATCH:
        if f in skip:
            continue
        out[f] = outcome(f, None if read is None else read.get(f), rec_values[f], T)
    return out


def no_person(outcomes):
    return all(o in ("right", "slip") for o in outcomes.values())


def summarize(records, reads, T, skip=frozenset()):
    """records: list of record dicts; reads: {id: answer or None}; skip: (id, field) pairs left out (contested).
    Returns the counts the page and the bars use."""
    s = {"referrals": 0, "no_person": 0, "with_slip": 0, "fields": 0, "right": 0, "slip": 0, "needless": 0,
         "caught": 0, "rule": 0, "failed_reads": 0, "slips_by_field": {}, "needless_by_field": {},
         "slips_by_tier": {str(t): 0 for t in range(1, 6)}, "urgency_downgrades": 0, "urgency_upgrades": 0}
    for r in records:
        if r["id"] not in reads:
            continue
        read = reads[r["id"]]
        s["referrals"] += 1
        if read is None:
            s["failed_reads"] += 1
        oc = score_read(r["values"], read, T, {f for (i, f) in skip if i == r["id"]})
        s["fields"] += len(oc)
        for f, o in oc.items():
            if o == "failed":
                continue
            s[o] += 1
            if o == "slip":
                s["slips_by_field"][f] = s["slips_by_field"].get(f, 0) + 1
                s["slips_by_tier"][str(TIER[f])] += 1
                if f == "urgency":
                    dg = downgrade((read.get(f) or {}).get("value"), r["values"][f])
                    if dg in ("downgrade", "not marked read as a level"):
                        s["urgency_downgrades"] += 1
                    elif dg == "upgrade":
                        s["urgency_upgrades"] += 1
            if o == "needless":
                s["needless_by_field"][f] = s["needless_by_field"].get(f, 0) + 1
        if read is not None and no_person(oc):
            s["no_person"] += 1
        if any(o == "slip" for o in oc.values()):
            s["with_slip"] += 1
    return s
