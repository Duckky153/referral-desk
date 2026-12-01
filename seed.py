"""The test half's seed: the fingerprint of the `fix` lock stage and the randomness of the first public drand
round published at least 10 minutes after that lock, so the test referrals could not be known before the change was
fixed. Anyone can check both: the fingerprint from lock.json, the round from drand's public API.

    python3 seed.py            # waits for the round if needed, then writes runs/test-seed.json
    python3 seed.py --check    # re-fetches the recorded round and checks the randomness and the fingerprint
"""
import datetime as dt
import json
import math
import pathlib
import sys
import time
import urllib.request

import lock

HERE = pathlib.Path(__file__).resolve().parent
API = "https://api.drand.sh"
UA = {"User-Agent": "research-prototype/0.1"}


def get(path):
    with urllib.request.urlopen(urllib.request.Request(API + path, headers=UA), timeout=30) as r:
        return json.loads(r.read())


def target_round():
    info = get("/info")
    locked = dt.datetime.strptime(lock.load()["stages"]["fix"]["locked_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    t = locked.timestamp() + 600
    rnd = math.ceil((t - info["genesis_time"]) / info["period"]) + 1
    return rnd, info


def main():
    rnd, info = target_round()
    publish_at = info["genesis_time"] + (rnd - 1) * info["period"]
    wait = publish_at - time.time() + 5
    if wait > 0:
        print(f"waiting {int(wait)} s for drand round {rnd}")
        time.sleep(wait)
    beacon = get(f"/public/{rnd}")
    out = {"fp": lock.fingerprint("fix"), "fix_locked_at": lock.load()["stages"]["fix"]["locked_at"],
           "drand_chain": info.get("hash"), "drand_round": rnd, "drand_randomness": beacon["randomness"],
           "drand_round_time": dt.datetime.fromtimestamp(publish_at, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "rule": "the first round published at least 10 minutes after the fix lock"}
    (HERE / "runs" / "test-seed.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


def check():
    s = json.loads((HERE / "runs" / "test-seed.json").read_text())
    rnd, _ = target_round()
    ok = s["fp"] == lock.fingerprint("fix") and s["drand_round"] == rnd and get(f"/public/{rnd}")["randomness"] == s["drand_randomness"]
    print("seed check:", "the test seed matches the fix lock and the drand round" if ok else "MISMATCH")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(check() if "--check" in sys.argv else main())
