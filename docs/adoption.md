# Adoption plan

## Dependency boundary

Use the [offline setup and release contract](dependency.md) for project tools. The shared scheduler, case coverage and progress tally also support existing runners without requiring a second orchestration layer.

Use a small Python library for development. Both consumers already coordinate their checks in Python. A function call per value avoids process startup and serialization in the innermost comparison. Maintain Python 3.10 compatibility for the first shared module and test it on the versions used by both adapters. A consumer may still require a newer interpreter.

The `port2rust` package provides comparison, inventory, binding and workflow checks, [planning and assessment](planning.md) and [regeneration through an adapter](regeneration.md). Adopt each interface independently in a consumer after checking compatibility. The core takes values and returns results. It should neither discover repositories nor run compilers, write files, contact a service, interpret project configuration or publish results.

Deliver one immutable, pure-Python archive per release. Each consumer records its own release version, archive digest and supported contract version beside its existing development dependencies. Prepare the archive once in the development environment. The adapter checks the digest before loading the package from the explicit archive path, including in isolated Python mode. Check the imported module origin to reject shadowing. A missing or mismatched archive stops the affected check with a diagnostic. Avoid a silent fallback to a bundled copy, an ambient installation or the latest branch. Ordinary builds, solver runs and unrelated checks must work without the archive.

The archive contains the shared package only. It has no reverse dependency on either port. Keep support for offline machines. Never fetch a tool during a comparison. An upgrade is a reviewed change of a consumer's pin, independent of when another consumer upgrades.

## Current consumers

