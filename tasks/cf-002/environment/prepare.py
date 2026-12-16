"""Apply the public exercise scaffold to the pinned upstream checkout."""
from pathlib import Path

# Never use the demo application's public fallback signing key.
config = Path("config.py")
original = config.read_text()
fallback = "'you-will-never-guess'"
assert original.count(fallback) == 1
config.write_text(original.replace(fallback, "os.urandom(32)"))

route = Path("app/api/users.py")
source = route.read_text()
anchor = "def get_users():\n"
assert source.count(anchor) == 1
route.write_text(source.replace(anchor, anchor + """    if {"mode", "limit", "initial", "cursor", "order"} & request.args.keys():
        from app.api.cursor import cursor_page
        return cursor_page()
"""))
with Path("app/models.py").open("a") as models:
    models.write("""
sa.Index("directory", sa.func.coalesce(User.last_seen, ""), User.id)
sa.Index("initial_directory", sa.func.substr(User.username, 1, 1),
         sa.func.coalesce(User.last_seen, ""), User.id)
""")
