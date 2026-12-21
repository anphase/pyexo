"""The Nzira spec in nzira/ binds tasks to real functions in exo/.

`nzira drift nzira --repo .` checks the same thing with the Nzira CLI; this test keeps the
bindings honest in the normal test run, without Node or the CLI.
"""

import importlib
import inspect
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SPEC_DIR = ROOT / "nzira"
TASK = re.compile(r"^task\s+([\w.]+)\(([^)]*)\)")
PY_HANDLER = re.compile(r"^\s+handler:\s*py\(\"([\w.]+)\"\)", re.M)


def bindings(text: str) -> list[tuple[str, int, str]]:
    """(task, number of task parameters, handler id) for each py() task in the text."""
    found = []
    for block in re.split(r"\n(?=\S)", text):  # one top-level declaration per block
        task, handler = TASK.match(block), PY_HANDLER.search(block)
        if task and handler:
            count = sum(1 for p in task.group(2).split(",") if p.strip())
            found.append((task.group(1), count, handler.group(1)))
    return found


SPEC = "\n".join(p.read_text() for p in sorted(SPEC_DIR.glob("*.nzr")))
BINDINGS = bindings(SPEC)


def test_bindings_reads_tasks_and_their_parameters():
    text = 'task a(x: Int, y: String) -> Done:\n  handler: py("exo.m.f")\n'
    text += 'task b() -> Done:\n  handler: py("exo.m.g")\n'
    text += 'task c(x: Int) -> Done:\n  handler: agent("writer")\n'
    text += 'task d(x: Int) -> Done:\n  reads: ".env"\n\n  handler: py("exo.m.h")\n'
    text += 'fn e(x: Int) -> Bool:\n  return true\n  # handler: py("exo.m.i")\n'
    text += 'task f.g(x: Int) -> Done:\n  handler: py("exo.m.j")\n'
    found = [("a", 2, "exo.m.f"), ("b", 0, "exo.m.g"), ("d", 1, "exo.m.h"), ("f.g", 1, "exo.m.j")]
    assert bindings(text) == found


def test_the_spec_binds_python_tasks():
    assert len(BINDINGS) >= 7


def test_nzira_json_maps_each_handler_prefix_to_a_directory():
    handlers = json.loads((ROOT / "nzira.json").read_text())["handlers"]
    for _, _, handler in BINDINGS:
        assert (ROOT / handlers[handler.split(".")[0]]).is_dir(), handler


def problem(task: str, count: int, handler: str) -> str | None:
    """Why a binding is wrong, or None when the handler is a function taking the task inputs."""
    module_name, _, name = handler.rpartition(".")
    function = getattr(importlib.import_module(module_name), name, None)
    if not inspect.isfunction(function):
        return f"task {task}: {handler} is not a module-level function"
    params = len(inspect.signature(function).parameters)
    if params != count:
        return f"task {task} takes {count}, {handler} takes {params}"
    return None


def test_problem_names_a_missing_function_and_a_wrong_parameter_count():
    assert problem("t", 2, "exo.session.make_policy") is None
    assert "not a module-level function" in str(problem("t", 0, "exo.session.DEFAULT_RETRIES"))
    assert "not a module-level function" in str(problem("t", 0, "exo.session.missing"))
    wrong = problem("t", 1, "exo.session.make_policy")
    assert wrong == "task t takes 1, exo.session.make_policy takes 2"
    assert problem("t", 3, "exo.session.make_policy") is not None


@pytest.mark.parametrize(("task", "count", "handler"), BINDINGS, ids=[b[0] for b in BINDINGS])
def test_each_handler_is_a_module_function_taking_the_task_inputs(task, count, handler):
    assert problem(task, count, handler) is None
