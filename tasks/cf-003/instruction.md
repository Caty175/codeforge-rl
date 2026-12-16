# Modernize python-dotenv's configuration module

Work in the python-dotenv 1.0.1 checkout at /app. Change only
src/dotenv/main.py. The upstream suite already passes. Run it with
python -m pytest -q tests.

Two maintenance problems make fixes easy to apply inconsistently.

* set_key and unset_key each manage a rewrite transaction, parse bindings,
  match keys and copy unchanged text. Share this traversal and key decision.
  Both entry points should delegate the stream work. Keep quote formatting,
  missing-file behavior and operation-specific results intact.
* load_dotenv and dotenv_values repeat file discovery and DotEnv construction.
  Share that policy while retaining their different override and side-effect rules.

Keep the existing rewrite, parse_stream, with_warn_for_invalid_lines, find_dotenv
and DotEnv boundaries. Use one direct call site per boundary shared by each
pair, outside the four public functions. The separate read-only parser in
DotEnv.parse and the lookup in get_key can remain. Use one shared key comparison
for edits. Keep stream iteration and writes out of set_key and unset_key.
No helper names or signatures are prescribed.

Preserve existing public signatures, positional and keyword calls, return types,
warnings, encoding, exceptions and file contents. Pay particular attention to
duplicate keys, malformed and multiline entries, missing final newlines, rollback
on failure, and interpolation precedence. Do not close caller-owned streams.
Use the standard library and existing package code. Leave tests and dependencies
unchanged.
