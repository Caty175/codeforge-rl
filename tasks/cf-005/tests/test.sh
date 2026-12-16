#!/bin/sh
# Trusted installed-image smoke checks only. Use the host scorer for submissions.
set -eu
mkdir -p /logs/verifier
cd /app
python -m unittest discover -s tests -t .
python /tests/check.py