The first adopters use the [0.2.0 source revision](https://github.com/cohsh/port2rust/tree/3392890e471910055e6f8a13eebe545bb19eeac3) with contract 1. Their dependency declarations contain an archive identity and one call to the loader. All archive construction, origin checks and version checks live here. Each consumer can move to another reviewed pin independently.

| Project | Shared operation | Project-owned work |
| --- | --- | --- |
| [OpenMX](https://github.com/cohsh/openmx-rs/tree/e7b46459207a3f80b49fe163b87dc57bb18240e4/tools) | `compare_f64`, `decode_f64`, `tally`, `connect_ready` | Stream structure, first difference, convergence, translation recipes, source ordering, connector contents, native status and chart |
| [QE](https://github.com/cohsh/qe-rs/tree/f4c79170498f5faef7e9a4451d8833f32dca8d6f/tools) | `compare_f64`, binary64 conversion, `tally`, `case_coverage` | Reference domains, exceptional values, untouched cells, probe configurations, native inventory and program support |

Their original evaluators for these operations have been removed. The integrations use the shared operations inside existing project runners. The richer whole-project planning and assessment interfaces remain available separately. Language-specific declaration resolution and the decision to grant a verification scope remain with the port. A dependency update alone changes no porting status.

## Ownership and order of extraction

| Step | OpenMX owner | QE owner | Extract only |
| --- | --- | --- | --- |
| 1. Scalar comparison | `tools/compare_scf.py`, `_Comparison.value` | `tools/oracle.py`, `finite_match` | Word decoding, finite error, explicit zero and bound rules |
| 2. Inventory | `tools/update_progress.py`, `group_units` and `summarize` | `tools/port_status.py`, `read_map` and summaries | Normalized mapping checks and counts |
| 3. Name checks | `tools/identifier_audit.py` | `tools/check_upstream_names.py` | Checking an already resolved original binding |
| 4. Evidence, if warranted | `tools/regression.py` | `tools/verify.py` | Completeness of a declared set of cases and their revision identities |

Each extraction replaces the corresponding logic at its old call site. Keep entry points and return types stable. Do not ship an alternative evaluator selected by a flag. Compare with a pinned prior release during migration, then keep the synthetic vectors and project regressions.

### Step 1. Preserve observable behavior

- OpenMX owns stream order, field and event identity, iteration checks, shape, units and diagnostics. Pass the two raw words to `compare_f64` with `absolute_relative` and `exact_zero=False`. Keep its invalid-input and first-difference errors, field index, count of observations and maximum error. Retain independent checks of the requested run length.
- QE owns test generation, domain classification, retained cells, exceptional values and bitwise obligations. Adapt `finite_match` with `scaled` and its existing `exact_zero` setting. Preserve the boolean and raw error pair. Cover the ordinary smearing case and the strict zero checks in the PZ and PBE correlation drivers. Leave unrelated comparison rules alone.
- Execute the numeric vectors against the proposed interface. Exercise both old and new call sites with the same supported inputs in separate runs. Confirm verdicts, finite error bits, non-finite classification and failure positions. Check signed zeros, last-bit boundaries and error overflow. Reuse the existing consumer regression suites. A new rejection of an invalid parameter is a contract change to disclose, never a silent compatibility claim.
- Check the cost of a representative long comparison and peak memory. Keep the reader streaming. If per-value overhead is significant, reuse the prepared rule across records and measure again before adding any additional interface.
- Confirm an ordinary offline build without this tool and an isolated verification run with the selected archive. Test a wrong digest and a missing artifact. Require the same inputs and profiles for the old and new comparisons.

### Step 2. Preserve both denominators

| Native state | Normalized mapping |
| --- | --- |
| OpenMX `differential_verified` | `complete` and `unit` for the documented scope |
| OpenMX `ported_unverified` | `complete` and `none` |
| OpenMX `partially_ported` | `partial` and `none` unless separate evidence supports a narrower check |
| OpenMX `unported` | No mapping |
| QE `numerically_validated` | `unspecified` and `mapped` |
| QE `partially_numerically_validated` or `partially_validated` | `unspecified` and `subset` |
| QE `implemented` | `unspecified` and `none` |

OpenMX retains its TSV reader, repeated-row consistency checks, line weights and chart. QE retains its lock checks, blob identities, source categories, routines, target list and table formatter. Keep native states available for presentation. Require identical counts by state and group, unchanged output for a fixed inventory date and unchanged support declarations. Do not create a second persistent inventory.

### Step 3. Match declarations after parsing

The OpenMX frontend understands preprocessing variants, symbol ownership, generated helpers and restored scopes. QE handles Fortran declarations, calling conventions and C interfaces. Keep those frontends in place. Pass declaration IDs, exact original spellings, observed names, categories and permitted exceptions into the shared check. Retain richer findings in each adapter. Test the same spelling in different scopes and same-scope collisions. Revisit any pinned helper digests in the consumer as part of the reviewed change.

### Step 4. Extract only demonstrated overlap

Use the [workflow](workflow.md) to compare plans and observations. Keep the OpenMX translator, C2Rust patch, OpenMP reconstruction and connector rules in OpenMX. Keep QE's signature inspection, language and array handling, program graph and numerical probes in QE. Treat byte reproduction and physical agreement as separate obligations. Do not require a generator for handwritten routines.

## Release, rollback and public material

1. Prove compatibility for one operation in both consumers, with a fixed candidate archive. Record what was actually checked. If a consumer fails, retain its prior implementation while resolving the difference. Do not relax an acceptance criterion to ship the extraction.
2. After distribution is authorized, publish the exact reviewed artifact and its digest. Each port adopts it independently. For a regression revert that port's adapter and pin together to the last compatible revision. Rerun affected checks before restoring claims.
3. Keep project-specific skills next to their commands. A shared guide can document the public contract and examples once. Links in a port should target its adopted version. An agent is optional.
4. Review provenance, attribution and redistribution terms for every extracted file before including it. Keep original notices where required. The design references public behavior. It does not confer permission to copy a translator, patch, test corpus or original distribution.
5. Construct public summaries from explicitly selected fields. Use relative source paths, released revisions, counts, configurations and comparison policies where appropriate. Exclude machine identities, accounts, absolute paths, command lines, environment dumps, raw diagnostics and unapproved data. A passed comparison has no publication authority.
