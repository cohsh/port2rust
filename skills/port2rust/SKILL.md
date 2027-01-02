---
name: port2rust
description: Plan and implement connected C or Fortran changes in a scientific Rust port, diagnose regeneration differences, and verify numerical and progress claims with Port2Rust. Use when adopting Port2Rust, improving its shared tools from a consumer or updating dependent ports.
---

# Port a connected calculation

Use the consumer's build, translator, reference runner, inventory and project-specific guides. Use the Port2Rust version selected by the consumer. From a Port2Rust checkout, `python3 -m port2rust` accepts the [example requests](../../examples). Each request is JSON. Stop on invalid input (exit 2). Inspect failed checks (exit 1) before moving on.

## Maintain the shared dependency

Apply the [feedback and release procedure](../../docs/feedback.md) to every port using Port2Rust. Register a new consumer once. At session start check only its pin against the latest verified stable library. Use the pinned project entry points for acceptance. Source-tree CLI examples exercise the development version.

When a port reveals a common defect or repeated cost, correct the owner in Port2Rust, measure the affected path and publish the verified change through the authorized workflow. At a release checkpoint, check all registered consumers once, prepare changed pins, verify and publish each compatible update. Keep blocked ports on their previous working version. Continue independent porting while checks run. Avoid network checks per unit and redundant builds.

## Select the next unit of work

