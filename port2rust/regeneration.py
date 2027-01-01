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
from .workflow import _reproduced, case_coverage


def _outputs(products):
    if not isinstance(products, Mapping):
        raise ValueError("The connector must return a mapping of paths to bytes")
    result = {}
    for path, content in products.items():
        if not isinstance(content, bytes):
            raise ValueError("Expected final output bytes")
        result[relative_path(path)] = sha256(content).hexdigest()
    return result


def _pool(workers):
    if type(workers) is not int or workers < 1:
        raise ValueError("Expected a positive worker count")
    return ThreadPoolExecutor(max_workers=workers) if workers > 1 else nullcontext()


@contextmanager
def _execution(adapter, groups, changed, workers):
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
    with _pool(workers) as pool:
        yield pool
    check_snapshot()


def _submit(pool, function, *args):
    if pool is not None:
        return pool.submit(function, *args)
    result = Future()
    result.set_result(function(*args))
    return result


def _completed(queue, dispatch, workers):
    """Drain a work queue on the caller's thread. A result can make more work ready."""
    running = {}
    while queue or running:
        while queue and len(running) < workers:
            task = queue.popleft()
            running[dispatch(task)] = task
        done, _ = wait(running, return_when=FIRST_COMPLETED)
        for future in done:
            yield running.pop(future), future.result()


def _check_callback(checkpoint):
    if checkpoint is not None and not callable(checkpoint):
        raise ValueError("Expected a checkpoint callback")


def _ordered(items, run, pool, workers, checkpoint):
    queue = deque(enumerate(items))
    results = [None] * len(queue)

    def dispatch(task):
        return _submit(pool, run, task[1])

    for (position, _), value in _completed(queue, dispatch, workers):
        if checkpoint is not None:
            checkpoint(position, deepcopy(value))
        results[position] = value
    return results


def run_cases(items, run, *, workers=1, checkpoint=None):
    """Save completed observations promptly and return values in input order.

    The optional checkpoint receives the zero-based input position and a copy
    of the value on the calling thread. The project owns storage and verdicts.
    """
    _check_callback(checkpoint)
    with _pool(workers) as pool:
        return _ordered(items, run, pool, workers, checkpoint)


def _schedule(requests, queue, translate, connect, pool, workers):
    """Prioritize ready connectors and return results in the requested group order."""
    def dispatch(task):
        name, key = task
        if key is None:
            return _submit(pool, connect, name)
        return _submit(pool, translate, name, key)

    records = {}
    remaining = {name: len(keys) for name, keys in requests.items()}
    for (name, key), value in _completed(queue, dispatch, workers):
        if key is None:
            records[name] = value
        else:
            remaining[name] -= 1
            if not remaining[name]:
                queue.appendleft((name, None))
    return {name: records[name] for name in requests}


def connect_ready(requests, work, translate, connect, *, workers=1):
    """Schedule disk-backed requests in project order and connect each complete group."""
    requests = {name: tuple(keys) for name, keys in requests.items()}
    queue = deque((name, key) for name, key in work)
    expected = [(name, key) for name, keys in requests.items() for key in keys]
    if (any(not keys or None in keys for keys in requests.values())
            or not case_coverage(expected, queue)["complete"]):
        raise ValueError("Expected all frontend requests exactly once")
    with _pool(workers) as pool:
        return _schedule(requests, queue, translate, connect, pool, workers)


def _generate(names, groups, adapter, pool, workers):
    def translate(name, request):
        value = adapter.translate(name, dict(products[name, request]))
        if value is None:
            raise ValueError(f"Missing frontend result for {name}/{request}")
        raw[name][request] = value

    def connect(name):
        group = groups[name]
        recipe = deepcopy(group["generation"])
        units = {request: raw[name][request] for request in group["requests"]}
        outputs = _outputs(adapter.connect(name, recipe, units))
        return dict(key=group["keys"]["generation"], completed=group["requests"],
                    outputs=outputs, success=True, written=False)

    for start in range(0, len(names), workers):
        batch = names[start:start + workers]
        raw = {name: {} for name in batch}
        requests = {name: groups[name]["requests"] for name in batch}
        products = {(name, p["request"]): p for name in batch
                    for p in groups[name]["generation"]["products"] if "request" in p}
        yield from _schedule(requests, deque(products), translate, connect, pool, workers).items()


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


def advance(project, evidence, adapter, *, workers=1, timings=None, checkpoint=None):
    """Run a cycle. A checkpoint receives a group name and provisional verification record."""
    _check_callback(checkpoint)
    if timings is not None and (not isinstance(timings, dict) or timings):
        raise ValueError("Pass an empty timing dictionary")
    with _phase(timings, "total"):
        return _advance(project, evidence, adapter, workers, timings, checkpoint)


def _advance(project, evidence, adapter, workers, timings, checkpoint):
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

    def save(position, result):
        checkpoint(*result)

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
                with _phase(timings, "verification"):
                    for name, run in _ordered(checks, verify, pool, workers,
                                              save if checkpoint is not None else None):
                        collect(name, actions[name][-1], "verification", run)
    return dict(evidence=records, executed=executed, report=_report(results))
