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


def _scope(record):
    kind = text(record.get("reference_kind", "primary"))
    if kind not in ("primary", "alternate", "modified"):
        raise ValueError("Unknown reference kind")
    return kind, flag(record.get("focused", False))


def _verdict(kind, focused, complete, failed, boundaries):
    if not complete or focused or kind != "primary":
        return "incomplete"
    if failed:
        return "fail"
    return "incomplete" if boundaries else "pass"


def _outcomes(required, records):
    """Check one configuration without treating a failed observation as absent."""
    observed, failed, boundaries = [], set(), []
    for pair in sequence(records):
        if len(sequence(pair)) not in (2, 3):
            raise ValueError("Expected a case key, outcome and optional reference boundary")
        case, outcome = text(pair[0]), text(pair[1])
        observed.append(case)
        if len(pair) == 3:
            detail = fields(pair[2], ("undefined", "evidence", "checks"))
            checks = identities(detail["checks"])
            if set(checks.values()) - {"pass", "fail"}:
                raise ValueError("Expected pass or fail for each independent check")
            boundaries.append(dict(case=case, outcome=outcome, undefined=text(detail["undefined"]),
                                   evidence=text(detail["evidence"]), checks=checks))
            if "fail" in checks.values():
                failed.add(case)
        if outcome == "fail":
            failed.add(case)
        elif outcome != "pass" and not (outcome == "undefined" and len(pair) == 3):
            raise ValueError("Expected pass, fail or a documented undefined reference")
    return case_coverage(required, observed), failed, boundaries


def _matrix(record, *, available=None, interrupted=False):
    def missing(coverage, label):
        if coverage["unexpected"] or coverage["repeated"] or (not interrupted and coverage["missing"]):
            raise ValueError(f"Incomplete {label} records")
        return coverage["missing"]

    fields(record, ("cases", "configurations", "runs"), ("reference_kind", "focused"))
    kind, focused = _scope(record)
    cases = names(record["cases"])
    if not cases or (available is not None and not set(cases).issubset(available)):
        raise ValueError("Expected known previous cases")
    if interrupted and set(cases) != set(available):
        raise ValueError("Expected the full case registry for recovery")
    configurations = [_execution_id(key) for key in sequence(record["configurations"])]
    if not configurations or len(set(configurations)) != len(configurations):
        raise ValueError("Expected distinct configurations")
    seen, failed, absent, boundaries = [], set(), set(), []
    for run in sequence(record["runs"]):
        if len(sequence(run)) != 2:
            raise ValueError("Expected a configuration and its observations")
        configuration = _execution_id(run[0])
        seen.append(configuration)
        coverage, failures, details = _outcomes(cases, run[1])
        failed.update(failures)
        absent.update(missing(coverage, "case"))
        boundaries.extend(dict(configuration=configuration, **item) for item in details)
    if missing(case_coverage(configurations, seen), "configuration"):
        absent.update(cases)
    undefined = {item["case"] for item in boundaries}
    unresolved = failed | absent | undefined
    return dict(reference_kind=kind, focused=focused, total=len(cases),
                matched=[k for k in cases if k not in unresolved],
                unresolved=[k for k in cases if k in unresolved],
                failed=[k for k in cases if k in failed],
                undefined=[k for k in cases if k in undefined], boundaries=boundaries,
                passed=_verdict(kind, focused, not absent, failed, boundaries) == "pass")


def summarize_cases(cases, configurations, runs, *, reference_kind="primary", focused=False):
    """Report one complete matrix. Undefined reads and failures can overlap."""
    return _matrix(dict(cases=cases, configurations=configurations, runs=runs,
                        reference_kind=reference_kind, focused=focused))


def _select(available, wanted):
    if not wanted or not wanted.issubset(available):
        raise ValueError("Empty or unknown selection")
    return [key for key in available if key in wanted]


def select_cases(required, *, only=None, retry=None, interrupted=None):
    """Plan fresh executions in registry order. A focused run cannot certify a group."""
    available = names(required)
    if not available:
        raise ValueError("Empty case registry")
    selectors = sum(x is not None for x in (only, retry, interrupted))
    if not selectors:
        return dict(cases=available, focused=False)
    if selectors != 1:
        raise ValueError("Choose one case selector")
    if only is not None:
        wanted = set(names(only))
    else:
        summary = _matrix(retry if interrupted is None else interrupted, available=available,
                          interrupted=interrupted is not None)
        wanted = set(summary["unresolved"])
        if not wanted:
            raise ValueError("No missing, failed or undefined cases to retry")
    return dict(cases=_select(available, wanted), focused=True)


def select_targets(available, requests):
    """Build shared targets once in registry order. Callers retain every execution step."""
    return _select(names(available), {text(key) for key in _records(requests)})


def _comparison(group):
    coverage, failed, boundaries = _outcomes(names(group["required"]), group["observed"])
    kind, focused = _scope(group)
    complete = coverage.pop("complete")
    cases = {key: sorted(values) for key, values in coverage.items()}
    cases["failed"] = sorted(failed)
    if boundaries:
        cases["boundaries"] = boundaries
    current = flag(group["current_run"])
    return _verdict(kind, focused, current and complete, failed, boundaries), cases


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
        ("focused", "reference_kind"),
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
