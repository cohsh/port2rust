"""Assess one set of project records against a newly computed plan."""

from collections.abc import Mapping

from ._validation import fields, flag, identities, text
from .planning import plan
from .workflow import _evaluate, _reproduced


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

    run = {}
    observed, declarations = [], "incomplete"
    current = False
    if "verification" in evidence:
        run = fields(evidence["verification"], ("observation", "verdict", "observed", "declarations"),
                     ("results", "focused", "reference_kind"))
        if "results" in run:
            identities(run["results"])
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
            **{key: run[key] for key in ("focused", "reference_kind") if key in run},
        ),
        clean=clean,
    )
    if current and "results" in run and run["results"].keys() != set(item["required"]):
        raise ValueError("Expected one result identity per required case")
    return dict(**result, stale=stale, declarations=declarations if current else "incomplete")


def _inspect(groups, evidence):
    if not isinstance(evidence, Mapping) or not evidence.keys() <= groups.keys():
        raise ValueError("Expected evidence keyed by known group IDs")
    return {name: _assess(item, evidence.get(name, {})) for name, item in groups.items()}


def _result(item, local, results):
    blocked = [dep for dep in item["depends"] if not results[dep]["ready"]]
    return dict(**local, blocked_by=blocked, ready=local["eligible"] and not blocked)


def _report(results):
    return dict(groups=results, ready=all(row["ready"] for row in results.values()))


def assess(project, evidence):
    """Check the full graph, including any prerequisites outside a partial rerun."""
    return _assessment(plan(project)["groups"], evidence)


def _assessment(groups, evidence):
    results = {}
    for name, local in _inspect(groups, evidence).items():
        results[name] = _result(groups[name], local, results)
    return _report(results)


def _actions(row, record):
    """Retry stale or absent stages. Preserve failures of the current attempt."""
    actions = []
    stale = row["stale"]
    if not _reproduced(row["reproduction"]):
        previous = record.get("generation")
        if (previous and "generation" not in stale
                and not (previous["written"] and previous["success"])):
            return ["review"]
        actions.append("generate")
    if row["comparison"] != "pass" or row["declarations"] != "pass":
        if "verification" not in record or "observation" in stale:
            actions.append("verify")
        elif "verdict" in stale:
            actions.append("recompare")
        else:
            return ["review"]
    return actions


def pending(project, evidence):
    """Show work that can start now and identify checks that need attention."""
    report = assess(project, evidence)
    runnable, review, blocked = {}, [], {}
    for name, row in report["groups"].items():
        if row["ready"]:
            continue
        if row["blocked_by"]:
            blocked[name] = row["blocked_by"]
            continue
        actions = _actions(row, evidence.get(name, {}))
        if actions == ["review"]:
            review.append(name)
        else:
            runnable[name] = actions
    return dict(ready=report["ready"], runnable=runnable, review=review, blocked_by=blocked)
