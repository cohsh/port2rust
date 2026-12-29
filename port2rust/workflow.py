"""Evaluate one output group and one independently selected verification run."""

from collections import Counter

from ._validation import fields, flag, identities, names, sequence, text


def _reproduction(group, clean):
    requests = names(group["requests"])
    completed = names(group["completed"], unique=False)
    expected = identities(group["expected_outputs"])
    outputs = identities(group["outputs"])
    if group["mode"] == "handwritten":
        if requests or completed or expected or outputs:
            raise ValueError("Unexpected generation data for handwritten code")
        return "not_applicable"
    if group["mode"] != "generated":
        raise ValueError("Unknown output mode")
    if not clean or not requests or not expected or requests != completed or outputs.keys() != expected.keys():
        return "incomplete"
    return "match" if outputs == expected else "different"


def _comparison(group):
    required = names(group["required"])
    counts = Counter()
    failed = False
    for pair in sequence(group["observed"]):
        if len(sequence(pair)) != 2 or pair[1] not in ("pass", "fail"):
            raise ValueError("Expected a case key and pass or fail")
        counts[text(pair[0])] += 1
        failed |= pair[1] == "fail"
    if not flag(group["current_run"]) or not required or counts != Counter(required):
        return "incomplete"
    return "fail" if failed else "pass"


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
    reproduction = _reproduction(group, clean)
    comparison = _comparison(group)
    eligible = (
        reproduction in ("match", "not_applicable")
        and comparison == "pass"
        and group["declarations"] == "pass"
    )
    return dict(reproduction=reproduction, comparison=comparison, eligible=eligible)


def evaluate(group):
    """Evaluate one independently checked run using the original workflow contract."""
    return _evaluate(group, clean=True)
