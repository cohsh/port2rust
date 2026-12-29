# Development plan

## Starting point

The [consumer survey](survey.md) identifies two adoption paths. OpenMX already translates connected groups. QE inspects declarations and builds comparisons around handwritten bodies. The first Port2Rust interfaces compare binary64 values, count originals, audit resolved names and evaluate one group. They accept facts supplied by a project. In particular, the original workflow caller has to decide if a run is current.

## Priorities and acceptance tests

| Order | Deliverable | Acceptance test |
| --- | --- | --- |
| 1 | Plan from resolved dependencies, original identities, ordered variants, rule revisions and output ownership. Expose a Python API and JSON command. | A shared rule or included header selects all affected groups and downstream callers. Preserve request order, show parallel work, reject cycles and competing owners, and leave unrelated groups alone. |
| 2 | Bind regeneration, independent observations and comparison policy to reproducible identities. Feed evidence back to the existing workflow evaluator. | Two variants join into one file. A header supplies another output. Stale, missing, extra or repeated evidence cannot pass. A policy change permits comparison of retained observations but invalidates the prior verdict. A failed prerequisite blocks integration. |
| 3 | Automate comparison of regenerated groups through a project adapter. Document an agent workflow for C and Fortran with a small end-to-end example. | Exercise a deterministic generator and connector on synthetic inputs. Detect a failed request, wrong bytes, incomplete output and changed inputs without writing to the checkout. A handwritten group bypasses generation and still needs name and numerical evidence. |
| 4 | Connect each consumer to one pinned package using the [adoption sequence](adoption.md). | Reproduce existing verdicts, names, counts and failure locations against the pinned predecessor before replacing each call site. Run the original consumer regressions and test offline use. Keep one production owner for each migrated operation. |
| 5 | Export complete plans from the native planners and expand automation at proven language boundaries. | Check broad and narrow selections, indirect dependencies, actual frontend options and original-to-output coverage. Compare the full OpenMX selection with its native plan. Test QE partial mappings, unresolved interfaces and all required build pairs. |
| 6 | Extend translation only where an independent test can qualify it. | Start with bounded declaration forms and scalar reference drivers. Require explicit kinds, ABI, extents, alias assumptions and side effects. Reject unsupported syntax with a source location. Exercise generated and handwritten routines from a real caller and compare all defined outputs. |

## Integration checkpoints

- For OpenMX, export the effective target after native selector expansion. Track each shared helper, connector, compiler patch, tool receipt and variant. Retain source-specific tests and compare the resulting Rust with the checked-in files before independent runs. Require both conditional branches and the direct header output. Never use a write run as final evidence.
- For QE, resolve module, interface and configuration before accepting an edge or binding. Keep separate records for incomplete routines, unchanged cells and unsupported branches. Compare per-driver results before projecting them onto the mapped scope. Keep a known discrepancy as a failing comparison under the same conditions.
- For both, generate normalized records from the authoritative source map at run time. Do not maintain an additional inventory. Delegate shared calculations to Port2Rust and remove superseded implementations in the same consumer change. Keep an independent original program for validation.
- Record test inputs, revisions and claims separately. A consistent plan does not prove execution. Reproducibility does not establish numerical agreement. Passing a matrix does not certify the untested parts of a file or a complete executable.

The delivery boundary for the initial milestones is this repository. Integration requires consumer-specific changes and checks. No package publication or changes to consumer pins are implied by a Port2Rust branch update.
