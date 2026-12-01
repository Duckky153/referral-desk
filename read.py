"""Runs the reader over one set of pages and saves each answer with the fingerprints of the page and the record it read.

    python3 read.py practice <label>        # the 12 practice pages -> runs/practice/<label>/
    python3 read.py choosing <label>        # the 15 choosing pages  -> runs/choosing/<label>/
    python3 read.py test <label>            # the 15 test pages      -> runs/test/<label>/ (only after the fix lock)

The instruction is prompts/read.txt (or --prompt <file>). Each page gets one unchanged retry; a second failure is a
failed read (saved as null). A saved answer is reused only when its page and record fingerprints match the current
ones. Caps from settings.json (this run and the whole build) are checked before every call.
"""
import json
import pathlib
import sys

import ask

HERE = pathlib.Path(__file__).resolve().parent
SCHEMA = HERE / "schema" / "read.json"


def record_sha(r):
    return ask.sha(json.dumps(r, sort_keys=True))


def pages_for(which):
    if which == "test":
        recs = json.loads((HERE / "data" / "test-set" / "slots-test.json").read_text())["records"]
        return [(r, HERE / "data" / "test-set" / "pages" / f"{r['id']}.png") for r in recs]
    recs = json.loads((HERE / "data" / "slots.json").read_text())["records"]
    return [(r, HERE / "data" / "pages" / f"{r['id']}.png") for r in recs if r["set"] == which]


def current(dest, r, img):
    """A saved answer counts only if it was made from this page and this record."""
    if not dest.exists():
        return False
    saved = json.loads(dest.read_text())
    return saved.get("page_sha") == ask.sha(img.read_bytes()) and saved.get("record_sha") == record_sha(r)


def main(which, label, prompt_file=None):
    prompt = (pathlib.Path(prompt_file) if prompt_file else HERE / "prompts" / "read.txt").read_text()
    out = HERE / "runs" / which / label
    out.mkdir(parents=True, exist_ok=True)
    work = pathlib.Path(ask.SETTINGS["work_root"]) / "reads"
    done = failed = 0
    for r, img in pages_for(which):
        dest = out / f"{r['id']}.json"
        if current(dest, r, img):
            continue
        answer, meta, attempt = None, None, 0
        for attempt in (1, 2):
            ask.cap_check("claude")
            try:
                answer, meta = ask.claude_read(img, prompt, SCHEMA, work / "page", "read", f"{which}-{label}-{r['id']}-a{attempt}")
                break
            except ask.Retry as e:
                meta = {"retry": str(e)}
                continue
        rec = {"id": r["id"], "answer": answer, "attempts": attempt, "model": ask.SETTINGS["reader"]["model"],
               "prompt_sha": ask.sha(prompt), "page_sha": ask.sha(img.read_bytes()), "record_sha": record_sha(r),
               "notional_usd": (meta or {}).get("notional_usd")}
        dest.write_text(json.dumps(rec, indent=1))
        done += 1
        failed += answer is None
    print(f"read {done} pages ({failed} failed) into {out.relative_to(HERE)}")


if __name__ == "__main__":
    args = sys.argv[1:]
    pf = None
    if "--prompt" in args:
        i = args.index("--prompt")
        pf = args[i + 1]
        args = args[:i] + args[i + 2:]
    main(args[0], args[1], pf)
