"""Reuse verified original artifacts and compare saved candidate runs."""

from ._validation import fields, identities, text
from .evidence import _assessment
from .planning import plan
from .workflow import _reproduced


def reference_reuse(group, receipt, *, binary, observations=None):
    """Match independently rechecked artifacts to an original build or run."""
    keys = group["keys"]
    fields(receipt, ("build", "binary"), ("observation", "outputs"))
    if (text(receipt["build"]) != keys.get("reference_build")
            or text(receipt["binary"]) != text(binary)):
        return "none"
    if observations is None or "observation" not in receipt or "outputs" not in receipt:
        return "build"
    checked = identities(observations)
    if (text(receipt["observation"]) == keys["reference_observation"]
            and checked.keys() == set(group["required"])
            and checked == identities(receipt["outputs"])):
        return "observations"
    return "build"


def _records(saved):
    fields(saved, ("project", "evidence"))
    groups = plan(saved["project"])["groups"]
    evidence = saved["evidence"]
    report = _assessment(groups, evidence)
    records = {}
    for name, group in groups.items():
        row = report["groups"][name]
        verification = evidence.get(name, {}).get("verification", {})
        if ("reference" not in group or "results" not in verification
                or not _reproduced(row["reproduction"]) or row["declarations"] != "pass"
                or row["comparison"] == "incomplete" or row["cases"].get("boundaries")):
            records[name] = None
            continue
        conditions = group["keys"]["reference_observation"], group["configuration"], group["policy"]
        outcomes = {case: (status, verification["results"][case])
                    for case, status in verification["observed"]}
        records[name] = (conditions, outcomes, row["comparison"])
    return records, report["ready"]


def compare_runs(base, current):
    """Compare the union of both plans. Identical failures never qualify a pair."""
    left, before = _records(base)
    right, after = _records(current)
    groups = {}
    for name in sorted(left.keys() | right.keys()):
        a, b = left.get(name), right.get(name)
        if not a or not b or a[0] != b[0]:
            groups[name] = dict(status="incomparable")
            continue
        changed = sorted(key for key in a[1] if a[1][key] != b[1][key])
        status = "unchanged" if a[2] == "pass" else "unchanged_failure"
        groups[name] = dict(status="changed" if changed else status, changed_cases=changed)
    ready = before and after and all(row["status"] == "unchanged" for row in groups.values())
    return dict(groups=groups, ready=ready)
