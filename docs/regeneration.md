# Check a generated group from Python

Use this interface when the project already has a frontend and connector. For a project with its own generation runner, export the [generation record](planning.md#assess-recorded-work) directly from that runner. Use one production path.

```python
from port2rust import assess, regenerate

project = adapter.snapshot()
evidence = regenerate(project, adapter, changed={"rules": ["lower"]})
report = assess(project, evidence)
for name in evidence:
    row = report["groups"][name]
    print(name, row["reproduction"], row["products"])
```

The adapter is trusted project code. The core provides no shell, file writer or runtime plugin lookup. Keep adapter activity in a fresh workspace, separate from the sources and checked-in Rust. Disable installation. Exceptions stop the attempt. Preserve failed attempts and raw diagnostics locally.

## Adapter methods

| Method | Contract |
| --- | --- |
| `snapshot()` | Read and verify current inputs, rules, tools and checkout. Return a new [project record](planning.md#project-record) with lowercase SHA-256 digests of the exact checked-in bytes for generated outputs. |
| `translate(name, product)` | Apply the selected frontend for one request in the named group. Return an intermediate object or handle. Raise on failure. A missing result (`None`) stops generation. |
| `connect(name, recipe, raw)` | Apply the connector once. The normalized recipe includes the ordered rule identities and all products, including direct header products. The ordered `raw` mapping contains the results keyed by request ID. Return every final output as a package-relative path mapped to bytes, including unexpected outputs. Raise on failure. |

The driver checks the selected plan before and after generation, submits frontend requests in declared order, skips direct products during translation and skips handwritten groups entirely. It hashes final bytes once per path. It never edits the expected identities. The project must provide a stable snapshot throughout execution. Endpoint checks cannot detect a transient modification that was reversed.

`regenerate` returns generation evidence. A successful call means the stages returned. Inspect `assess` for the actual outcome. `products` separates missing, unexpected and different files. `cases` reports missing, unexpected, repeated and failed comparisons. An incomplete set takes precedence over content differences. Even a perfect match needs declaration and numerical verification before integration.

For a partial run, replace only the affected generation records in the evidence for the full project. Keep the keys attached to existing verification results. Recheck stale records and failures before updating any inventory. See the [in-memory adapter and tests](../tests/test_regeneration.py) for a synthetic example of the complete call sequence.

## Resume a complete workflow

```python
from port2rust import advance

project = adapter.snapshot()
result = advance(project, prior_evidence, adapter, workers=4)
print(result["executed"])
print(result["report"]["ready"])
```

Start with an empty mapping for `prior_evidence`. On subsequent runs, use the last verified project records with their original keys. The driver computes a full plan once and checks the normalized snapshot at both ends. It uses the same [decision rules as pending](planning.md#find-the-next-independent-tasks) at each dependency wave. No change list is required.

The returned `evidence` includes the untouched records and any new attempts. `executed` lists just the stages attempted for each active group. `report` has the same form as `assess`. Preserve earlier attempts and their diagnostics separately. The driver never installs files or updates progress.

Implement one additional method on the adapter.

```python
def verify(self, name, group, *, reuse_observation):
    ...
```

Use the normalized group, including its required cases and keys. Return the [verification record](planning.md#assess-recorded-work) from the actual run. Check the declaration policy, prerequisites and full case matrix. Set `reuse_observation=True` only through the driver's policy-change path. This flag permits reuse after checking the raw observations and their origin. If they are unavailable or inconsistent, observe again. Always run the new comparison and audit. A stale result returned by the adapter remains stale.

A generation mismatch stops verification of that group. A failed comparison or name check blocks its dependents. Independent groups can still finish. Return a failed verification record for an ordinary scientific mismatch. An exception signals an execution error and aborts the batch. Keep adapter diagnostics for recovery.

## Save completed observations

Pass `checkpoint=save` to `advance` to receive `save(group_name, verification_record)` whenever a fresh verification or a recomparison returns. The caller receives an independent copy before the driver has finished checking the wave or the final snapshot. Use these provisional records for recovery only after verifying their origin and the project snapshot. Reused evidence produces no callback. Exceptions propagate. Within an adapter, [save individual cases](workflow.md#recover-an-interrupted-comparison) when one verification contains several long runs.

## Choose concurrency

Both `advance` and `regenerate` accept `workers`. The default of one executes callbacks on the calling thread. Select a larger positive integer only when the adapter permits concurrent calls, has separate workspaces and fits the available resources. Account for processes, threads and memory used inside each callback. A single thread pool serves the run. Python threads suit callbacks that wait for separate tools or perform I/O.

Ready groups share a dependency wave. Generation holds intermediate objects for at most one batch of groups, bounded by the worker count. Frontend requests within a group may run concurrently. As soon as the last request for a group finishes, its connector gets priority over pending translations. It can start while another group is still translating. Each connector receives its raw results in the declared order and runs once. Returned records follow the plan. Verification can run concurrently across independent groups. Keep any required sequencing inside a case, such as running the original before the candidate, in the adapter. The next wave starts after the preceding wave finishes.

## Prepare checks together

Optionally implement `prepare_checks(groups)`. The driver calls it once per wave with fresh verifications, after generation checks and before any numerical comparisons in that wave. The mapping contains just the unblocked groups requiring new observations. A policy-only replay receives no prepared handle. If a replay needs new observations because the raw artifacts are unavailable, the adapter must prepare those inputs itself.

Return a mapping with exactly the requested group IDs and one non-null handle per ID. The driver passes the corresponding handle to `verify` as the keyword argument `prepared`. A missing or unexpected ID aborts the attempt. Adapters without the hook keep the original method signature.

Use one build per compatible toolchain, dependency set, profile and target selection. Confirm the actual targets and verify executable identities before use. A handle can refer to common read-only artifacts. Keep per-case mutable state, outputs and temporary files separate. The adapter owns resource lifetimes. See [SharedBuild](../benchmarks/pipeline.py) for a working example. For original artifacts retained between attempts, apply the [reference checks](runs.md).

## Measure one cycle

Pass an empty dictionary as `timings` to `advance`. The driver records wall seconds for `total` and accumulates `generation`, `preparation` and `verification` for phases entered across waves. Preparation includes dispatch setup even without a build hook. Total also includes planning and snapshot checks. If a callback raises, elapsed times through the interruption remain available. Keep timings separate from acceptance decisions and evidence keys.
