#!/bin/sh
set -eu
[ "$(ls /sys/class/net)" = lo ] || exit 2
cat /solution/cursor.py > /app/app/api/cursor.py
