"""Apply either implementation to the pinned upstream source."""
from pathlib import Path
import sys

FUNCTIONS = r'''
def _edit(path: StrPath, encoding: Optional[str], key: str, line: Optional[str]) -> bool:
    found = needs_separator = False
    with rewrite(path, encoding=encoding) as (source, dest):
        for binding in with_warn_for_invalid_lines(parse_stream(source)):
            if binding.key == key:
                found = True
                if line is not None:
                    dest.write(line)
            else:
                text = binding.original.string
                dest.write(text)
                needs_separator = not text.endswith("\n")
        if not found and line is not None:
            if needs_separator:
                dest.write("\n")
            dest.write(line)
    return found


def _configuration(path, stream, verbose, interpolate, override, encoding):
    if path is None and stream is None:
        path = find_dotenv()
    return DotEnv(path, stream=stream, verbose=verbose, interpolate=interpolate,
                  override=override, encoding=encoding)


'''

ALTERNATIVE = r'''
class _Change:
    def __init__(self, key, replacement=None):
        self.key = key
        self.replacement = replacement
        self.matched = False

    def lines(self, bindings):
        suffix = ""
        for item in bindings:
            if item.key != self.key:
                original = item.original.string
                yield original
                suffix = "" if original.endswith("\n") else "\n"
                continue
            self.matched = True
            if self.replacement is not None:
                yield self.replacement
        if self.replacement is not None and not self.matched:
            yield suffix + self.replacement

    def apply(self, path, encoding):
        with rewrite(path, encoding) as (reader, writer):
            entries = with_warn_for_invalid_lines(parse_stream(reader))
            writer.writelines(self.lines(entries))
        return self.matched


def _read(path, stream, *, install=False, **options):
    if stream is None and path is None:
        path = find_dotenv()
    config = DotEnv(path, stream, **options)
    if install:
        return config.set_as_environment_variables()
    return config.dict()


'''


def transform(source, alternate=False):
    def replace(start, end, body):
        nonlocal source
        first = source.index(start)
        last = source.index(end, first)
        source = source[:first] + body + source[last:]

    helper = ALTERNATIVE if alternate else FUNCTIONS
    source = source.replace("def set_key(", helper.lstrip() + "def set_key(", 1)
    replace("    with rewrite(dotenv_path", "    return True, key_to_set",
            "    _Change(key_to_set, line_out).apply(dotenv_path, encoding)\n\n"
            if alternate else "    _edit(dotenv_path, encoding, key_to_set, line_out)\n\n")
    replace("    removed = False", "    if not removed:",
            "    removed = _Change(key_to_unset).apply(dotenv_path, encoding)\n\n"
            if alternate else "    removed = _edit(dotenv_path, encoding, key_to_unset, None)\n\n")
    discovery = "    if dotenv_path is None and stream is None:"
    for install in (True, False):
        override = "override" if install else "True"
        if alternate:
            body = (f"    return _read(dotenv_path, stream, install={install}, verbose=verbose,\n"
                    f"                 interpolate=interpolate, override={override}, encoding=encoding)\n")
        else:
            method = "set_as_environment_variables" if install else "dict"
            body = (f"    config = _configuration(dotenv_path, stream, verbose, interpolate, {override}, encoding)\n"
                    f"    return config.{method}()\n")
        if install:
            replace(discovery, "def dotenv_values(", body + "\n\n")
        else:
            source = source[:source.index(discovery)] + body
    return source


if __name__ == "__main__":
    target = Path(sys.argv[1])
    target.write_text(transform(target.read_text(), "--alternative" in sys.argv))
