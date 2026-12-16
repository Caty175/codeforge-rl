from flask import current_app, request
from itsdangerous import BadData, URLSafeSerializer
from sqlalchemy import text

from app import db
from app.api.errors import bad_request


def cursor_page():
    args = request.args
    allowed = {"mode", "initial", "limit", "order", "cursor"}
    if (args.keys() - allowed or args.get("mode", "cursor") != "cursor"
            or any(len(args.getlist(k)) != 1 for k in args)):
        return bad_request("invalid parameters")
    raw = args.get("limit", "20")
    digits = raw.lstrip("0")
    if not raw.isascii() or not raw.isdecimal() or not 1 <= len(digits) <= 3:
        return bad_request("invalid limit")
    limit = int(digits)
    if limit > 100:
        return bad_request("invalid limit")
    initial = args.get("initial")
    order = args.get("order", "asc")
    if initial is not None and not (len(initial) == 1 and initial.isascii() and initial.isalpha()):
        return bad_request("invalid initial")
    if order not in ("asc", "desc"):
        return bad_request("invalid order")
    signer = URLSafeSerializer(current_app.secret_key, salt="microblog.users.v1")
    params = {}
    filters = []
    if initial is not None:
        filters.append("substr(username,1,1) = :initial")
        params["initial"] = initial

    stamp = "coalesce(last_seen,'')"
    direction, op = ("ASC", ">") if order == "asc" else ("DESC", "<")
    rows = []

    def fetch(predicate, tied=False):
        where = " AND ".join(filters + [predicate])
        # SQLite sorts the entire tie range if the constant expression is repeated.
        ordering = f"id {direction}" if tied else f"{stamp} {direction}, id {direction}"
        sql = text(f"SELECT id, username, {stamp} AS ts FROM user WHERE {where} "
                   f"ORDER BY {ordering} LIMIT :amount")
        amount = limit + 1 - len(rows)
        rows.extend(db.session.execute(sql, dict(params, amount=amount)))

    if "cursor" in args:
        token = args["cursor"]
        try:
            payload = signer.loads(token)
            ts, uid, group, sort = payload
            if signer.dumps(payload) != token or (group, sort) != (initial, order):
                raise ValueError
        except (BadData, ValueError, TypeError):
            return bad_request("invalid cursor")
        params.update(ts=ts, uid=uid)
        # Seek directly into the equal-timestamp range before advancing.
        fetch(f"{stamp} = :ts AND id {op} :uid", tied=True)
        if len(rows) <= limit:
            fetch(f"{stamp} {op} :ts")
    else:
        fetch("1")

    token = None
    if len(rows) > limit:
        last = rows[limit - 1]
        token = signer.dumps([last.ts, last.id, initial, order])
    return {"items": [{"id": r.id, "username": r.username} for r in rows[:limit]],
            "next_cursor": token}
