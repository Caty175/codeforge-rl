"""Independent implementation using a fixed signature and SQLAlchemy Core."""
import base64
import hashlib
import hmac
import json
import operator
import re

from flask import current_app, request
import sqlalchemy as sa

from app import db
from app.api.errors import bad_request
from app.models import User


def pack(values):
    body = json.dumps(values, separators=(",", ":")).encode()
    key = current_app.secret_key
    if isinstance(key, str):
        key = key.encode()
    signature = hmac.digest(key, b"directory-v2:" + body, hashlib.sha256)
    return base64.urlsafe_b64encode(signature + body).decode().rstrip("=")


def cursor_page():
    params = request.args.to_dict()
    if len(params) != len(list(request.args.items(multi=True))):
        return bad_request("duplicate")
    initial = params.pop("initial", None)
    direction = params.pop("order", "asc")
    count = params.pop("limit", "20")
    token = params.pop("cursor", None)
    if (params.pop("mode", "cursor") != "cursor" or params
            or direction not in ("asc", "desc")
            or initial is not None and not re.fullmatch("[a-zA-Z]", initial)
            or not re.fullmatch("0*([1-9][0-9]?|100)", count)):
        return bad_request("invalid query")
    count = int(count.lstrip("0"))
    sort, after = (sa.asc, operator.gt) if direction == "asc" else (
        sa.desc, operator.lt)
    stamp = sa.literal_column("coalesce(last_seen,'')")
    stmt = sa.select(User.id, User.username, stamp)
    if initial:
        stmt = stmt.where(sa.literal_column("substr(username,1,1)") == initial)

    rows = []
    if token is not None:
        try:
            raw = base64.urlsafe_b64decode(token + "===")
            fields = json.loads(raw[32:])
            uid, ts, saved_order, saved_initial = fields
            if (not hmac.compare_digest(pack(fields), token)
                    or (saved_order, saved_initial) != (direction, initial)):
                raise ValueError
        except (ValueError, TypeError, RecursionError):
            return bad_request("invalid cursor")
        tied = stmt.where(stamp == ts, after(User.id, uid)).order_by(sort(User.id))
        rows = list(db.session.execute(tied.suffix_with(f"LIMIT {count + 1}")))
        stmt = stmt.where(after(stamp, ts))
    remaining = count + 1 - len(rows)
    if remaining:
        # SQLite SQLAlchemy limit() adds OFFSET 0. Use a validated numeric suffix.
        query = stmt.order_by(sort(stamp), sort(User.id)).suffix_with(f"LIMIT {remaining}")
        rows.extend(db.session.execute(query))
    more = len(rows) > count
    if more:
        rows.pop()
    return dict(items=[dict(id=i, username=name) for i, name, _ in rows],
                next_cursor=pack([rows[-1][0], rows[-1][2], direction, initial]) if more else None)
