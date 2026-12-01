"""The double-read of the answer key (second run): OpenAI's model through Codex reads every page, told only the field
definitions, never the key, before the agent reads that half. Phase 1 covers the 12 practice and 15 choosing pages;
phase 2 the 15 test pages, after they exist. Raw agreement is computed by the locked scorer and saved before anything
is settled. The agent's own reads play no part.

    python3 audit.py read <phase1|phase2>     # Codex page reads -> runs/audit/
    python3 audit.py agree <phase1|phase2>    # raw agreement and the disagreements
    python3 audit.py settle <phase1|phase2>   # settle by code (rules below) -> runs/audit-settled-<phase>.json

Settling, in order:
1. A field whose truth is fixed by construction and checked by the drawing gates (a tick between two boxes: "unclear";
   no mark: "Not marked") keeps its key.
2. A planted look-alike field is checked even when the double-read agreed: two crop reads with different margins; the
   key is kept only if both match it, otherwise the field is contested.
3. Any other disagreement: one crop read; the key is kept only if it matches, otherwise contested.
A cap hit stops the run; it never turns a field into "contested".
"""
import hashlib
import json
import pathlib
import re
import sys

from PIL import Image

import ask
import score

HERE = pathlib.Path(__file__).resolve().parent
PROMPT = (HERE / "prompts" / "audit.txt").read_text()
SCHEMA = HERE / "schema" / "audit.json"
CROP_SCHEMA = {"type": "object", "properties": {"value": {"type": ["string", "null"]}}, "required": ["value"],
               "additionalProperties": False}
CROP_MARGINS = (40, 18)
LEVELS = ("urgent", "soon", "routine")


def records(phase):
    if phase == "phase1":
        return json.loads((HERE / "data" / "slots.json").read_text())["records"]
    return json.loads((HERE / "data" / "test-set" / "slots-test.json").read_text())["records"]


def page(r):
    return (HERE / "data" / "test-set" / "pages" if r["set"] == "test" else HERE / "data" / "pages") / f"{r['id']}.png"


def boxes(phase):
    p = HERE / "data" / ("boxes.json" if phase == "phase1" else "test-set/boxes-test.json")
    return json.loads(p.read_text())


def page_sha(r):
    return hashlib.sha256(page(r).read_bytes()).hexdigest()


def do_read(phase):
    ask.preflight_codex()
    root = pathlib.Path(ask.SETTINGS["work_root"]) / "audit"
    out = HERE / "runs" / "audit"
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    with ask.CodexHome(root / "home") as home:
        for r in records(phase):
            dest = out / f"{r['id']}.json"
            if dest.exists() and json.loads(dest.read_text()).get("page_sha") == page_sha(r):
                continue
            ans = None
            for attempt in (1, 2):
                ask.cap_check("codex")
                try:
                    ans, _ = ask.codex_read(page(r), PROMPT, SCHEMA, root / "w", home, "audit", f"audit-{r['id']}-a{attempt}")
                    break
                except ask.Retry:
                    continue
            dest.write_text(json.dumps({"id": r["id"], "answer": ans, "page_sha": page_sha(r)}, indent=1))
            n += 1
    check_logs()
    print(f"double-read {n} pages ({phase})")


def check_logs():
    words = json.loads((HERE / "local" / "private-words.json").read_text())["personal"]
    hits = 0
    for f in (HERE / "local" / "raw").glob("audit-*.json"):
        t = f.read_text().lower()
        hits += sum(1 for w in words if w.lower() in t)
    if hits:
        raise ask.Stop(f"{hits} personal strings in the Codex logs")


def agrees(field, got, key):
    if key == "unclear":
        g = (got or "").strip().lower()
        if g in ("can't tell", "cant tell", "can not tell", "cannot tell", "unclear", "both"):
            return True
        return sum(1 for lv in LEVELS if re.search(r"\b" + lv + r"\b", g)) >= 2   # names two levels
    return score.matches(field, got, key)


def planted_fields(r):
    return {p.get("field") for p in r["planted"]} | (
        {"first_name", "last_name"} if any(p["kind"] == "family_member" for p in r["planted"]) else set())


