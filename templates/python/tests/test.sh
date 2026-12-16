#!/bin/sh
set -eu
mkdir -p /logs/verifier
if PYTHONPATH=/app python /tests/check.py; then
    echo 1 > /logs/verifier/reward.txt
else
    status=$?
    [ "$status" = 1 ] || exit "$status"
    echo 0 > /logs/verifier/reward.txt
fi
