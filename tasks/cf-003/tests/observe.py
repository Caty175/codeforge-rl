"""Public adapter for dotenv operations."""
import io
import json
import os
from pathlib import Path
import sys
import types
from unittest.mock import patch
import dotenv.main as original

source, (key, value, other) = json.load(sys.stdin)
module = original
if source is not None:
    module = types.ModuleType("dotenv.submission")
    module.__file__ = "/tmp/submission.py"
    module.__package__ = "dotenv"
    sys.modules[module.__name__] = module
    exec(source, vars(module))
path = Path("/tmp/data")
rows = []
for text in [key+"=1\n"+key+"=2", other+"=3", "# comment\n"+key+"=4\n"]:
    path.write_text(text)
    for op, args in [("set_key", (key,value)), ("unset_key", (key,))]:
        rows.append([getattr(module, op)(path,*args), path.read_text()])


class Stream(io.StringIO):
    def __bool__(self):
        return False


for operation in (module.dotenv_values, module.load_dotenv):
    with patch.dict(os.environ, {key:other}, clear=True), patch.object(module,"find_dotenv",return_value=str(path)) as find:
        data = key+"="+value+"\n"+other+"=$"+"{"+key+"}\n"
        result = operation(stream=Stream(data))
        rows.append([result,dict(os.environ),find.call_count])
path.write_text(key+"=1\n"+other+"=2")
parse = module.parse_stream


def interrupted(stream):
    yield next(parse(stream))
    raise OSError("read")


with patch.object(module,"parse_stream",interrupted):
    try:
        module.set_key(path,key,value)
    except OSError:
        rows.append(path.read_text())
print(json.dumps(rows))