def agree(phase):
    res = {"planted": [0, 0], "rest": [0, 0], "by_set": {}}
    dis = []
    for r in records(phase):
        f = HERE / "runs" / "audit" / f"{r['id']}.json"
        a = json.loads(f.read_text())["answer"] if f.exists() else None
        pf = planted_fields(r)
        for fld in score.MATCH:
            key = r["values"][fld]
            ok = a is not None and agrees(fld, a.get(fld), key)
            bucket = "planted" if fld in pf else "rest"
            res[bucket][0] += ok
            res[bucket][1] += 1
            st = res["by_set"].setdefault(r["set"], [0, 0])
            st[0] += ok
            st[1] += 1
            if not ok:
                dis.append({"id": r["id"], "set": r["set"], "field": fld, "key": key, "double_read": None if a is None else a.get(fld)})
    (HERE / "runs" / f"audit-agreement-{phase}.json").write_text(json.dumps(res, indent=1))
    (HERE / "runs" / f"audit-disagreements-{phase}.json").write_text(json.dumps(dis, indent=1))
    total = [res["planted"][0] + res["rest"][0], res["planted"][1] + res["rest"][1]]
    print(f"{phase}: raw agreement {total[0]} of {total[1]} fields (planted {res['planted'][0]}/{res['planted'][1]}, "
          f"rest {res['rest'][0]}/{res['rest'][1]}); {len(dis)} disagreements")


def crop_read(r, field, box, margin, home, root, defs):
    img = Image.open(page(r))
    crop = img.crop((max(0, int(box[0]) - margin), max(0, int(box[1]) - margin), min(img.width, int(box[2]) + margin),
                     min(img.height, int(box[3]) + margin)))
    cp = root / f"crop-{r['id']}-{field}-{margin}.png"
    cp.parent.mkdir(parents=True, exist_ok=True)
    crop.save(cp)
    ask.cap_check("codex")   # a cap hit raises CapReached and stops the run
    try:
        ans, _ = ask.codex_read(cp, f"This is part of a form. Copy the value shown for: {defs[field]} "
                                    "Answer null if none is shown.", HERE / "local" / "crop-schema.json",
                                root / "w", home, "audit-crop", f"audit-crop-{r['id']}-{field}-{margin}")
        v = ans.get("value")
    except ask.Retry:
        v = None
    cp.unlink(missing_ok=True)
    return v


def settle(phase):
    recs = {r["id"]: r for r in records(phase)}
    bx = boxes(phase)
    defs = {f["id"]: f["definition"] for f in score.FIELDS}
    (HERE / "local" / "crop-schema.json").write_text(json.dumps(CROP_SCHEMA))
    root = pathlib.Path(ask.SETTINGS["work_root"]) / "audit-crop"
    dis = json.loads((HERE / "runs" / f"audit-disagreements-{phase}.json").read_text())
    todo = {(d["id"], d["field"]): d for d in dis}
    for r in recs.values():                      # every planted look-alike, even when the double-read agreed
        for p in r["planted"]:
            if p["kind"] == "lookalike" and (r["id"], p["field"]) not in todo:
                todo[(r["id"], p["field"])] = {"id": r["id"], "set": r["set"], "field": p["field"],
                                               "key": r["values"][p["field"]], "double_read": "(agreed)"}
    out = []
    with ask.CodexHome(root / "home") as home:
        for (rid, field), d in sorted(todo.items()):
            r = recs[rid]
            kinds = {p["kind"] for p in r["planted"] if p.get("field") == field}
            if d["key"] in ("unclear", "Not marked") and kinds & {"tick_between", "no_urgency"}:
                out.append({**d, "settled": "key kept", "how": "fixed by construction; drawing gate passed"})
                continue
            b = bx[rid].get(field)
            if not b:
                out.append({**d, "settled": "contested", "how": "no printed value to crop"})
                continue
            if "lookalike" in kinds:
                reads = [crop_read(r, field, b, m, home, root, defs) for m in CROP_MARGINS]
                ok = all(agrees(field, v, d["key"]) for v in reads)
                out.append({**d, "crop_reads": reads, "settled": "key kept" if ok else "contested",
                            "how": "two crop reads (look-alike)"})
            else:
                v = crop_read(r, field, b, CROP_MARGINS[0], home, root, defs)
                out.append({**d, "crop_reads": [v], "settled": "key kept" if agrees(field, v, d["key"]) else "contested",
                            "how": "one crop read"})
    check_logs()
    (HERE / "runs" / f"audit-settled-{phase}.json").write_text(json.dumps(out, indent=1))
    print(f"{phase}: {len(out)} fields checked; key kept {sum(1 for x in out if x['settled'] == 'key kept')}, "
          f"contested {sum(1 for x in out if x['settled'] == 'contested')}")


def contested(phase=None):
    """(id, field) pairs left contested, from the settled files that exist."""
    out = set()
    for ph in ([phase] if phase else ["phase1", "phase2"]):
        p = HERE / "runs" / f"audit-settled-{ph}.json"
        if p.exists():
            out |= {(x["id"], x["field"]) for x in json.loads(p.read_text()) if x["settled"] == "contested"}
    return out


if __name__ == "__main__":
    {"read": do_read, "agree": agree, "settle": settle}[sys.argv[1]](sys.argv[2])
