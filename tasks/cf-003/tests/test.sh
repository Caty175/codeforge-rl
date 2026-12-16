#!/bin/sh
set -eu
cd /app
mkdir -p /logs/verifier
# A missing or unparsable submission would otherwise break pytest collection.
python - <<'PY' || status=$?
from pathlib import Path
import ast

source = Path("src/dotenv/main.py")
try:
    tree = ast.parse(source.read_bytes())
    compile(tree, str(source), "exec")
except (FileNotFoundError, SyntaxError, ValueError):
    raise SystemExit(42)
if not tree.body:
    raise SystemExit(42)
PY
case "${status:-0}" in
    42) echo 0 > /logs/verifier/reward.txt; exit 0 ;;
    0) ;;
    *) exit "$status" ;;
esac
status=0
python -m pytest -p no:cacheprovider -q tests /tests/check.py || status=$?
case "$status" in
    0) reward=1 ;;
    1) reward=0 ;;
    *) exit "$status" ;;
esac
echo "$reward" > /logs/verifier/reward.txt
