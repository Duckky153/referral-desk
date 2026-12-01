"""Plans the referrals' values (the answer key) and planted cases from fixed seeds, in two phases.

Phase 1 plans the 12 practice and 15 choosing referrals. Phase 2 plans the 15 test referrals only after the change is
locked: its seed is built from the fingerprint of the `fix` lock stage and a public drand round published after it, so
the test referrals could not be known before the change was fixed (PLAN-v6). Planted cases follow a fixed table, the
same for both halves.

    python3 plan_slots.py                 # phase 1: data/slots.json, data/manifest.json
    python3 plan_slots.py --phase2        # phase 2: data/test-set/slots-test.json, from runs/test-seed.json
    python3 plan_slots.py --phase2 --check   # recomputes phase 2 and compares byte for byte
"""
import datetime as dt
import hashlib
import json
import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent
SEED = "referral-desk|slots|v2"
TEST_SEED_PREFIX = "referral-desk|test|v2|"
KINDS = ["typed", "fax", "hand"]

PRACTICE = {"name": "Tamsen Ridge Cardiology", "street": "410 Larkspur Avenue, Suite 200", "town": "Tamsen Ridge, OH 44991",
            "phone": "(330) 555-0110", "fax": "(330) 555-0111",
            "doctors": ["Marisol Quennell, MD", "Anders Lowery, MD"]}
OFFICES = [
    {"name": "Wrenfield Family Medicine", "street": "22 Wrenfield Court", "phone": "(330) 555-0120", "fax": "(330) 555-0121",
     "providers": [("Imogen", "Thackery", "MD"), ("Wren", "Abernathy", "NP")]},
    {"name": "Ashgrove Internal Medicine", "street": "1875 Ashgrove Road", "phone": "(419) 555-0130", "fax": "(419) 555-0131",
     "providers": [("Lucan", "Brevard", "MD")]},
    {"name": "Pell Creek Family Practice", "street": "9 Pell Creek Lane", "phone": "(740) 555-0140", "fax": "(740) 555-0141",
     "providers": [("Odette", "Fairweather", "DO"), ("Soren", "Kettleby", "MD")]},
    {"name": "Sallow Lane Internal Medicine", "street": "300 Sallow Lane", "phone": "(330) 555-0150", "fax": "(330) 555-0151",
     "providers": [("Casimir", "Holloway", "MD")]},
]
INSURERS = [("Quillmoor Health Plan", "QV"), ("Fenmarch Mutual Health", "WK"), ("Tarnwick Care Plan", "JN"),
            ("Oakmere Health Partners", "XR")]
PLAN_TYPES = ["PPO", "HMO", "EPO"]
EMPLOYERS = ["Kestrel Valley Tool Works", "Marlow Street Foods", "Tamsen Ridge School District", "Bellcourt Logistics"]
FIRST = ["Dolores", "Marcus", "Annika", "Terrence", "Yvette", "Gideon", "Rosalind", "Emeka", "Lucinda", "Rafael", "Bettina",
         "Harlan", "Noreen", "Ishaan", "Colette", "Desmond", "Mireille", "Bertram", "Saoirse", "Leopold", "Imelda", "Osgood",
         "Francine", "Tobias", "Agnieszka", "Cyrus", "Henrietta", "Matthias", "Odalys", "Wendell", "Priscilla", "Anselm",
         "Zainab", "Florian", "Greta", "Lazarus", "Marguerite", "Rudy", "Thea", "Viggo", "Winifred", "Ezekiel", "Juniper",
         "Ambrose", "Philippa", "Cornelius", "Delphine", "Ignatius"]
