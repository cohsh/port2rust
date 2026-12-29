"""Drive a trusted project's frontend and connector without installing products."""

from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from copy import deepcopy
from hashlib import sha256
import re

from ._validation import relative_path
from .evidence import _actions, _assess, _inspect, _report, _result
from .planning import _index, plan
from .workflow import _reproduced


def _outputs(products):
    if not isinstance(products, Mapping):
        raise ValueError("The connector must return a mapping of paths to bytes")
    result = {}
    for path, content in products.items():
        if not isinstance(content, bytes):
            raise ValueError("Expected final output bytes")
        result[relative_path(path)] = sha256(content).hexdigest()
    return result


@contextmanager
def _execution(adapter, groups, changed, workers):
    if type(workers) is not int or workers < 1:
        raise ValueError("Expected a positive worker count")
    # The full graph has already passed ownership and cycle checks. Comparing
    # its normalized inputs also checks all prerequisites without rehashing.
    expected = groups
    if changed is None:
        expected = {name: {k: v for k, v in item.items() if k != "keys"}
                    for name, item in groups.items()}

    def check_snapshot():
        current = adapter.snapshot()
        actual = _index(current) if changed is None else plan(current, changed=changed)["groups"]
        if actual != expected:
            raise ValueError("Project changed relative to the selected plan")

    check_snapshot()
    with ThreadPoolExecutor(max_workers=workers) if workers > 1 else nullcontext() as pool:
        yield pool.map if pool else map
    check_snapshot()


def _generate(names, groups, adapter, dispatch, workers):
    """Limit live intermediate sets and collect in request order, even in a pool."""
    def translate(task):
        name, product = task
        request = product["request"]
        value = adapter.translate(name, dict(product))
        if value is None:
            raise ValueError(f"Missing frontend result for {name}/{request}")
        return name, request, value

    def connect(name):
        group = groups[name]
        recipe = deepcopy(group["generation"])
        units = raw[name]
        completed = list(units)
        outputs = _outputs(adapter.connect(name, recipe, units))
        return name, dict(key=group["keys"]["generation"], completed=completed, outputs=outputs,
                          success=True, written=False)

    for start in range(0, len(names), workers):
        batch = names[start:start + workers]
        raw = {name: {} for name in batch}
        tasks = ((name, p) for name in batch for p in groups[name]["generation"]["products"]
                 if "request" in p)
        for name, request, value in dispatch(translate, tasks):
            raw[name][request] = value
        yield from dispatch(connect, batch)


def _validate_outputs(groups, names):
    for name in names:
        if any(not re.fullmatch("[0-9a-f]{64}", h) for h in groups[name]["outputs"].values()):
            raise ValueError("Regeneration requires SHA-256 output identities")


def regenerate(project, adapter, *, changed=None, workers=1):
    """Run selected generated groups. Pass the returned evidence to assess()."""
    schedule = plan(project, changed=changed)
    groups = schedule["groups"]
    selected = {name for name, item in groups.items() if item["generation"]}
    if not selected:
        return {}
    _validate_outputs(groups, selected)
    records = {}
    with _execution(adapter, groups, changed, workers) as dispatch:
        for wave in schedule["waves"]:
            names = [name for name in wave if name in selected]
            for name, record in _generate(names, groups, adapter, dispatch, workers):
                records[name] = dict(generation=record)
    return records


def advance(project, evidence, adapter, *, workers=1):
    """Run missing stages in dependency order, retaining current results and failures."""
    schedule = plan(project)
    groups = schedule["groups"]
    local = _inspect(groups, evidence)
    records = {name: deepcopy(dict(row)) for name, row in evidence.items()}
    actions = {name: _actions(row, records.get(name, {})) for name, row in local.items()}
    _validate_outputs(groups, (name for name, steps in actions.items() if "generate" in steps))
    results, executed = {}, {}

    def verify(name):
        stage = actions[name][-1]
        run = adapter.verify(name, deepcopy(groups[name]), reuse_observation=stage == "recompare")
        return name, deepcopy(run)

    def collect(name, stage, key, record):
        executed.setdefault(name, []).append(stage)
        records.setdefault(name, {})[key] = record
        local[name] = _assess(groups[name], records[name])
        results[name] = _result(groups[name], local[name], results)

    with _execution(adapter, groups, None, workers) as dispatch:
        for wave in schedule["waves"]:
            todo = []
            for name in wave:
                results[name] = _result(groups[name], local[name], results)
                if not results[name]["blocked_by"] and actions[name] and actions[name] != ["review"]:
                    todo.append(name)
            generate = [name for name in todo if "generate" in actions[name]]
            for name, record in _generate(generate, groups, adapter, dispatch, workers):
                collect(name, "generate", "generation", record)
            checks = (name for name in todo if actions[name][-1] != "generate"
                      and _reproduced(local[name]["reproduction"]))
            for name, run in dispatch(verify, checks):
                collect(name, actions[name][-1], "verification", run)
    return dict(evidence=records, executed=executed, report=_report(results))
