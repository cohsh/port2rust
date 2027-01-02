"""Assess one set of project records against a newly computed plan."""

from collections.abc import Mapping

from ._validation import fields, flag, identities, names, text
from .planning import _key, plan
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


def _affected(work):
    """Follow current blockers in plan order. Count each dependent once per root."""
    roots = {name: {name} for name in (*work["runnable"], *work["review"])}
    affected = {name: [] for name in roots}
    for name, parents in work["blocked_by"].items():
        roots[name] = set().union(*(roots[parent] for parent in parents))
        for root in roots[name]:
            affected[root].append(name)
    return affected


def _review_key(group, record, callers, signal):
    # Parallel completion order is immaterial. The generation request
    # sequence, on the other hand, is part of the reproduction contract.
    if "verification" in record:
        run = record["verification"]
        ordered = sorted(run["observed"], key=lambda row: row[0])
        record = dict(record, verification=dict(run, observed=ordered))
    return _key("review", group["keys"]["verdict"], record, sorted(callers), signal)


def _triage(groups, evidence, work, records):
    """Schedule investigation separately from the requirements for acceptance."""
    fields(records, (), ("critical", "signals", "deferred"))
    critical = set(names(records.get("critical", [])))
    signals = identities(records.get("signals", {}))
    notes = records.get("deferred", {})
    if not isinstance(notes, Mapping) or not (critical | signals.keys() | notes.keys()) <= groups.keys():
        raise ValueError("Expected triage records for known groups")
    for note in notes.values():
        fields(note, ("key", "reproducer", "first_difference", "tried", "next_check", "resume_when"))
        for field in ("key", "reproducer", "first_difference", "next_check", "resume_when"):
            text(note[field])
        if not identities(note["tried"]):
            raise ValueError("Record the hypotheses tested and their findings")

    affected = _affected(work)
    urgent = {name for name, callers in affected.items()
              if name in critical or not critical.isdisjoint(callers)}
    # A changed caller set can turn a local discrepancy into a shared one.
    keys = {name: _review_key(groups[name], evidence[name], affected[name], signals.get(name))
            for name in work["review"]}
    deferred, revisit = [], {}
    for name in affected:
        if name not in notes:
            continue
        if name in urgent:
            revisit[name] = "critical"
        elif notes[name]["key"] != keys.get(name):
            revisit[name] = "changed"
        else:
            deferred.append(name)

    def priority(name):
        return name not in urgent, -len(affected[name]), name not in work["runnable"], name

    order = sorted(affected.keys() - set(deferred), key=priority)
    if not order and deferred:
        # Do not leave an unfinished project with no next step. This is a
        # prompt for review, never an instruction to repeat a failed run.
        name = min(deferred, key=priority)
        deferred.remove(name)
        revisit[name] = "no_other_work"
        order.append(name)
    return dict(order=order, affected={k: len(v) for k, v in affected.items()},
                urgent=[name for name in order if name in urgent], review_keys=keys,
                deferred=deferred, revisit=revisit)


def pending(project, evidence, *, triage=None):
    """Find independent tasks and optionally prioritize work using saved investigations."""
    groups = plan(project)["groups"]
    report = _assessment(groups, evidence)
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
    work = dict(ready=report["ready"], runnable=runnable, review=review, blocked_by=blocked)
    if triage is not None:
        work["triage"] = _triage(groups, evidence, work, triage)
    return work
