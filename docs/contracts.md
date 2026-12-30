# API contracts

These contracts describe small library functions. A project reads its own formats, calls the functions and translates their results back into its current diagnostics. The JSON files are versioned examples of inputs and expected outcomes. JSON serialization is unnecessary on a per-value production path.

Each fixture has a format version and a list of cases with unique IDs. For inventories, bindings and call arities, the string `invalid` denotes a validation error before any result is returned.

## 1. Numeric comparison

Use `Rule("absolute_relative", atol=a, rtol=b)` or `Rule("scaled", tolerance=t)` and pass the result to the comparison function.

```python
compare_f64(reference_bits, candidate_bits, *, rule, exact_zero) -> Comparison
```

Each input word is an unsigned 64-bit integer holding the bits of an IEEE binary64 value. Booleans and out-of-range integers are invalid. The reference is always the original program. An adapter must check observable identity, index, shape, units and configuration before pairing values. The function holds no state between calls.

Choose the rule once per field or group. There is no implicit tolerance. A rule has exactly the parameters in one row of the following table. All parameters must be finite and nonnegative.

| Rule | Parameters | Binary64 evaluation of the allowed error |
| --- | --- | --- |
| `absolute_relative` | `atol`, `rtol` | `atol + (rtol * abs(reference))` |
| `scaled` | `tolerance` | `tolerance * (1.0 + abs(reference))` |

Round after each operation to nearest, ties to even. Preserve subnormals. Do not fuse the multiply and add or redistribute factors. Rules operate on the original values in the same units. Set `exact_zero` explicitly to a boolean.

1. Reject invalid parameters, malformed words, unknown rules and extra parameters before comparing. Invalid calls raise `ValueError`.
2. Decode the words. Compute `error = abs(candidate - reference)`. A non-finite operand gives `nonfinite_input`. A non-finite error from finite operands gives `error_overflow`. Neither can pass. The unmodified error is available to the calling adapter.
3. If `exact_zero` is true and **either** operand compares equal to zero, require identical words. Return `match` or `zero_mismatch`. This distinguishes opposite signs of zero and also rejects a tiny nonzero value against zero.
4. Otherwise accept equality at the bound. Return `match` for `error <= bound` and `outside_tolerance` otherwise. An overflowing positive bound retains the original binary64 comparison behavior for finite errors. No infinity is accepted as an operand or parameter.

`Comparison` contains `status` and `error`. Only `match` passes. No aggregate statistic or later match can erase a failure. An application that expects a NaN, an unchanged memory cell or a bit pattern handles that requirement before invoking the finite comparator.

### Why two rules are necessary

Set `reference = 2^-53` and `t = 3 * 2^-42`. Take the candidate one representable number above `reference + t`. The error is exactly one representable number above `t`.

| Expression | Rounded bound as a binary64 word | Outcome |
| --- | --- | --- |
| `t + t * abs(reference)` | `3d68000000000001` | match |
| `t * (1 + abs(reference))` | `3d68000000000000` | outside tolerance |

The sum `1 + 2^-53` rounds to one. Replacing both rules with a single algebraically equivalent expression loses this distinction.

[Numeric vectors](../contracts/binary64.json) encode every operand, tolerance and finite error as 16 lowercase hexadecimal digits, most significant byte first. The fixture loader maps each rule name to a constructor and decodes its parameters to floats. A case with `invalid` expects `ValueError`. A null expected error means an invalid call or a non-finite error. Cases with a non-finite error also specify its class. Preserve the original integer words for signed-zero checks.

## 2. Source inventory and progress

`summarize(units, mappings)` consumes one pinned inventory at a time. A unit has a unique package-relative original path, an opaque revision-specific content identifier and an optional original line count. Paths use forward slashes. Reject absolute paths, backslashes and empty, dot or parent components. Treat case as significant. Reject duplicate units, missing identifiers and negative or nonintegral weights.

A mapping has an original path, the same content identifier, one or more distinct Rust paths, an implementation state and an evidence scope. Each consumer verifies files, source identities and origin metadata locally. It groups repeated rows for the same original before passing in a single mapping. Reject inconsistent rows, repeated mappings, unknown sources, stale identifiers and empty target lists. Multiple source files can legitimately refer to one Rust file. A source without a mapping is unstarted.

| Field | Values | Meaning |
| --- | --- | --- |
| `extent` | `partial`, `complete`, `unspecified` | How much of the original unit is implemented |
| `checked` | `none`, `subset`, `mapped`, `unit` | Scope covered by successful evidence for this revision and configuration |

Require `complete` for `unit` evidence. A successful check of all mapped routines alone cannot certify a whole source file. An adapter must retain incomplete, failed, stale and unsupported cases in its own records. Never upgrade an evidence scope on an empty comparison, an excluded failure or an unobserved branch. These examples exercise aggregation after evidence classification.

