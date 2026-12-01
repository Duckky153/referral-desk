#!/bin/sh
# Every test, on saved files only: no model, no network. Exits non-zero if any test or lock fails.
cd "$(dirname "$0")" || exit 1
out=$(python3 -m unittest discover -s tests 2>&1)
status=$?
if [ $status -ne 0 ]; then printf "%s\n" "$out" | tail -40; exit $status; fi
printf "%s\n" "$out" | grep -E "^(Ran |OK)"
python3 -c "import lock, sys; sys.exit(lock.check())"