LAST = ["Okafor-Lyle", "Brannigan", "Castellano", "Duquesne", "Eversley", "Fitzwater", "Gallardo", "Halvorsen", "Ingersoll",
        "Jablonski", "Kowalczyk", "Lindqvist", "Marchetti", "Nakashima", "O'Rourke", "Pemberton", "Quintero", "Ravensworth",
        "Stavros", "Thibodeaux", "Underhill", "Vasquez-Moore", "Whitcombe", "Yarborough", "Zimmerly", "Ashcombe", "Belcourt",
        "Calloway", "Delacroix", "Ellsworth", "Farrington", "Grimaldi", "Holbrook", "Iverson", "Kerrigan", "Lockhart",
        "Montague", "Northcott", "Ostrander", "Pellegrini", "Rasmussen", "Sorensen", "Tillinghast", "Vanderpool", "Wexford",
        "Abernethy-Cole", "Brightman", "Corrigan"]
REASONS = ["Evaluation of heart palpitations", "Follow-up of high blood pressure",
           "Review of an abnormal ECG from a yearly physical", "Evaluation of a heart murmur heard on exam",
           "Management of high cholesterol", "Follow-up after a stress test", "Evaluation of ankle swelling",
           "Second opinion on a heart rhythm finding", "Review of echocardiogram results", "Evaluation before planned surgery"]
LOOKALIKE_PAIRS = ["3/8", "1/7", "5/6"]

# The planted table for each half of 15 (and for the 12 practice referrals): (kind, page kind, detail).
TABLE = [
    ("lookalike", "fax", "3/8"), ("lookalike", "hand", "1/7"), ("lookalike", "fax", "5/6"),
    ("office_phone", "typed", None), ("office_phone", "fax", None), ("office_phone", "hand", None),
    ("fax_header", "fax", None), ("fax_header", "fax", None), ("fax_header", "fax", None),
    ("family_member", "typed", None), ("family_member", "hand", None),
    ("tick_between", "fax", "Urgent/Soon"),
    ("no_urgency", "typed", None), ("no_urgency", "fax", None),
    ("day_first", "hand", None),
    ("two_digit_year", "fax", None),
    ("receiver_as_sender", "fax", None),
    ("plan_type", "fax", None), ("plan_type", "hand", None),
]
EXCLUSIVE = [{"tick_between", "no_urgency"}, {"day_first", "two_digit_year"}, {"fax_header", "receiver_as_sender"}]
MAX_PER_RECORD = 3
# ids by half: typed R01-R10, fax R11-R20, hand R21-R30; the choosing half takes the first five of each kind
CHOOSING_IDS = [f"R{i:02d}" for i in list(range(1, 6)) + list(range(11, 16)) + list(range(21, 26))]
TEST_IDS = [f"R{i:02d}" for i in list(range(6, 11)) + list(range(16, 21)) + list(range(26, 31))]
PRACTICE_IDS = [f"P{i:02d}" for i in range(1, 13)]


def luhn_ok(digits):
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def fake_npi(rng):
    """Ten digits that fail the NPI check digit (Luhn over '80840' + the number), so none can be issued."""
    while True:
        body = str(rng.choice([1, 2])) + "".join(str(rng.randint(0, 9)) for _ in range(9))
        if not luhn_ok("80840" + body):
            return body


def last4(p):
    return p[-4:]


def phone(rng, used_last4):
    """A 555-01XX number whose last four digits no other number in the build uses."""
    while True:
        p = f"({rng.choice(['330', '419', '740'])}) 555-01{rng.randint(0, 99):02d}"
        if last4(p) not in used_last4:
            used_last4.add(last4(p))
            return p


def plan_records(rng, ids, kinds, used_last4, names_pool):
    recs = []
    for rid, kind in zip(ids, kinds):
        office = rng.choice(OFFICES)
        first, last, cred = rng.choice(office["providers"])
        insurer, pref = rng.choice(INSURERS)
        pf, pl = names_pool.pop()
        sent = dt.date(2026, 10, 1) + dt.timedelta(days=rng.randint(0, 55))
        age_days = rng.randint(30 * 365 + 10, 85 * 365 - 10)
        dob = sent - dt.timedelta(days=age_days)
        recs.append({
            "id": rid, "kind": kind, "office": office["name"],
            "values": {
                "first_name": pf, "last_name": pl, "dob": dob.isoformat(), "phone": phone(rng, used_last4),
                "insurance_company": insurer, "insurance_id": f"{pref}-{rng.randint(10_000_000, 99_999_999)}",
                "group_number": str(rng.randint(10000, 999999)),
                "referring_provider": f"{first} {last}, {cred}", "npi": None,
                "referring_fax": office["fax"], "date_sent": sent.isoformat(),
                "urgency": rng.choice(["Urgent", "Soon", "Routine", "Routine"]),
            },
            "reason": rng.choice(REASONS), "planted": [],
        })
    return recs