Return the named counts in [inventory cases](../contracts/inventory.json). `files` and `lines` each have `total`, `mapped` and `unit_checked`. Weight the sets by one and by the original line count respectively. If a line count is missing anywhere or total lines are zero, return null for the entire line measure. Missing weights never silently shrink the denominator. `checks` counts only mapped files, grouped by evidence scope. Empty inventories are invalid. Keep exact integers and let the consumer round percentages for display.

Executable support is a separate, explicitly tested claim. It requires a connected entry point and successful workflow evidence for the claimed configuration. No inventory result implies that a particular program runs.

### Execution coverage

Use `execution_coverage(required, cases)` for a single original unit at a fixed revision and build configuration. Supply the required static items independently of the runs. The adapter assigns stable IDs to the items it wants to check, such as a line number, a branch with a particular outcome or a function.

Each case is a triple `(case_id, passed, reached_ids)`. Set `passed` to an explicit boolean after checking execution and comparison. Include failed runs even when they produced no hit records. The three inputs `required`, `cases` and each `reached_ids` accept iterables, including generators. IDs can be integers, nonblank printable strings or nonempty tuples of IDs. Booleans and floats are invalid IDs. Duplicate static IDs or case IDs raise `ValueError`. Multiple visits to an item within a case or across cases count once.

```python
from port2rust import execution_coverage

required = [7, ("branch", 7, 0), ("branch", 7, 1), "finish"]
cases = [
    ("first", True, [7, ("branch", 7, 0)]),
    ("second", False, [7, ("branch", 7, 1)]),
]
report = execution_coverage(required, cases)
assert report["covered"] == {7, ("branch", 7, 0)}
assert report["failed_only"] == {("branch", 7, 1)}
assert report["unreached"] == {"finish"}
assert report["failed"] == {"second"}
assert not report["complete"]
```

The three sets `covered`, `failed_only` and `unreached` partition the required items. An item reached in a passing case stays in `covered` even if another case fails there. The set `failed` contains every failed case ID. The set `unexpected` contains all observed item IDs outside the required set.

`complete` requires a nonempty set of required items, a passing hit for every item, no failed case and no unexpected item. Check the planned case list separately with [`case_coverage`](dependency.md#api-for-existing-runners). The adapter still verifies source and run identities, declaration checks, observables and the implementation scope before recording any inventory change.

## 3. Identifier checks

`check_bindings(originals, bindings, *, approved)` accepts declarations after language-specific parsing. Each original has a unique opaque declaration ID, its exact source spelling and a category. An ID identifies one declaration in its defining scope and preprocessing configuration. A binding references the ID and supplies the Rust spelling, category and optional project-owned exception ID.

The fixtures use `id`, `spelling` and `category` for each declaration. An optional `exception` names an entry in the `approved` list. Return one finding per original, in input order. With no binding, report `missing`. Multiple bindings for a single declaration in this configuration give `ambiguous`. For one binding, a changed category gives `category_mismatch`. Otherwise compare the exact spelling. A spelling change with an explicitly approved exception ID gives `exception`, which must remain visible. Unapproved changes give `renamed`. Exact matches give `match`. Reject unknown IDs, duplicate originals, empty spellings and exceptions absent from the supplied approval set. The caller must ensure that an approval matches the declaration, variant and replacement spelling under review. The examples use a prefiltered approval set. An exception cannot repair a missing or ambiguous binding or a category mismatch.

[Binding cases](../contracts/bindings.json) include shadowed names and a case change. A Fortran adapter may use case-insensitive lookup to resolve a reference. Empty declaration sets yield no findings. Projects that require a nonempty audit must check coverage before accepting the result. The Fortran adapter must preserve declaration spelling for the audit. A C adapter must resolve the active macro configuration before declaring a binding. Generated helpers have their own project review and cannot satisfy missing originals. A matching name does not establish equivalent behavior.

## 4. Fixed-arity calls

Use `check_call_arity(declarations, calls)` before compiling generated callers that pass a fixed number of positional arguments. A missing argument can escape compilation when a caller has an implicit interface. The [command example](../examples/arity.json) uses the same records as the Python API.

Each declaration has a unique `id` and an `arity` giving its parameter count. Each call has its own unique site `id`, a `declaration` ID and an `arity` giving its actual argument count. Several sites may refer to one declaration. IDs are nonempty printable strings. Counts are nonnegative integers, including zero. Booleans are invalid.

The result contains the number of calls `checked` and a list of `mismatches` in call order. Each mismatch identifies the site and declaration and gives the `expected` and `actual` counts. Reject duplicate IDs within either list, unknown targets, empty call lists and malformed records. An invalid record anywhere in a batch invalidates the entire request. See the [contract cases](../contracts/arity.json).

The project adapter resolves declarations in the active language and build configuration. It must handle optional, named or variadic arguments separately. The project also checks coverage of the required procedures. A matching count alone cannot establish argument order, type, calling convention or numerical correctness.
