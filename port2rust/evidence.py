"""Assess one set of project records against a newly computed plan."""

from collections.abc import Mapping

from ._validation import fields, flag, text
from .planning import plan
from .workflow import _evaluate


def _assess(item, evidence):
    fields(evidence, (), ("generation", "verification"))
    keys = item["keys"]
    generated = item["generation"] is not None
    stale = []
    clean = False
    completed, outputs = [], {}
    if "generation" in evidence:
        if not generated:
            raise ValueError("Unexpected generation evidence for handwritten code")
        record = fields(evidence["generation"], ("key", "completed", "outputs", "success", "written"))
        success, written = flag(record["success"]), flag(record["written"])
        if text(record["key"]) != keys["generation"]:
            stale.append("generation")
        clean = success and not written and not stale
        completed, outputs = record["completed"], record["outputs"]

    observed, declarations = [], "incomplete"
    current = False
    if "verification" in evidence:
        run = fields(evidence["verification"], ("observation", "verdict", "observed", "declarations"))
        outdated = [key for key in ("observation", "verdict") if text(run[key]) != keys[key]]
        stale.extend(outdated)
        current = not outdated
        observed = run["observed"]
        declarations = run["declarations"]

    result = _evaluate(
        dict(
            mode="generated" if generated else "handwritten",
            requests=item["requests"],
            completed=completed,
            expected_outputs=item["outputs"] if generated else {},
            outputs=outputs,
            required=item["required"],
            observed=observed,
            current_run=current,
            declarations=declarations,
        ),
        clean=clean,
    )
    return dict(**result, stale=stale, declarations=declarations if current else "incomplete")


def assess(project, evidence):
    """Check the full graph, including any prerequisites outside a partial rerun."""
    groups = plan(project)["groups"]
    if not isinstance(evidence, Mapping) or not evidence.keys() <= groups.keys():
        raise ValueError("Expected evidence keyed by known group IDs")
    results = {}
    for name, item in groups.items():
        local = _assess(item, evidence.get(name, {}))
        blocked = [dep for dep in item["depends"] if not results[dep]["ready"]]
        results[name] = dict(**local, blocked_by=blocked, ready=local["eligible"] and not blocked)
    return dict(groups=results, ready=all(row["ready"] for row in results.values()))
