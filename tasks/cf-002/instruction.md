# Add keyset pagination to Microblog

Implement cursor pagination in /app/app/api/cursor.py in Miguel Grinberg's
Microblog. Submit that file only. The existing authenticated GET /api/users
route calls cursor_page() when mode=cursor or a limit, cursor, initial or
order parameter is supplied. Legacy page/per_page requests stay unchanged.
Use the installed dependencies. Run python tests.py from /app for upstream tests.

Return HTTP 200 JSON {"items": [...], "next_cursor": string or null}.
Each item has exactly id and username. Sort by SQLite coalesce(last_seen,'')
then id, both ascending by default or both descending for order=desc.
last_seen uses SQLAlchemy's SQLite timestamp format. An optional initial is
one ASCII letter matching substr(username,1,1) case sensitively. Return at
most limit items (default 20, decimal digits only, 1..100). Return null
exactly when no further records remain, including an empty result.

The opaque nonempty URL-safe string cursor must be signed with the Flask
SECRET_KEY, bind the filter and direction and allow limit changes. Resume
strictly after the last returned ordering pair even after deletion. No
server-side pagination state. Return Microblog bad_request (JSON 400) for
malformed or modified tokens, mismatches, invalid limit/order/initial, repeated
parameters, mixed page/per_page, unknown keys or mode other than cursor.
Valid order values are asc and desc. Preserve token authentication.

Use read-only, parameterized SQLite keyset queries without OFFSET or COUNT.
Fetch at most limit+1 user rows in total excluding authentication. On a
20,000-row dataset (including all equal timestamps), a deep limit=1 request
must use under 5,000 SQLite VM instructions including authentication.
Indexes on (coalesce(last_seen,''),id) and
(substr(username,1,1),coalesce(last_seen,''),id) are supplied. No schema changes.
