# Plan a change

Run `python3 -m port2rust plan examples/plan.json` or call `plan(project, changed=...)`. The [example](../examples/plan.json) changes a lowering rule. Its result has two waves, `[["field"], ["step"]]`. The first group joins two C variants and produces a separate file from a header. The second group owns the handwritten Rust port of a Fortran caller. The unrelated I/O group is absent. Omit `changed` for the whole project.

## Project record

Build the record from the project's native plan for one revision. Resolve conditional compilation, indirect calls, included files, module dependencies, linkage and shared storage first. The planner consumes confirmed edges. Record unresolved edges separately and withhold evidence for the affected scope.

- `sources` maps normalized package-relative source paths to pinned content identities. Include headers, generated inputs and dependency sources that affect the build. `rules` maps each reusable transformation or connector ID to one revision. Changing a shared rule requires changing its identity in just this map.
- `groups` is a nonempty array. Give each group a unique `id`, an array of prerequisite IDs in `depends`, and a nonempty `outputs` map of Rust paths to expected content identities. Each path belongs to one group. Group mutually dependent units under one owner. Split generated and handwritten outputs into separate groups.
- `inputs` lists original paths. Generated groups automatically include the sources of all products. List additional dependencies such as included headers here. Handwritten groups list all original inputs and omit `generation`.
- `configuration` identifies the observation setup, including inputs and data, observer, dependencies, build and execution settings. `required` lists distinct case keys covering the input, configuration and observable. `policy` identifies the comparison implementation and acceptance criteria. Pin both the expressions and their parameters.
- For generated code, `generation.toolchain` identifies the effective translator, parsers, formatter and environment. `generation.rules` contains rule IDs in order with the connector last. Include all transformations that can affect the group. The normalized plan returns the corresponding ordered ID and revision pairs.
- Each row of `generation.products` gives a `source` and an `output`. A source and variant can have only one frontend request per group. A frontend row adds a unique `request` ID and a `variant` identifying the frontend and effective options. Several variants can feed one output. A direct product omits both fields and owns a separate path. A generated group needs at least one frontend request. The union of product paths must equal the declared output set.

