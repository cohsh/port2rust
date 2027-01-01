# Reuse the original and compare saved runs

An original executable, its per-case observations and a verdict comparing it with Rust have different lifetimes. Projects own their artifacts and verify them locally. The core checks normalized identities. It never opens a saved binary or executes a stored command.

## Separate the original side

Add an optional `reference` object to a [group](planning.md). Both fields must be immutable identities supplied by the project.

- `build` covers the original recipe, compiler, options, linked libraries, build environment and observer objects.
- `run` covers the reference runner, execution environment, input names and contents, required data, step counts and parallel settings. Include the effective values even when a setting also appears in the candidate configuration.

The plan adds `reference_build` and `reference_observation` to the group keys. The build includes the original sources. The observation includes the build, run identity and ordered cases. Both follow the corresponding prerequisite keys. For a prerequisite without separate reference metadata, the full prerequisite observation identity is used conservatively. Existing groups without this option retain their key format.

The project records the build key as `build` and the actual executable digest as `binary`. To retain observations, also record the observation key as `observation` and a map of required case IDs to content identities as `outputs`. Each identity covers the complete original artifacts for that case. Retain observations only after confirming normal exit, complete input and output records and any project-specific requirements. A failed Rust comparison can still have a valid original.

For [undefined reference behavior](workflow.md#undefined-reference-behavior), retain the raw output as evidence of the issue. Omit the observation receipt for the affected group. A digest only identifies bytes. It cannot make an undefined result a valid numerical reference. Saved runs with an annotated boundary, a focused selection or a nonprimary reference are `incomparable`.

Inside the verification adapter, recheck the files and pass their newly computed identities to the shared decision.

```python
from port2rust import reference_reuse

reuse = reference_reuse(group, receipt, binary=binary_digest, observations=observed_digests)
```

| Result | Next action |
| --- | --- |
| `none` | Rebuild the original and collect fresh observations. |
| `build` | Use the checked executable and collect fresh observations. |
| `observations` | Use the verified original observations. Run and check the current candidate. |

Omit `observations` when only the executable is available. A missing receipt requires a fresh run. Never substitute saved digests for measurements. Keep artifacts immutable, check copied bytes and use fresh working directories. For a clean reproduction check, rebuild both sides. A changed comparison policy alone follows the [recomparison path](regeneration.md#resume-a-complete-workflow).

## Compare two candidates without rebuilding

Supply `base` and `current`, each containing the complete `project` and `evidence` accepted by [assess](planning.md#assess-recorded-work). Use `compare_runs(base, current)` or `python3 -m port2rust compare-runs pair.json`. Both plans must include reference metadata. Include `results` in each verification record, mapping every required case to its independently validated result identity. Cover numeric words, units, shapes, diagnostics and other relevant observations. Exclude timing, temporary locations and candidate revision labels. Verify native report digests, prerequisites, exit status and agreement with summaries before exporting.

The comparison considers the union of groups. A missing group, absent result identities, stale evidence, unresolved declarations, failed reproduction or different reference, configuration or policy makes a group `incomparable`. An outcome or result change gives `changed` and the differing case IDs. Matching failures give `unchanged_failure`. Only `unchanged` for every group and two independently ready assessments yield success. A valid nonpassing pair exits 1. Malformed records exit 2. Use [the tests](../tests/test_runs.py) for synthetic pairs.
