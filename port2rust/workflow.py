"""Evaluate one output group and one independently selected verification run."""

from collections import Counter
from collections.abc import Mapping

from ._validation import fields, flag, names, sequence, text


def _reproduction(group):
    requests = names(group["requests"])
    completed = names(group["completed"], unique=False)
    expected, outputs = group["expected_outputs"], group["outputs"]
    for records in (expected, outputs):
        if not isinstance(records, Mapping):
            raise ValueError("Expected a mapping of outputs to identities")
        for name, content in records.items():
            text(name)
            text(content)
    if group["mode"] == "handwritten":
        if requests or completed or expected or outputs:
            raise ValueError("Unexpected generation data for handwritten code")
        return "not_applicable"
    if group["mode"] != "generated":
        raise ValueError("Unknown output mode")
    if not requests or not expected or requests != completed or outputs.keys() != expected.keys():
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


def evaluate(group):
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
    reproduction = _reproduction(group)
    comparison = _comparison(group)
    eligible = (
        reproduction in ("match", "not_applicable")
        and comparison == "pass"
        and group["declarations"] == "pass"
    )
    return dict(reproduction=reproduction, comparison=comparison, eligible=eligible)
