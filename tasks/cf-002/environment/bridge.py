"""Public Flask test client. No assertions, expected values or rewards."""
from datetime import datetime, timedelta
import json
import secrets
import sys
import types

from app import create_app, db
from config import Config


class Sandbox(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SECRET_KEY = secrets.token_hex(32)
    ELASTICSEARCH_URL = None


app = create_app(Sandbox)
client = app.test_client()
auth = secrets.token_hex(16)
with app.app_context():
    db.create_all()
    raw = db.engine.raw_connection()
    conn = raw.driver_connection


def reset(count, distribution):
    conn.execute("DELETE FROM user")
    epoch = datetime(2020, 1, 1)
    records = []
    for i in range(1, count + 1):
        key = {"ties": 0, "unique": i, "mixed": i * 17 % 7}[distribution]
        ts = (epoch + timedelta(seconds=key)).isoformat(" ", timespec="microseconds")
        prefix = "aAb"[i % 3] if distribution == "mixed" else "a"
        records.append((i, prefix + str(i), f"{i}@example.invalid", ts))
    conn.executemany("INSERT INTO user(id,username,email,last_seen) VALUES(?,?,?,?)", records)
    conn.execute("UPDATE user SET token=?,token_expiration='2099-01-01 00:00:00' WHERE id=1",
                 (auth,))
    conn.commit()


def invoke(data):
    if "reset" in data:
        reset(*data["reset"])
    if data.get("boundary") == "asc":
        conn.execute("DELETE FROM user WHERE id BETWEEN 2 AND 14999")
        conn.commit()
    if data.get("boundary") == "desc":
        conn.execute("DELETE FROM user WHERE id > 5001")
        conn.commit()
    if "delete" in data:
        conn.execute("DELETE FROM user WHERE id=?", (data["delete"],))
        conn.commit()
    if data.get("rotate"):
        app.secret_key = secrets.token_hex(32)
    headers = {"Authorization": "Bearer " + auth} if data.get("auth", True) else {}
    stats = dict(steps=0, rows=0, forbidden=False)

    interval = 1 if isinstance(data["query"], dict) and data["query"].get("limit") == 1 else 100

    def progress():
        stats["steps"] += interval
        return stats["steps"] > 500000

    def capture(cursor, row):
        stats["rows"] += 1
        return row

    def trace(sql):
        import re
        if re.search(r"\b(offset|count)\b", sql, re.I):
            stats["forbidden"] = True

    conn.execute("PRAGMA query_only=ON")
    conn.row_factory = capture
    conn.set_progress_handler(progress, interval)
    conn.set_trace_callback(trace)
    try:
        response = client.get("/api/users", query_string=data["query"], headers=headers)
        return [response.status_code, response.get_json(), stats]
    finally:
        conn.set_progress_handler(None, 0)
        conn.set_trace_callback(None)
        conn.row_factory = None
        conn.execute("PRAGMA query_only=OFF")


print('"ready"')
source = json.loads(input())
if source is not None:
    module = sys.modules["app.api.cursor"] = types.ModuleType("app.api.cursor")
    exec(compile(source, "cursor.py", "exec"), vars(module))
for line in sys.stdin:
    try:
        print(json.dumps(invoke(json.loads(line))))
    except Exception as exc:
        print(json.dumps(["exception", type(exc).__name__, {}]))