Use content identities derived from verified bytes or immutable records. Short labels in the example stand in for real identities. Paths follow the [inventory contract](contracts.md#2-source-inventory-and-progress). IDs are case-sensitive. The core never interprets an ID as a command.

## Selection and evidence keys

`changed` can contain any combination of `sources`, `rules`, `outputs` and `paths` arrays. Every selector must be in use. Supply all changes. If a mapping or edge disappeared, or the extent of a change is uncertain, request a full plan. Only direct owners and their transitive consumers appear in the result. Unchanged prerequisites still contribute to identities. The entire graph must validate, including disconnected groups.

Use `paths` for a mixed list of original and Rust paths. Each path selects every group that uses it as an input or owns it as an output. A path shared by the original and Rust trees selects both roles. Use `sources` or `outputs` to select a specific role. Rule IDs are only selected by `rules`. The selection does not change the evidence keys.

```python
from port2rust import plan

affected = plan(project, changed={"paths": ["limits.h", "src/step.rs"]})
```

Process `waves` in order. Within a wave the groups are independent according to the supplied edges. Use `groups` for the normalized records. Keep the product order within each group. The planner sorts ready group names for repeatability and leaves the input untouched.

For a partial plan, a group starts in the first wave if none of its prerequisites are selected. Every other group starts one wave after its latest selected prerequisite. The planner retains the complete `depends` list and computes the same keys as in a full plan. An omitted prerequisite can still block [assessment](#assess-recorded-work) if its evidence is missing or stale.

For example, use `changed={"paths": ["io.c", "src/step.rs"]}` with the [example project](../examples/plan.json). The result has one wave, `[["io", "step"]]`. The unchanged `field` still contributes to the keys for `step`. If `field` also changes, `step` must wait for it.

| Key | Included facts |
| --- | --- |
| `generation` | Group ID, original and expected output identities, prerequisite observation keys, ordered recipe and toolchain. Null for handwritten groups. |
| `observation` | Same content and prerequisite identities, generation key, configuration and required case set. |
| `verdict` | Observation key and policy identity. |

Keys use SHA-256 over versioned, sorted-key JSON with explicit stage names. Derive them through the API. A shared input change propagates through the entire dependency chain. A policy change alone preserves the observation key, so retained raw observations with verified run prerequisites can be compared again. No key proves that a program ran. Keep the original records and verify their association with the keys at collection time.

## Assess recorded work

Keep each group's full `required` list when [selecting inputs for diagnosis](workflow.md#focus-a-verification-run). A verification record may carry the boolean `focused` flag. It defaults to false. A focused record cannot make a group ready. Inspect each group's `ready` value to distinguish an independent passing group from one blocked by a prerequisite.

Use `assess(project, evidence)` or `python3 -m port2rust assess examples/assess.json`. Supply the full project even after a partial rerun. The [example](../examples/assess.json) contains a synthetic handwritten group and a current result. Change its policy identity to see the verdict expire.

`evidence` maps group IDs to records. Omitted groups or missing stages remain incomplete. Supply only one attempt per stage. Each attempt must come from a verified project record. Never attach fresh keys to old outcomes.

- For generated groups, `generation` has `key` from the planned generation, `completed` in connector input order and `outputs` with the actual path-to-content map. Require `success` for successful execution of all stages and `written` to identify an update run. Both flags must be explicit booleans. Only a successful comparison without writing can match. Handwritten groups omit this record.
- For every group, `verification` has the recorded `observation` and `verdict` keys, `observed` pairs and `declarations` status from the [workflow contract](workflow.md). Check each run's exit, input identity, shape, coverage, defined values and numerical policy in the adapter before reporting a case as passed. Use the resolved binding check and the project's scope and exception rules for declarations. Include the audit tool and configuration in the policy identity.
- `stale` lists mismatched keys. Missing or outdated evidence cannot pass. A stale verdict alone permits re-evaluating intact raw observations after checking their provenance. If only a report survives, run the case again.
- A verification record can mark a [reference boundary](workflow.md#undefined-reference-behavior) on an observation. Inspect `cases.boundaries` when present. This keeps raw mismatches and safety checks visible. A nonprimary `reference_kind` or an undefined reference prevents readiness.

The result preserves the local `eligible` decision even when a prerequisite fails. A group is `ready` only when it is eligible and each prerequisite is ready. `blocked_by` names the immediate blockers. The top-level result requires every group to be ready. The CLI returns 1 for incomplete, stale or failing work and 2 for invalid records. No result changes the source inventory.

## Find the next independent tasks

Run `python3 -m port2rust pending examples/assess.json` with the same input as `assess` or call `pending(project, evidence)`. An empty evidence map starts a new project. The result contains only outstanding work. Exit 1 means work remains, including any cases held for review.

- `runnable` maps each unblocked group to its ordered stages. `generate` requests a fresh read-only comparison. `verify` requires current independent observations and a declaration check. `recompare` permits a new verdict from intact raw observations only after confirming the original run prerequisites. Repeat the measurement if the observations are unavailable.
- `review` holds current failures or incomplete attempts. Preserve the first discrepancy. To retry an unchanged stage, archive the attempt in the project's records and omit that stage from the next input. An intentional successful write always requires a fresh generation check.
- `blocked_by` lists immediate prerequisites. Assign independent groups to separate owners. After collecting records, recompute the remaining work using the full project. A previous success remains usable only for the same keys and exact coverage.

## Prioritize investigations

Use `pending(project, evidence, triage={})` to add a suggested work order. The original two-argument result and the verdicts from `assess` stay unchanged. The optional `triage` input has three fields.

| Field | Meaning |
| --- | --- |
| `critical` | IDs of groups with a correctness or safety risk that needs immediate attention. Priority extends to their unresolved prerequisites. |
| `signals` | Group ID to current identity of external evidence, such as a new diagnostic trace. Keep this identity stable while the evidence is unchanged. |
| `deferred` | Group ID to a saved investigation note. Keep the original failure in `evidence`. |

The output `triage.order` contains unblocked work. Look up each name in `runnable` or `review`. Address `urgent` items first. Within each urgency level, larger `affected` counts come first, then runnable tasks before reviews, then group ID. The count includes each blocked descendant once per root, even when two paths lead to it. A caller can need several roots, so the counts cannot be added to predict completions.

### Save and resume a difficult case

Run `python3 -m port2rust pending examples/pending.json`. In the [example](../examples/pending.json), a reader mismatch blocks the spectrum. The independent mesh check can start. Exit 1 keeps the failure visible. This example shows how to bind a new note to the review and how to revisit it later.

```python
import json
from pathlib import Path
from port2rust import pending

request = json.loads(Path("examples/pending.json").read_text())
triage = request["triage"]
initial = pending(**request)["triage"]
assert initial["order"] == ["reader", "mesh"]
triage["deferred"] = {
    "reader": {
        "key": initial["review_keys"]["reader"],
        "reproducer": "short-table with the serial build",
        "first_difference": "last field on line 3",
        "tried": {"wrong length": "both readers report four columns"},
        "next_check": "trace the final field before formatting",
        "resume_when": "a field trace is available",
    }
}
report = pending(**request)
assert report["triage"]["order"] == ["mesh"]
assert report["review"] == ["reader"]
assert report["blocked_by"] == {"spectrum": ["reader"]}
assert not report["ready"]

triage["signals"] = {"reader": "field-trace-2"}
updated = pending(**request)
assert updated["triage"]["revisit"] == {"reader": "changed"}
assert updated["triage"]["order"] == ["reader", "mesh"]
```

For a new investigation, take the exact `triage.review_keys[group]` from the attempt under review. Store it as `key` along with `reproducer`, `first_difference`, `next_check` and `resume_when` as nonempty text. Set `tried` to a nonempty mapping from hypotheses to findings. Use the project's private records for these notes and reference large observations by stable identity. Pass the saved records on each call. The command reads JSON and writes its report to standard output. It never changes the input.

The key binds the planned verdict, recorded attempt, blocked callers and signal for that group. Independent changes and the completion order of distinct cases do not invalidate the note. Keep the old key until the investigation actually advances. Replacing it on each invocation would hide a change.

- `deferred` lists reviews that can wait. They remain in `review`, and their callers remain blocked.
- `revisit` identifies an unblocked note as `critical` when urgent, or `changed` when the key changes or work needs a fresh stage. The normal stage selection still determines whether to regenerate, verify, recompare or investigate.
- If all remaining roots are deferred, the highest priority one returns with `no_other_work`. Review the saved findings and look for new evidence before repeating a calculation. A resolved group needs no further work. Archive its note before removing the group from the plan.

The project must update the signal when a condition in `resume_when` occurs outside the recorded plan or evidence. Port2Rust reevaluates on each call. It does not poll, schedule retries or approve releases.
