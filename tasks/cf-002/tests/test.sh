#!/bin/sh
# Harbor compatibility for trusted oracle QA only.
set -eu
[ "$(ls /sys/class/net)" = lo ] || exit 2
mkdir -p /logs/verifier
cd /app
python tests.py
python /tests/check.py --installed
