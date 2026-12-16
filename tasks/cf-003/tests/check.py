"""Compare with the pristine module and measure the two targeted duplications."""
import ast
import importlib.util
import inspect
import io
import os
from pathlib import Path
import random
from unittest.mock import patch

import pytest
import dotenv.main as candidate


spec = importlib.util.spec_from_file_location("dotenv._baseline", "/opt/original.py")
baseline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(baseline)
EDIT = ("set_key", "unset_key")
LOAD = ("load_dotenv", "dotenv_values")


def test_interfaces():
    for name in (*EDIT, *LOAD, "get_key", "find_dotenv", "DotEnv", "resolve_variables"):
        assert inspect.signature(getattr(candidate, name)) == inspect.signature(getattr(baseline, name))


def test_shared_boundaries():
    tree = ast.parse(Path(candidate.__file__).read_text())
    functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    for name in EDIT + LOAD:
        for n in functions[name].body:
            if name in EDIT:
                assert not any(isinstance(x, (ast.For, ast.While, ast.With)) for x in ast.walk(n))
                assert not any(isinstance(x, ast.Attribute) and x.attr in ("write", "writelines")
                               for x in ast.walk(n))
    # Exclude the two existing independent consumers from the edit/load counts.
    ignored = {id(n) for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)
               and f.name in ("parse", "get_key") for n in ast.walk(f)}
    nodes = [n for n in ast.walk(tree) if id(n) not in ignored]
    for boundary in ("rewrite", "parse_stream", "with_warn_for_invalid_lines", "find_dotenv", "DotEnv"):
        sites = [n for n in nodes if isinstance(n, ast.Call)
                 and isinstance(n.func, ast.Name) and n.func.id == boundary]
        assert len(sites) == 1, (boundary, [s.lineno for s in sites])
        for name in EDIT + LOAD:
            assert sites[0] not in ast.walk(functions[name]), (name, boundary)
    comparisons = [n for n in nodes if isinstance(n, ast.Compare)
                   and any(isinstance(a, ast.Attribute) and a.attr == "key" for a in ast.walk(n))]
    assert len(comparisons) <= 1, "repeated binding key comparison"


@pytest.mark.parametrize("operation", EDIT)
def test_single_transaction(operation, tmp_path):
    path = tmp_path / "data"
    path.write_text("X=1\nX=2\n")
    args = (path, "X", "3") if operation == "set_key" else (path, "X")
    with (patch.object(candidate, "rewrite", wraps=candidate.rewrite) as transaction,
          patch.object(candidate, "parse_stream", wraps=candidate.parse_stream) as parse,
          patch.object(candidate, "with_warn_for_invalid_lines",
                       wraps=candidate.with_warn_for_invalid_lines) as warn):
        getattr(candidate, operation)(*args)
        for boundary in (transaction, parse, warn):
            boundary.assert_called_once()


@pytest.mark.parametrize("operation", EDIT)
def test_rollback(operation, tmp_path):
    path = tmp_path / "data"
    original = b"X=1\nY=2\n"
    path.write_bytes(original)
    parse = candidate.parse_stream
    error = OSError("interrupted read")

    def interrupted(stream):
        yield next(parse(stream))
        raise error

    args = (path, "X", "3") if operation == "set_key" else (path, "X")
    with patch.object(candidate, "parse_stream", interrupted), pytest.raises(OSError) as caught:
        getattr(candidate, operation)(*args)
    assert caught.value is error
    assert path.read_bytes() == original


def test_edit_equivalence(tmp_path):
    path = tmp_path / "settings"
    rng = random.Random(303)
    rows = ["X=1", "export X=2", "# preserved", "Y", "Y='a\nb'", "broken ! line", "", "Z=café"]

    def outcome(module):
        path.unlink(missing_ok=True)
        if text is not None:
            path.write_bytes(text.encode("latin-1"))
        with patch.object(module.logger, "warning") as warning:
            try:
                result = getattr(module, op)(path, *args, encoding="latin-1")
            except Exception as exc:
                result = type(exc), str(exc)
            return result, path.read_bytes() if path.exists() else None, warning.call_args_list

    samples = [None, "", "X=1\nX=2", "Y=1", "X=1\nbroken ! line\n", "X='x\ny'\nZ=café"]
    samples.extend("\n".join(rng.choices(rows, k=rng.randrange(1, 12))) for _ in range(24))
    for text in samples:
        for op, args in [("unset_key", ("X",)), ("set_key", ("X", "l'été", "auto", True)),
                         ("set_key", ("X", "abc", "never")), ("set_key", ("X", "v", "bad"))]:
            assert outcome(candidate) == outcome(baseline), (text, op, args)


@pytest.mark.parametrize("operation", LOAD)
@pytest.mark.parametrize("source", ["auto", "stream", "path", "missing", "empty"])
def test_read_equivalence(operation, source, tmp_path):
    path = tmp_path / "data"
    path.write_text("A=file\nB=\u0024{A}\nK\n")
    initial = {"A": "outside"}

    class Stream(io.StringIO):
        def __bool__(self):
            return False

    def outcome(module):
        stream = Stream("A=stream\nB=\u0024{A}\nC=\u0024{M:-default}\n")
        location = {"path": path, "missing": tmp_path / "absent", "empty": ""}.get(source)
        with (patch.dict(os.environ, initial, clear=True),
              patch.object(module, "find_dotenv", return_value=str(path)) as discover,
              patch.object(module, "DotEnv", wraps=module.DotEnv) as factory):
            result = getattr(module, operation)(location, None if source == "auto" else stream,
                                                interpolate=expand, **kwargs)
            factory.assert_called_once()
            return (type(result), list(result.items()) if isinstance(result, dict) else result,
                    dict(os.environ), discover.call_args_list, stream.closed, stream.tell())

    for expand in (True, False):
        for kwargs in ([{}, {"override": True}] if operation == "load_dotenv" else [{}]):
            assert outcome(candidate) == outcome(baseline)