1. Start at the requested observable and walk back from its real entry point. For open-ended work, prioritize risks to shared results and operations that block multiple callers. Check partial mappings for missing branches. Record the original revision, active build, caller and observable before editing. Confirm permitted sources and retain file-specific notices.
2. Search by operation, state read or updated, units and data layout across the allowed sources. Resolve ambiguous matches using declarations and callers. Reuse the implementation that owns the operation. Keep independent reference calculations separate. Trace includes, macros, module imports, indirect calls, shared storage, initialization and restart paths.
3. Build the [plan](../../docs/planning.md) from confirmed edges and the existing map. Set the required input, observable, comparison policy and build pairs in advance. Run `python3 -m port2rust plan plan.json`. Update the revision in `project.rules` for each changed rule. The IDs in `changed.rules` only select work. Use `changed.paths` to select all input and output owners of mixed source paths. Use the typed selectors for a specific role. Include all changes. Request the full graph if coverage of the change is uncertain.
4. Use `python3 -m port2rust pending assessment.json` with the full project and recorded evidence. Start with unblocked groups. Preserve failed attempts for investigation. If the project supplies a trusted adapter, [resume the workflow](../../docs/regeneration.md#resume-a-complete-workflow) with `advance`. Choose concurrent workers only for isolated callbacks. Avoid scheduling the same work in the native runner and Port2Rust.
5. Assign each output group to one owner. Separate independently testable changes before editing so an unresolved case cannot hold up an unrelated commit. Keep shared prerequisites together and integrate them first. Work independently within a wave where the project allows it. Give one integrator responsibility for shared registrations and the inventory. Resolve a missing edge or ownership conflict before scheduling the affected work.

## Implement at the source of the change

- For generated outputs, follow the [regeneration contract](../../docs/regeneration.md). Compare in a fresh location before editing. Locate the first divergence in active source, typed declarations, raw translation, restored bindings, connector or final bytes. Reduce the failure to a regression. Fix the responsible rule, expand to every consumer, and repeat. For intentional updates use the project's writer with a recovery point, then require a new comparison without writing.
- For handwritten outputs, trace each argument, read, write and return through the caller. Connect the implementation to the actual module and build. A generated signature or an uncalled body leaves the path incomplete.
- For C, test signedness, promotions, macro evaluation count, linkage, layout, pointer strides, overlapping arguments and write order. Preserve the original sequence even when a temporary would look simpler. Check reduction order and the original accumulator.
- For Fortran, resolve kinds, generic calls, lower bounds, column-major strides, optional arguments, saved state, defined elements and caller-visible mutations. Keep original declaration spelling through case-insensitive lookup. Check native ABI boundaries independently.
- For both, resolve function, argument and local declaration IDs per scope and variant. Run `bindings` on that mapping. Inspect exceptions and missing coverage. Check indexing, operation order, precision, control flow and rounding separately.

## Keep independent work moving

Identify the first divergent operation and its affected callers. A single failure can invalidate shared physics, state or memory access. Mark that risk as critical, correct the common owner and recheck its affected paths. If the scope is uncertain, investigate the shared cause before treating the issue as local.

For an isolated difference, continue while each check narrows the cause. When another attempt would repeat a rejected hypothesis, [save the investigation](../../docs/planning.md#save-and-resume-a-difficult-case) and move to independent work. Keep a minimal reproducer, the first difference, hypotheses and findings, the next discriminating check and a concrete reason to resume. Use the project's private records.

Run [`pending` with triage](../../docs/planning.md#prioritize-investigations) after relevant changes or new evidence. Revisit affected notes and reassess the remaining reviews when independent work runs out. Keep failures and affected callers blocked. Never lower tolerances, shrink a required matrix or declare success to clear a backlog. Choose effort according to impact and new information, without fixed percentages or retry limits.

## Choose verification work

Use [the review planner](../../docs/check-order.md) when a backlog spans several units. Refresh the inventory and separate reviewable evidence, untested paths, incompatible profiles and unresolved failures. Prioritize shared correctness risks. Match each remaining path to its controlling condition. Check for fixed options, invalid inputs and uncalled procedures before spending more runs on the same input family.

For a line-weighted backlog, start with the largest unverified original units. Set `focus` from the current inventory before ranking by effort. Keep small helpers in the active plan when they unblock the selected units. If all selected work stalls, move to another eligible large unit and retain the blockers.

Use the source checkout's `plan_checks.py` with comparable costs and active assignments. Prefer batches that can bring more original lines to review per unit of effort. Retain successful observations independently when another case fails. After each batch measure the actual new coverage and accepted line count. If neither improves, change the next experiment or audit the existing evidence. Preserve the original acceptance rules and denominator.

## Qualify, update and resume

For a failing group, [select a reproducer or the union of failed cases](../../docs/workflow.md#focus-a-verification-run). Keep all steps of each selected case and build only the requested targets. Preserve the primary failures and keep optional diagnostics separate. Mark focused evidence explicitly, even if every case failed. Recheck the full affected matrix before acceptance.

When reference builds disagree, isolate provider, compiler and source changes. [Trace the first undefined read](../../docs/workflow.md#undefined-reference-behavior) before assigning a cause. Preserve all defined operations and earlier errors. Check for a safe stop before changing state or truncating a file. Verify the defined prefix and any repaired reference separately.

Use `summarize_cases` to report agreement across all configurations of each reference. Retain raw failures, evidence and the original denominator. Mark changed build conditions as `alternate` and repaired source as `modified`. Neither can replace the primary result. Apply the consumer's release policy to explicitly verified scope. State each remaining limit and never count an undefined result as a match.

[Separate queue wait and execution time](../../docs/performance.md#time-a-correction-cycle) when throughput drops. Batch compatible checks and retain completed observations during long runs. Report which inputs and configurations ran. Commit and publish each independently ready group promptly under the consumer's authorized procedure. Keep unresolved changes out of those commits.

When several groups need the same build, use [batch preparation](../../docs/regeneration.md#prepare-checks-together) with separate run directories. For a Rust-only change, [check original artifacts](../../docs/runs.md) before rebuilding. Keep the current Rust execution and independent comparison. For two saved candidates, use `compare-runs` on complete records. Matching failures remain failures.

For a long batch, [checkpoint each comparison](../../docs/workflow.md#recover-an-interrupted-comparison) as it finishes. Retain case identities and failed observations. After an interruption, recover the missing and failed cases from the original registry. A shared prefix of matching iterations helps diagnosis but leaves the rest of the calculation unverified.

Run the original and Rust independently on the same inputs. Confirm normal exit, dimensions, event order, units, convergence, iteration counts and retained values. Apply [the numerical contract](../../docs/contracts.md) only to paired finite fields with the project's exact rule. Keep bitwise obligations and undefined behavior separate. Preserve the first difference, including the case, index and operands. Never relax a criterion to advance a progress counter.

Run `python3 -m port2rust assess assessment.json` on the complete plan and one recorded attempt per stage. Inspect stale keys, product differences, missing or repeated cases, failed declarations and blocked prerequisites. Recompare intact observations only when their key and prerequisites still match. Otherwise repeat the affected run. Resume independent work while a dependency remains unresolved.

Update the native map once for the supported scope. Use `inventory` to check original counts and any line denominator. Keep partial, mapped, whole-unit and executable claims distinct. Report the checked revisions, configurations, counts, unresolved difference and next affected caller. Keep raw intermediates and logs outside distributed files.
