"""Drive a trusted project's frontend and connector without installing products."""

from collections import deque
from collections.abc import Mapping
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from contextlib import contextmanager, nullcontext
from copy import deepcopy
from hashlib import sha256
import re
from time import perf_counter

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
        yield pool
    check_snapshot()


def _submit(pool, function, *args):
    if pool is not None:
        return pool.submit(function, *args)
    result = Future()
    result.set_result(function(*args))
    return result


def _generate(names, groups, adapter, pool, workers):
    """Prioritize ready connectors without depending on worker completion order."""
    def connect(name, raw):
        group = groups[name]
        recipe = deepcopy(group["generation"])
        units = {request: raw[request] for request in group["requests"]}
        outputs = _outputs(adapter.connect(name, recipe, units))
        return dict(key=group["keys"]["generation"], completed=group["requests"],
                    outputs=outputs, success=True, written=False)

    for start in range(0, len(names), workers):
        batch = names[start:start + workers]
        raw = {name: {} for name in batch}
        queue = deque((name, product) for name in batch
                      for product in groups[name]["generation"]["products"] if "request" in product)
        running, records = {}, {}
        while queue or running:
            while queue and len(running) < workers:
                name, product = queue.popleft()
                if product is None:
                    future = _submit(pool, connect, name, raw.pop(name))
                    running[future] = name, None
                else:
                    future = _submit(pool, adapter.translate, name, dict(product))
                    running[future] = name, product["request"]
            done, _ = wait(running, return_when=FIRST_COMPLETED)
            for future in done:
                name, request = running.pop(future)
                value = future.result()
                if request is None:
                    records[name] = value
                elif value is None:
                    raise ValueError(f"Missing frontend result for {name}/{request}")
                else:
                    raw[name][request] = value
                    if len(raw[name]) == len(groups[name]["requests"]):
                        queue.appendleft((name, None))
        for name in batch:
            yield name, records[name]


def _prepare_checks(adapter, groups, names):
    prepare = getattr(adapter, "prepare_checks", None)
    if not names or prepare is None:
        return {}
    prepared = prepare({name: deepcopy(groups[name]) for name in names})
    if (not isinstance(prepared, Mapping) or prepared.keys() != set(names)
            or any(value is None for value in prepared.values())):
        raise ValueError("Expected one prepared verification handle per requested group")
    return prepared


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
    with _execution(adapter, groups, changed, workers) as pool:
        for wave in schedule["waves"]:
            names = [name for name in wave if name in selected]
            for name, record in _generate(names, groups, adapter, pool, workers):
                records[name] = dict(generation=record)
    return records


@contextmanager
def _phase(timings, name):
    if timings is None:
        yield
        return
    start = perf_counter()
    try:
        yield
    finally:
        timings[name] = timings.get(name, 0.0) + (perf_counter() - start)


def advance(project, evidence, adapter, *, workers=1, timings=None):
    """Run a cycle, optionally retaining elapsed seconds even on an exception."""
    if timings is not None and (not isinstance(timings, dict) or timings):
        raise ValueError("Pass an empty timing dictionary")
    with _phase(timings, "total"):
        return _advance(project, evidence, adapter, workers, timings)


def _advance(project, evidence, adapter, workers, timings):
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
        options = {"prepared": prepared[name]} if name in prepared else {}
        run = adapter.verify(name, deepcopy(groups[name]), reuse_observation=stage == "recompare",
                             **options)
        return name, deepcopy(run)

    def collect(name, stage, key, record):
        executed.setdefault(name, []).append(stage)
        records.setdefault(name, {})[key] = record
        local[name] = _assess(groups[name], records[name])
        results[name] = _result(groups[name], local[name], results)

    with _execution(adapter, groups, None, workers) as pool:
        for wave in schedule["waves"]:
            todo = []
            for name in wave:
                results[name] = _result(groups[name], local[name], results)
                if not results[name]["blocked_by"] and actions[name] and actions[name] != ["review"]:
                    todo.append(name)
            generate = [name for name in todo if "generate" in actions[name]]
            if generate:
                with _phase(timings, "generation"):
                    for name, record in _generate(generate, groups, adapter, pool, workers):
                        collect(name, "generate", "generation", record)
            checks = [name for name in todo if actions[name][-1] != "generate"
                      and _reproduced(local[name]["reproduction"])]
            if checks:
                fresh = [n for n in checks if actions[n][-1] == "verify"]
                with _phase(timings, "preparation"):
                    prepared = _prepare_checks(adapter, groups, fresh)
                dispatch = pool.map if pool else map
                with _phase(timings, "verification"):
                    for name, run in dispatch(verify, checks):
                        collect(name, actions[name][-1], "verification", run)
    return dict(evidence=records, executed=executed, report=_report(results))
