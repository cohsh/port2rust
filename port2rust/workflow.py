"""Evaluate one output group and one independently selected verification run."""

from collections import Counter
from collections.abc import Iterable

from ._validation import fields, flag, identities, names, sequence, text


def _coverage(expected, observed):
    return dict(missing=expected - observed, unexpected=observed - expected)


def _reproduction(group, clean):
    requests = names(group["requests"])
    completed = names(group["completed"], unique=False)
    expected = identities(group["expected_outputs"])
    outputs = identities(group["outputs"])
    differences = dict(
        **{k: sorted(v) for k, v in _coverage(expected.keys(), outputs.keys()).items()},
        different=sorted(p for p in expected.keys() & outputs.keys() if expected[p] != outputs[p]),
    )
    if group["mode"] == "handwritten":
        if requests or completed or expected or outputs:
            raise ValueError("Unexpected generation data for handwritten code")
        return "not_applicable", differences
    if group["mode"] != "generated":
        raise ValueError("Unknown output mode")
    if (not clean or not requests or not expected or requests != completed
            or differences["missing"] or differences["unexpected"]):
        return "incomplete", differences
    return ("different" if differences["different"] else "match"), differences


def case_coverage(required, observed):
    """Check a nonempty matrix of hashable case IDs, preserving multiplicity."""
    expected, actual = Counter(iter(required)), Counter(iter(observed))
    repeated = {key for key, count in actual.items() if count > 1}
    complete = bool(expected) and expected == actual and not repeated
    return dict(complete=complete, repeated=repeated, **_coverage(expected.keys(), actual.keys()))


def _execution_id(value):
    # Keep integer locations distinct from True, False and integral floats.
    if type(value) is int:
        return value
    if isinstance(value, tuple) and value:
        return tuple(map(_execution_id, value))
    return text(value)


def _records(items):
    if isinstance(items, (str, bytes, bytearray)) or not isinstance(items, Iterable):
        raise ValueError("Expected an iterable of records or IDs")
    return items


def execution_coverage(required, cases):
    """Combine hits for one fixed unit and configuration without assigning an inventory status."""
    expected = set()
    for item in map(_execution_id, _records(required)):
        if item in expected:
            raise ValueError("Duplicate required item")
        expected.add(item)

    seen, failed = set(), set()
    passed_hits, failed_hits = set(), set()
    for row in _records(cases):
        if len(sequence(row)) != 3:
            raise ValueError("Expected a case ID, a comparison outcome and reached IDs")
        case, passed, hits = row
        case = _execution_id(case)
        if case in seen:
            raise ValueError("Duplicate execution case")
        seen.add(case)
        if not flag(passed):
            failed.add(case)
        target = passed_hits if passed else failed_hits
        target.update(map(_execution_id, _records(hits)))

    # Loops and overlapping cases may hit an item many times. The required
    # matrix contains each static item once, regardless of execution counts.
    coverage = case_coverage(expected, passed_hits | failed_hits)
    return dict(complete=coverage["complete"] and not failed,
                covered=expected & passed_hits,
                failed_only=(expected & failed_hits) - passed_hits,
                unreached=coverage["missing"], unexpected=coverage["unexpected"],
                failed=failed)


def _comparison(group):
    required = names(group["required"])
    observed, failed = [], set()
    for pair in sequence(group["observed"]):
        if len(sequence(pair)) != 2 or pair[1] not in ("pass", "fail"):
            raise ValueError("Expected a case key and pass or fail")
        observed.append(text(pair[0]))
        if pair[1] == "fail":
            failed.add(pair[0])
    coverage = case_coverage(required, observed)
    complete = coverage.pop("complete")
    cases = {key: sorted(values) for key, values in coverage.items()}
    cases["failed"] = sorted(failed)
    if not flag(group["current_run"]) or not complete:
        return "incomplete", cases
    return ("fail" if failed else "pass"), cases


def _reproduced(status):
    return status in ("match", "not_applicable")


def _evaluate(group, *, clean):
    """Keep reproduction, comparison and integration eligibility distinct."""
    fields(
        group,
        (
            "mode",
            "requests",
            "completed",
            "expected_outputs",
            "outputs",
            "required",
            "observed",
            "current_run",
            "declarations",
        ),
    )
    if group["declarations"] not in ("pass", "fail", "incomplete"):
        raise ValueError("Unknown declaration status")
    reproduction, products = _reproduction(group, clean)
    comparison, cases = _comparison(group)
    eligible = (
        _reproduced(reproduction)
        and comparison == "pass"
        and group["declarations"] == "pass"
    )
    return dict(reproduction=reproduction, comparison=comparison, eligible=eligible,
                products=products, cases=cases)


def evaluate(group):
    """Evaluate one independently checked run using the original workflow contract."""
    result = _evaluate(group, clean=True)
    return {key: result[key] for key in ("reproduction", "comparison", "eligible")}
