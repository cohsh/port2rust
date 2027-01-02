"""Order independent checks by the source units they could bring to review."""

import argparse
from fractions import Fraction
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from port2rust._validation import count, fields, names, sequence, text
from port2rust.cli import _unique


def _index(rows, value, items):
    weights, sets = {}, {}
    for row in sequence(rows):
        fields(row, ("id", value, items))
        name = text(row["id"])
        weight = count(row[value], value)
        if name in weights or not weight:
            raise ValueError(f"Expected a unique ID and a positive {value}")
        weights[name] = weight
        sets[name] = set(names(row[items]))
    return weights, sets


def _bundle(wanted, offers, costs):
    """Cover one unit. Discard redundant early choices after selecting the last check."""
    left = wanted.copy()
    chosen = []
    while left:
        candidates = (key for key in offers if not left.isdisjoint(offers[key]))
        best = min(candidates, key=lambda k: (Fraction(costs[k], len(left & offers[k])), costs[k], k))
        chosen.append(best)
        left.difference_update(offers[best])
    keep = set(chosen)
    for key in reversed(chosen):
        if wanted <= set().union(*(offers[k] for k in keep if k != key)):
            keep.remove(key)
    return tuple(sorted(keep))


def plan_checks(request):
    """Estimate a review order for one snapshot. Never infer a passing comparison."""
    fields(request, ("snapshot", "cost_unit", "units", "checks"), ("active", "blocked", "critical", "focus"))
    snapshot, cost_unit = text(request["snapshot"]), text(request["cost_unit"])
    lines, needs = _index(request["units"], "lines", "needs")
    costs, offers = _index(request["checks"], "cost", "covers")
    blocked = set(names(request.get("blocked", [])))
    active = set(names(request.get("active", [])))
    critical = set(names(request.get("critical", [])))
    focus = set(names(request["focus"])) if "focus" in request else set(lines)
    if not (blocked | critical | focus) <= lines.keys() or not active <= costs.keys():
        raise ValueError("Unknown unit or active check")
    required = set().union(*needs.values())
    if any(not items or not items <= required for items in offers.values()):
        raise ValueError("Each check must target known requirements")
    claimed = set().union(*(offers[key] for key in active))
    available = set().union(*offers.values())
    missing = {k: sorted(v - available) for k, v in needs.items() if v - available}
    waiting = {k: sorted(v & claimed) for k, v in needs.items() if v & claimed}
    # Scope the work before comparing costs. An inexpensive unrelated check
    # must not crowd out the selected units. Shared requirements remain usable.
    parked = lines.keys() - focus - critical
    review = sorted((k for k, v in needs.items() if not v and k not in blocked | parked),
                    key=lambda k: (k not in critical, -lines[k], k))
    excluded = blocked | parked | missing.keys() | waiting.keys()
    todo = {k: v for k, v in needs.items() if v and k not in excluded}
    for key in active:
        del offers[key]
    batches = []
    selected = set()
    while todo:
        # An inexpensive shared check can close more units than the cheapest individual covers.
        options = {_bundle(items, offers, costs) for items in todo.values()}
        options.update((k,) for k, items in offers.items() if any(v <= items for v in todo.values()))

        def estimate(keys):
            hits = set().union(*(offers[key] for key in keys))
            units = sorted(k for k, v in todo.items() if v <= hits)
            weight = sum(lines[k] for k in units)
            cost = sum(costs[key] for key in keys)
            return (critical.isdisjoint(units), -Fraction(weight, cost), cost, keys), units, hits

        ((_, _, cost, keys), units, hits) = min(map(estimate, options), key=lambda row: row[0])
        batches.append(dict(checks=list(keys), cost=cost, units=units, lines=sum(lines[k] for k in units)))
        selected.update(keys)
        todo = {k: v - hits for k, v in todo.items() if not v <= hits}

    return dict(snapshot=snapshot, cost_unit=cost_unit, review=review, batches=batches, missing=missing,
                parked=sorted(parked),
                waiting=waiting, blocked=sorted(blocked), critical=sorted(critical), active=sorted(active),
                unused=sorted(costs.keys() - selected - active))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path, help="JSON planning snapshot")
    args = parser.parse_args()
    try:
        request = json.loads(args.request.read_text(encoding="utf-8"), object_pairs_hook=_unique)
        print(json.dumps(plan_checks(request), sort_keys=True))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
