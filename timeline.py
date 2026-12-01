"""The public timeline of the second run: every model call (time, kind, page, outcome, prompt and page fingerprints),
every lock (time and fingerprint) and the drand round that seeded the test half. Built from the private call log;
nothing private goes in. Times are recorded by the same machine that ran the build.

    python3 timeline.py        # writes runs/timeline.json
"""
import json
import pathlib

import lock

HERE = pathlib.Path(__file__).resolve().parent
KEEP = ("t", "run", "kind", "name", "outcome", "ms", "prompt_sha", "page_sha", "notional_usd")


def main():
    calls = []
    log = HERE / "local" / "calls.jsonl"
    for line in log.read_text().splitlines() if log.exists() else []:
        try:
            c = json.loads(line)
        except ValueError:
            continue
        if c.get("run") != "run2":
            continue
        rec = {k: c.get(k) for k in KEEP}
        rec["tool"] = "Claude Code" if "models" in c else "Codex"
        calls.append(rec)
    locks = [{"stage": s, "locked_at": v["locked_at"], "fingerprint": lock.fingerprint(s), "files": len(v["files"])}
             for s, v in lock.load()["stages"].items()]
    seed = json.loads((HERE / "runs" / "test-seed.json").read_text()) if (HERE / "runs" / "test-seed.json").exists() else None
    claude = [c for c in calls if c["tool"] == "Claude Code" and c["kind"] == "read" and c["outcome"] != "limit"]
    codex = [c for c in calls if c["tool"] == "Codex" and c["outcome"] != "limit"]
    out = {"note": "Second run only. Times are UTC, recorded by the same machine that ran the build.",
           "totals": {"claude_reads": len(claude), "claude_list_usd": round(sum(c["notional_usd"] or 0 for c in claude), 2),
                      "codex_calls": len(codex)},
           "locks": locks, "test_seed": seed, "calls": calls}
    (HERE / "runs" / "timeline.json").write_text(json.dumps(out, indent=1) + "\n")
    print(f"timeline: {len(calls)} calls, {len(locks)} locks; totals {out['totals']}")


if __name__ == "__main__":
    main()