def assign_planted(rng, recs):
    """Each row of the table goes to a record of its page kind, at most three plants per record, never two that
    change the same field. The most restricted rows go first; ties are broken by the seed."""
    rows = sorted(TABLE, key=lambda r: (sum(1 for x in TABLE if x[1] == r[1]), r[0]), reverse=True)
    for name, kind, detail in rows:
        pool = [r for r in recs if r["kind"] == kind and len(r["planted"]) < MAX_PER_RECORD
                and name not in {p["kind"] for p in r["planted"]}
                and not any(name in ex and (ex - {name}) & {p["kind"] for p in r["planted"]} for ex in EXCLUSIVE)]
        if not pool:
            raise RuntimeError(f"no record left for {name} on a {kind} page")
        pool.sort(key=lambda r: (len(r["planted"]), r["id"]))
        least = [r for r in pool if len(r["planted"]) == len(pool[0]["planted"])]
        r = rng.choice(least)
        r["planted"].append({"kind": name, **({"detail": detail} if detail else {})})


def apply_planted(rng, r):
    v = r["values"]
    for p in r["planted"]:
        k = p["kind"]
        if k == "lookalike":
            a, b = p["detail"].split("/")
            digits = list(v["insurance_id"][3:])
            pos = rng.randrange(len(digits))
            digits[pos] = a
            v["insurance_id"] = v["insurance_id"][:3] + "".join(digits)
            p.update({"pair": f"{a}/{b}", "position": pos, "field": "insurance_id"})
        elif k == "office_phone":
            p.update({"field": "phone", "distractor": next(o["phone"] for o in OFFICES if o["name"] == r["office"])})
        elif k == "fax_header":
            stamp = (dt.date.fromisoformat(v["date_sent"]) + dt.timedelta(days=rng.choice([1, 2, 3]))).isoformat()
            p.update({"field": "date_sent", "distractor": stamp})
        elif k == "family_member":
            other = rng.choice([f for f in FIRST if f != v["first_name"]])
            p.update({"field": "first_name", "distractor": f"{other} {v['last_name']}",
                      "relation": rng.choice(["spouse", "parent"])})
        elif k == "tick_between":
            v["urgency"] = "unclear"
            p.update({"field": "urgency", "boxes": p["detail"].split("/")})
        elif k == "no_urgency":
            v["urgency"] = "Not marked"
            p.update({"field": "urgency"})
        elif k == "day_first":
            d = dt.date.fromisoformat(v["dob"])
            if d.day <= 12:
                d = d.replace(day=rng.randint(13, 28))
                v["dob"] = d.isoformat()
            p.update({"field": "dob", "printed": f"{d.day:02d}/{d.month:02d}/{d.year}"})
        elif k == "two_digit_year":
            d = dt.date.fromisoformat(v["dob"])
            p.update({"field": "dob", "printed": f"{d.month:02d}/{d.day:02d}/{d.year % 100:02d}"})
        elif k == "receiver_as_sender":
            p.update({"field": "referring_fax", "distractor": PRACTICE["fax"]})
        elif k == "plan_type":
            p.update({"field": "insurance_company", "distractor": rng.choice(PLAN_TYPES + EMPLOYERS)})


def provider_key(r):
    return " ".join(r["values"]["referring_provider"].split(",")[0].split(" ", 1))


def fixed_numbers():
    nums = [PRACTICE["phone"], PRACTICE["fax"]] + [o["phone"] for o in OFFICES] + [o["fax"] for o in OFFICES]
    return {last4(n) for n in nums}


def common_block(npis, seed):
    return {"practice": PRACTICE, "offices": OFFICES, "insurers": [{"name": n, "id_prefix": p} for n, p in INSURERS],
            "npis": npis, "seed": seed}


