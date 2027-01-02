# Order checks by the work needed for a review

A large unit may need a long chain of checks. Several smaller units may need the same run. Use [plan_checks.py](../plan_checks.py) from this checkout to compare those choices. It reads a snapshot and prints a review order. It never starts jobs, changes an inventory or decides whether a comparison passed. It uses the checkout's validation helpers and requires no change to a running port's library pin.

## Build a snapshot

1. Refresh the port's native inventory. Keep the original paths, weights and denominator. Exclude units that have already passed. Record the identity of the sources, compiler profile, evidence and outstanding work in `snapshot`. Split incompatible profiles before constructing the request.
2. Check [pending dependencies](planning.md#prioritize-investigations) first. Resolve shared correctness risks first. Include only independent, eligible checks with all their prerequisites. Mark units with unresolved failures or unsafe inputs as blocked. A condition excluded by the build needs a documented source review. Keep it in the coverage totals.
3. For each unit, list **all** outstanding requirements for its next review. Give each a stable name. Use one name across units only if the same observation is sufficient for both. Include missing branches, partially executed lines, required configurations, outputs and review steps where applicable. Keep incompatible inputs distinct. A unit with no listed requirements goes to review.
4. Describe which requirements each candidate check could address. A check may be a group of inputs or an audit of an existing record. Bind its ID to its inputs and settings. Measure costs on comparable work, including preparation, execution and review. Use positive integers in one cost unit. When estimating inspection volume, one report can cost one inspection. This measures record count, not elapsed time.
5. For active work, list the corresponding check IDs in `active`. Remove failed or obsolete candidates. Preserve their observations and list each affected unit under `blocked`. Describe a prerequisite that no candidate can supply in `needs` even when it appears in no offer. Mark urgent units with `critical`. A blocked critical unit still requires intervention.

## Keep large units first

When the objective is to move a line-weighted inventory, select the largest pending original files before comparing costs. Derive the selection from the full current inventory. Supply those unit IDs as `focus`. Keep each selected unit's prerequisites in its requirements, including changes to small shared helpers. The planner can then choose a cheaper combination without substituting unrelated small units. A critical unit is always eligible for consideration. A blocked or active unit remains unavailable even if it is critical.

Omitting `focus` considers every unit. An empty list selects only critical work. The response keeps unselected units in `parked` with their weights unchanged in the request. If no focused batch is possible, inspect missing requirements and assigned work. Select another large unit explicitly when needed. Preserve the full denominator and refresh the selection after a verified change.

## Run the example

```sh
python3 -IB plan_checks.py examples/maintenance/plan-checks.json
```

The [snapshot](../examples/maintenance/plan-checks.json) contains five units. One is ready for review and one awaits a running job. The first proposed batch pairs two checks at a cost of four minutes. Together they address the listed requirements of two units representing 1,500 source lines. The next check addresses 120 lines. The more expensive overlapping check remains unused.

## Interpret the order

For each runnable unit, the planner builds a candidate set of checks by repeatedly choosing the lowest cost per uncovered requirement, then removing redundant checks. It also considers each single check that could finish a unit. Among candidates that could finish a critical unit it prefers the most newly reviewable source lines per unit cost. When none is critical it uses the same ratio across all candidates. Lower cost and then lexical check IDs break ties. Every chosen check reduces the requirements of all remaining units before the next selection. Each check and unit contributes at most once. This greedy heuristic does not guarantee an optimal schedule.

`review` lists units with no remaining requirements in the request. `batches` lists candidate checks, estimated costs, units and line weights. `waiting` identifies requirements already assigned. `missing` identifies requirements without an offer. These reasons can overlap with `blocked`. `unused` may include valid alternatives and checks that only cover part of a blocked unit. The planner leaves a unit waiting while any listed requirement has an active check. A different unit can still justify work on the remaining requirements.

## Close the loop

Perform only the next independent work. Keep every comparison and every failure. After each batch, measure newly verified lines, elapsed time and the remaining items of each unit. Compare proposals to actual outcomes. If a family stops reaching new items, inspect the governing condition or caller before expanding it. Rebuild the order when the evidence or ownership changes.

For an archive review, compare the selected records' remaining items with those of the entire archive, including partial lines. Confirm every intermediate group before using it. A smaller witness set can reproduce a coverage report while omitting required comparisons. Retain the complete case registry and the original evidence. Run the port's required checks and review the full numerical contract before assigning any verification status.
