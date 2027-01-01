# From source selection to evidence

Use the OpenMX regeneration process as the model for **generated** Rust. The module split in [source_graph](https://github.com/cohsh/openmx-rs/tree/main/tools/source_graph) separates planning, translation, connection and comparison. Apply the same ownership rules to handwritten Rust, with generation explicitly inapplicable. Carry over the expected comparison matrix from [QE verification](https://github.com/cohsh/qe-rs/blob/main/tools/verify.py).

## Plan a connected change

Choose an observable, a caller and a reproducible input. Describe the smallest group of original units and dependencies that can change that observable. Resolve ownership before assigning work.

| Object | Identity and invariants |
| --- | --- |
| Original unit | Pinned distribution or revision, relative path and content identity. Headers and included sources contribute to the dependency set. |
| Translation request | Unit, frontend, preprocessing options and variant. Distinct configurations of one file remain distinct requests. |
| Output group | Ordered requests, connector, rule revision, expected output paths and one owner. Multiple requests may intentionally contribute to one output. |
| Comparison case | Input identity, observable, configuration and comparison rule revision. Declare the required cases before execution. |
| Evidence | Exact plan, selected source and Rust identities, tool versions, case identity, result and scope. |

When selecting a single output, expand it to its owning group. Include other groups only if their dependencies changed. Reject missing dependencies, cycles between groups and competing writers. Resolve internal cycles within one group. Preserve the declared order whenever symbol ownership depends on it. Two independent groups can be prepared concurrently. One integration step owns the shared module registrations, build settings and inventory.

For example, preprocessing a source twice can produce two intermediate files that a connector joins into one Rust file. Both requests must succeed. Count the original once, compare the joined output once, and test the behavior of each supported configuration. A successful run of one variant cannot verify the other.

## Generate, compare, correct

1. Check source identities and the selected toolchain before translating. Keep the reference inputs unchanged. A toolchain mismatch gives an unresolved reproduction result.
2. Generate the complete output group in a fresh location. Compare the exact set of paths and the bytes of each expected output. Report missing, unexpected and differing files separately. Keep diagnostics and intermediate files outside the distribution.
3. For an unexplained difference, identify the earliest stage that diverges. Add a small reproducer and fix the owning rule. Avoid edits that disappear at regeneration. The default comparison must never modify checked-in files.
4. For an intentional change, review the whole group, keep a recovery point and update through the project's writer. If interrupted, verify every affected file before resuming. Regenerate again in a fresh location and require a clean comparison.
5. Run declaration checks and independent numerical comparisons for affected paths. A clean generation diff establishes reproducibility only. An unchanged output with a changed input, rule or toolchain still needs the relevant provenance checks.

Handwritten files declare their owner and original bindings directly. A signature proposal from a language inspector is insufficient to classify a body as generated or implemented. Mixed groups must declare ownership per output. Never overwrite handwritten code during regeneration.

## Focus a verification run

Keep the original case registry for acceptance. Use `select_cases(required, only=["single"])` to isolate the first difference, or pass a checked previous attempt as `retry`. Use `interrupted` to recover missing work as described below. Omit all selectors for normal execution. The [command example](../examples/select-cases.json) runs with `python3 -m port2rust select-cases examples/select-cases.json`.

```python
import json
from pathlib import Path
from port2rust import select_cases, select_targets

request = json.loads(Path("examples/select-cases.json").read_bytes())
selection = select_cases(**request)
assert selection == {"cases": ["empty", "batch"], "focused": True}
steps = {"empty": ["read"], "single": ["solve"], "batch": ["read", "convert", "read"]}
requests = (target for case in selection["cases"] for target in steps[case])
assert select_targets(["read", "solve", "convert"], requests) == ["read", "convert"]
```

The adapter verifies the program and revision of the previous report and extracts only the primary comparisons. Supply the expected configurations and input names from the recorded plan independently of the observed rows. A previous focused attempt may cover a subset of the current registry. The previous report supplies names only. Run the selected inputs on both sides and retain the old failure record separately.

* `required`, `only` and `retry.cases` are nonempty arrays of unique, printable, nonblank case names. Conflicting selectors, an unknown name or a retry with no unresolved cases raise `ValueError`. The CLI reports invalid requests with exit code 2.
* Each run pairs one configuration ID with an array of observations. Use string IDs in JSON. Python also accepts integer and tuple configuration IDs as in [execution coverage](contracts.md#execution-coverage). Every planned configuration must occur once and report every planned input once. A failure or a [documented undefined reference](#undefined-reference-behavior) in any configuration selects that input once in current registry order.
* `select_targets(available, requests)` takes an ordered list of unique target names and an iterable of requests. It rejects empty or unknown selections. Compile the returned targets once per compatible build configuration. Execute every original step, including repeated calls to the same program.
* Explicit selection always sets `focused`, even when every case is selected. Copy it to the group for `evaluate` or the verification record for `assess`. A focused comparison remains incomplete and cannot establish readiness or certify a saved run. Keep diagnostics separate from the full attempt. The CLI's successful selection only means a plan was produced.

## Recover an interrupted comparison

A worker can finish the second input while the first one is still running. Use `run_cases` to save each finished result immediately. The callback runs on the calling thread and receives a zero-based position and an independent copy of the result. Simultaneous completions can arrive in either order. The returned list follows the original input order.

```python
import json
from port2rust import run_cases

def compare_batch(cases, compare, stream, workers):
    def save(index, result):
        print(json.dumps([index, result]), file=stream, flush=True)

    return run_cases(cases, compare, workers=workers, checkpoint=save)
```

Open a new, private stream for each attempt on storage that survives the allocation. Keep the expected case list, input identities, configuration and executable digests alongside it. Return an explicit failing result for a scientific mismatch. Exceptions from the work or the writer abort the call. Already written results remain available for diagnosis. Keep large outputs separately and return compact records.

After confirming the attempt and its inputs, pass the original plan and recorded outcomes to `select_cases`. The `select-cases` command accepts the same fields.

```python
from port2rust import select_cases

required = ["slow", "fast", "failed"]
record = dict(cases=required, configurations=["base"],
              runs=[["base", [["fast", "pass"], ["failed", "fail"]]]])
assert select_cases(required, interrupted=record) == {
    "cases": ["slow", "failed"], "focused": True
}
```

Supply exactly one of `only`, `retry` and `interrupted` for a focused selection. The interrupted record requires the full registry and a nonempty list of expected configurations. Missing observations and failures in any configuration select the case. A missing configuration selects every case. Duplicate or unexpected records are errors. The ordinary `retry` selector still requires complete observations. Neither selector grants verification credit. Use the complete matrix and the original acceptance rules to certify a group.

## Undefined reference behavior

An optimizer-dependent difference can come from a reduction order, a compiler transformation or a program error. Preserve the original failures. Check the same input bytes and record the first differing call, branch or iteration. Trace the value back to the last defined write on that path. Require source evidence before classifying a read as undefined. A changing number, a nonfinite value or two disagreeing builds alone cannot establish the cause.

1. Preserve the primary reference, build flags, providers, inputs, outputs and tolerances. Vary one condition at a time where possible. A change in optimization or provider on unchanged source is an `alternate` comparison. A source repair, including assigning a missing result, requires a `modified` reference and a record of the patch. Keep historical tables separate from fresh calculations.
2. Compare all defined outputs up to the first invalid read. Test the affected operation independently with fully defined inputs. For a lossy format conversion, check the intermediate file and a direct conversion from the original data. For an undefined response, verify the ground state separately. Keep the original input in the full matrix.
3. In Rust, track whether storage has a value. Check it in the original access order. Report an earlier defined error before a later undefined read. Reject missing data before irreversible actions such as truncating an output file. Test the exit, diagnostic, absence of a new output and preservation of existing data. Never synthesize missing values from zeros, a previous result or one compiler's memory contents.

### Record a comparison

Ordinary observations remain `[case, "pass"]` or `[case, "fail"]`. Append a third field when the reference reads undefined storage. Keep the raw outcome even when the two values happened to compare equal. If no meaningful comparison could be made at that boundary, use `"undefined"` with the evidence record. An absent run remains missing.

```json
["write", "undefined", {
  "undefined": "export reads an unassigned coefficient",
  "evidence": "writer-revision-2:51",
  "checks": {"defined_prefix": "pass", "preserves_existing_file": "pass"}
}]
```

All three detail fields are required. Use a nonempty description and a stable reference to evidence verified by the adapter. The library validates the record structure. It cannot infer definedness from the output bytes. The `checks` object maps independent checks to `pass` or `fail`. An empty object records no checks. A failed check counts as a failure. Passing checks establish only the stated properties.

Run `python3 -m port2rust summarize-cases examples/summarize-cases.json` or call `summarize_cases(**record)` on the same [matrix](../examples/summarize-cases.json) used for retries. Supply the planned `cases` and `configurations` independently of `runs`. Missing, duplicate or unexpected observations or configurations are invalid. Keep separate records for each `reference_kind` (`primary` by default, `alternate` or `modified`). Mark a selected run with `focused: true`.

The example matches one of three cases. `matched` requires agreement in every configuration of that record. `failed` and `undefined` can overlap. Their union `unresolved` counts each case once. `boundaries` retains the configuration, raw outcome, evidence and independent checks. Only a complete, unfocused primary matrix with no unresolved cases can set `passed` and return exit code 0. The example exits with code 1.

Carry the observations, `focused` and `reference_kind` into `evaluate` or the corresponding verification record in `assess`. A documented undefined read blocks eligibility even if the raw comparison passed. A failed check remains a failure in a current primary run. Saved comparisons involving these boundaries are incomparable.

Independent groups remain available for review and integration. Follow the consumer's release policy. If the project permits a limited release, report the primary results, additional comparisons, denominators and remaining restrictions separately. Keep the affected group incomplete.

## Evaluate independent claims

An observation key binds raw outputs to the input set, relevant source and target contents, dependency revisions, observer, build flags and configuration. A verdict key additionally binds the observation to the comparison policy and tool revision. Reuse an observation only when all of its inputs still match. A change in presentation alone does not invalidate a calculation. Keep failed observations and diagnostics distinguishable from accepted runs.

The project supplies the required comparison keys and the observed results for one run. Each key is unique in the plan. Compare **multiplicities** before accepting results. Reject an empty plan, missing, unexpected or repeated observations, failed checks and observations without the required outputs. Keep planned cases in the denominator if a reference defect is discovered. Optional diagnostics cannot satisfy a missing defined case. An explicit retry creates a new observation for a new attempt, never a second vote for the same key.

Pass one group to `port2rust.evaluate(group)`. [Workflow examples](../contracts/workflow.json) model a single output group and one selected run. Apply each case's `replace` fields to a fresh shallow copy of `base`. Each replacement value replaces the entire previous field. The ordered `requests` and `completed` lists must agree. Compare output path sets before comparing content identities. `current_run` represents a previously checked run identity. Each observed pair contains a required key and an outcome. The samples use three fields.

- `reproduction` is `match`, `different`, `incomplete` or `not_applicable`. Missing requests or an unexpected output set take priority over a byte mismatch.
- `comparison` is `pass`, `fail` or `incomplete`. Check the run identity and exact case counts before evaluating pass or fail.
- `eligible` is true only when reproduction is `match` or `not_applicable`, comparison is `pass` and declarations are `pass`. It means the group can be considered for integration. No executable, full unit or distribution is certified by this flag.

An executable claim additionally needs a tested entry point, input and output handling, and restart behavior where applicable. Keep the supported build and execution modes explicit.

## Example impact of a change

A changed macro configuration invalidates its request, the shared output group and dependent checks. It does not invalidate unrelated functions. A changed tolerance invalidates the comparison verdict. If both raw outputs and their observation keys are unchanged, the original observations can be compared again. If the original observations are missing, mark the comparison incomplete and repeat the affected case.
