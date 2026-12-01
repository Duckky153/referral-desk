"""The name search: every made-up provider (first-and-last pair), office, practice and insurance company name is checked
against the public NPPES registry (exact match). Insurance companies and the practice are also checked by a web search,
recorded below in WEB with the date, query and result (the registry doesn't cover insurers). Generic client name;
nothing personal is sent.

    python3 names.py            # checks data/names.json, writes data/name-search.json
"""
import json
import pathlib
import time
import urllib.parse
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
API = "https://npiregistry.cms.hhs.gov/api/?version=2.1&limit=200&use_first_name_alias=False&"
UA = {"User-Agent": "research-prototype/0.1"}


# Web searches for the insurer names and the practice, run 2026-11-30 and 2026-12-01 (the first run's three insurer
# names were close to real companies and were replaced).
WEB = [
    {"name": "Quillmoor Health Plan", "query": '"Quillmoor Health Plan"', "date": "2026-11-30", "result": "no match"},
    {"name": "Fenmarch Mutual Health", "query": '"Fenmarch Mutual Health"', "date": "2026-11-30", "result": "no match"},
    {"name": "Tarnwick Care Plan", "query": '"Tarnwick" health plan OR insurance', "date": "2026-11-30", "result": "no match"},
    {"name": "Oakmere Health Partners", "query": '"Oakmere Health Partners"', "date": "2026-11-30", "result": "no match"},
    {"name": "Thistledown Care Plan", "query": '"Thistledown Care Plan"', "date": "2026-11-30",
     "result": "not used: a real home-care provider shares the first word"},
    {"name": "Corrowell Care Plan", "query": '"Corrowell Care Plan" OR "Corrowell Health"', "date": "2026-11-30",
     "result": "not used: close to a real care-coordination company's name"},
    {"name": "Tamsen Ridge Cardiology", "query": '"Tamsen Ridge Cardiology"', "date": "2026-12-01", "result": "no match"},
]


def nppes(**q):
    url = API + urllib.parse.urlencode(q)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        data = json.loads(r.read())
    return data.get("result_count", 0), data.get("results", [])


def exact_person(first, last):
    n, res = nppes(first_name=first, last_name=last)
    hits = [r for r in res if (r.get("basic", {}).get("first_name", "").lower() == first.lower()
                               and r.get("basic", {}).get("last_name", "").lower() == last.lower())]
    return len(hits)


def exact_org(name):
    n, res = nppes(organization_name=name)
    hits = [r for r in res if r.get("basic", {}).get("organization_name", "").lower() == name.lower()]
    return len(hits), n


def main():
    names = json.loads((HERE / "data" / "names.json").read_text())
    out = {"checked": time.strftime("%Y-%m-%d"), "source": "NPPES registry API v2.1 (exact match)", "people": [], "orgs": []}
    for p in names["providers"]:
        first, last = p.split(" ", 1)
        h = exact_person(first, last)
        out["people"].append({"name": p, "exact_matches": h})
        time.sleep(0.4)
    for o in names["practice_candidates"] + names["offices"] + names["insurers"]:
        h, n = exact_org(o)
        out["orgs"].append({"name": o, "exact_matches": h, "partial_results": n})
        time.sleep(0.4)
    out["web"] = WEB
    (HERE / "data" / "name-search.json").write_text(json.dumps(out, indent=1))
    bad = [x["name"] for x in out["people"] + out["orgs"] if x["exact_matches"]]
    print("exact matches:", bad or "none")
    for x in out["orgs"]:
        print(f"  {x['name']}: exact {x['exact_matches']}, partial results {x['partial_results']}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
