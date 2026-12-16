"""Cursor mode for the authenticated Microblog user directory."""

import re

import sqlalchemy as sa
from flask import current_app, request
from itsdangerous import BadData, URLSafeSerializer

from app import db
from app.api.errors import bad_request


_ALLOWED = {'mode', 'limit', 'cursor', 'initial', 'order'}
_SEEN = "coalesce(last_seen,'')"


def _read_cursor(serializer, token, initial, order):
    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,512}', token):
        raise ValueError
    payload = serializer.loads(token)
    if not isinstance(payload, list) or len(payload) != 4:
        raise ValueError
    saved_initial, saved_order, seen, user_id = payload
    if saved_initial != initial or saved_order != order:
        raise ValueError
    if not isinstance(seen, str) or type(user_id) is not int:
        raise ValueError
    if not -(2**63) <= user_id < 2**63:
        raise ValueError
    # Reject noncanonical encodings, including changes to unused base64 bits.
    if serializer.dumps(payload) != token:
        raise ValueError
    return seen, user_id


def _fetch_rows(initial, order, position, size):
    direction, comparison = ('ASC', '>') if order == 'asc' else ('DESC', '<')
    conditions = []
    params = {}
    if initial is not None:
        conditions.append('substr(username,1,1) = :initial')
        params['initial'] = initial

    def fetch(extra, remaining):
        predicates = conditions + extra
        where = ' WHERE ' + ' AND '.join(predicates) if predicates else ''
        statement = sa.text(
            f'SELECT id, username, {_SEEN} AS seen FROM user{where} '
            f'ORDER BY {_SEEN} {direction}, id {direction} LIMIT :size'
        )
        return db.session.execute(statement, {**params, 'size': remaining}).all()

    if position is None:
        return fetch([], size)

    # Separate seeks let SQLite use the id range within a timestamp tie,
    # even when every user has the same timestamp.
    params['seen'], params['user_id'] = position
    rows = fetch([f'{_SEEN} = :seen', f'id {comparison} :user_id'], size)
    if len(rows) < size:
        rows.extend(fetch([f'{_SEEN} {comparison} :seen'], size - len(rows)))
    return rows


def cursor_page():
    args = request.args
    if any(key not in _ALLOWED or len(values) != 1
           for key, values in args.lists()):
        return bad_request('Unknown or repeated pagination parameter')
    if args.get('mode', 'cursor') != 'cursor':
        return bad_request('Invalid pagination mode')

    order = args.get('order', 'asc')
    if order not in ('asc', 'desc'):
        return bad_request('Invalid order')
    initial = args.get('initial')
    if initial is not None and not re.fullmatch(r'[A-Za-z]', initial):
        return bad_request('Invalid initial')

    raw_limit = args.get('limit', '20')
    if not re.fullmatch(r'0*(?:[1-9][0-9]?|100)', raw_limit):
        return bad_request('Invalid limit')
    limit = int(raw_limit.lstrip('0'))

    serializer = URLSafeSerializer(current_app.config['SECRET_KEY'],
                                   salt='microblog.users.cursor.v1')
    position = None
    if 'cursor' in args:
        try:
            position = _read_cursor(serializer, args['cursor'], initial, order)
        except (BadData, ValueError):
            return bad_request('Invalid cursor')

    rows = _fetch_rows(initial, order, position, limit + 1)
    next_cursor = None
    if len(rows) > limit:
        last = rows[limit - 1]
        next_cursor = serializer.dumps([initial, order, last.seen, last.id])

    return {
        'items': [{'id': row.id, 'username': row.username}
                  for row in rows[:limit]],
        'next_cursor': next_cursor,
    }
