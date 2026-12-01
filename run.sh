#!/bin/sh
# Serves the page from the saved files at http://127.0.0.1:5181/ (or the port given: ./run.sh 5190). Nothing runs a model.
PORT="${1:-5181}"
cd "$(dirname "$0")/site" && exec python3 -m http.server "$PORT" --bind 127.0.0.1
