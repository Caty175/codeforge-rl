#!/bin/sh
# Trusted installed-image QA only.
set -eu
cd /app
mkdir -p /logs/verifier
python -m pytest -p no:cacheprovider -q --junitxml=/logs/verifier/results.xml networkx/algorithms/shortest_paths/tests
python /tests/check.py
cat /logs/verifier/results.json