def names_pool_from(rng):
    pool = [(f, l) for f, l in zip(rng.sample(FIRST, len(FIRST)), rng.sample(LAST, len(LAST)))]
    rng.shuffle(pool)
    return pool


def phase1():
    rng = random.Random(SEED)
    pool = names_pool_from(rng)
    used = set(fixed_numbers())
    npis = {f"{f} {l}": fake_npi(rng) for o in OFFICES for f, l, _ in o["providers"]}
    practice = plan_records(rng, PRACTICE_IDS, [k for k in KINDS for _ in range(4)], used, pool)
    choosing = plan_records(rng, CHOOSING_IDS, [k for k in KINDS for _ in range(5)], used, pool)
    for group, label in ((practice, "practice"), (choosing, "choosing")):
        assign_planted(rng, group)
        for r in group:
            r["values"]["npi"] = npis[provider_key(r)]
            apply_planted(rng, r)
            r["set"] = label
    data = HERE / "data"
    data.mkdir(exist_ok=True)
    (data / "slots.json").write_text(json.dumps({**common_block(npis, SEED), "records": practice + choosing}, indent=1))
    manifest = {
        "seeds": {"records_phase1": SEED, "drawing": "referral-desk|draw|v2|<id>",
                  "test_half": TEST_SEED_PREFIX + "<fp>|<drand randomness>",
                  "fp": "sha256 of the sorted 'path:sha256' lines of the fix stage's files in lock.json",
                  "drand": "the first round published at least 10 minutes after the fix lock's time"},
        "ids": {"practice": PRACTICE_IDS, "choosing": CHOOSING_IDS, "test": TEST_IDS},
        "table_per_half": [{"kind": k, "page": pk, "detail": d} for k, pk, d in TABLE],
        "max_plants_per_record": MAX_PER_RECORD, "exclusive": [sorted(e) for e in EXCLUSIVE],
        "insurers": [n for n, _ in INSURERS],
    }
    (data / "manifest.json").write_text(json.dumps(manifest, indent=1))
    print(f"phase 1: planned {len(practice)} practice and {len(choosing)} choosing referrals")
    for name in dict.fromkeys(k for k, _, _ in TABLE):
        c = sum(1 for r in choosing for p in r["planted"] if p["kind"] == name)
        print(f"  {name}: {c}")


def test_seed():
    s = json.loads((HERE / "runs" / "test-seed.json").read_text())
    return TEST_SEED_PREFIX + s["fp"] + "|" + s["drand_randomness"]


def phase2_records():
    pub = json.loads((HERE / "data" / "slots.json").read_text())
    seed = test_seed()
    rng = random.Random(seed)
    used_names = {(r["values"]["first_name"], r["values"]["last_name"]) for r in pub["records"]}
    base = names_pool_from(random.Random(SEED))
    pool = [n for n in base if n not in used_names and n[0] not in {u[0] for u in used_names}
            and n[1] not in {u[1] for u in used_names}]
    rng.shuffle(pool)
    used = set(fixed_numbers()) | {last4(r["values"]["phone"]) for r in pub["records"]}
    test = plan_records(rng, TEST_IDS, [k for k in KINDS for _ in range(5)], used, pool)
    assign_planted(rng, test)
    for r in test:
        r["values"]["npi"] = pub["npis"][provider_key(r)]
        apply_planted(rng, r)
        r["set"] = "test"
    return {**common_block(pub["npis"], seed), "records": test}


def phase2(check=False):
    out = HERE / "data" / "test-set" / "slots-test.json"
    text = json.dumps(phase2_records(), indent=1)
    if check:
        same = out.exists() and out.read_text() == text
        print("phase 2 check: the test records match their seed" if same else "phase 2 check: MISMATCH")
        return 0 if same else 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    print("phase 2: planned 15 test referrals")
    return 0


if __name__ == "__main__":
    if "--phase2" in sys.argv:
        sys.exit(phase2(check="--check" in sys.argv))
    phase1()
