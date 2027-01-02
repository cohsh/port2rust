# Port2Rust

Port2Rust plans affected work and checks numerical results, source coverage and declaration names when porting scientific programs to Rust. It also checks whether a verification run covered every required case. The library and command line use Python 3.10 or later and have no runtime dependencies outside the standard library.

Port2Rust operates on project records. Its [regeneration API](docs/regeneration.md) can call a project’s own translator and connector. The project retains its language frontend, build process, solver, test inputs and acceptance criteria.

## Try it from the source directory

```sh
python3 -m port2rust compare examples/compare.json
python3 -m port2rust plan examples/plan.json
python3 -m port2rust select-cases examples/select-cases.json
python3 -m port2rust assess examples/assess.json
python3 -m port2rust inventory examples/inventory.json
python3 -m port2rust bindings examples/bindings.json
python3 -m port2rust arity examples/arity.json
python3 -m port2rust workflow examples/workflow.json
```

The first example compares 1.0 with the next larger binary64 value. Its absolute error equals the tolerance, so the result is

```json
{"status": "match", "error": "3cb0000000000000"}
```

Each command accepts a JSON file or reads standard input when the file is omitted. A valid plan, inventory or passing check exits with code 0. A comparison failure, unresolved binding or ineligible workflow exits with code 1 and prints the result. Invalid input or a usage error exits with code 2. To install the optional `port2rust` command in a development environment, run `python3 -m pip install .`.

| Command | Input example | Interpretation |
| --- | --- | --- |
| `compare` | [Binary64 words](examples/compare.json) | Compare two bit patterns with explicit rounding order and zero handling. |
| `compare-runs` | [Saved evidence](docs/runs.md) | Compare observations across two checked candidates and distinguish matching failures. |
| `plan` | [Rule change](examples/plan.json) | [Schedule](docs/planning.md) the affected output groups and compute evidence keys. |
| `assess` | [Recorded verification](examples/assess.json) | [Check evidence](docs/planning.md#assess-recorded-work) against the current plan and its prerequisites. |
| `pending` | [A blocked caller](examples/pending.json) | [Prioritize independent work](docs/planning.md#prioritize-investigations) and revisit a stalled discrepancy when conditions change. This example exits with code 1. |
| `select-cases` | [Two configurations](examples/select-cases.json) | [Choose inputs](docs/workflow.md#focus-a-verification-run) by name or rerun the union of failures across configurations. |
| `summarize-cases` | [An uninitialized radius](examples/summarize-cases.json) | [Count agreement](docs/workflow.md#undefined-reference-behavior) across all configurations. The example retains a failed comparison and exits with code 1. |
| `inventory` | [Two original files](examples/inventory.json) | One verified file out of two accounts for 80 of 100 original lines, even though it maps to two Rust files. |
| `bindings` | [One resolved declaration](examples/bindings.json) | Compare spelling and category by declaration ID. An approved spelling exception stays visible. |
| `arity` | [Two resolved calls](examples/arity.json) | Check the [number of positional arguments](docs/contracts.md#4-fixed-arity-calls) before building a caller. |
| `workflow` | [One handwritten group](examples/workflow.json) | Check regeneration where applicable and require an exact match between the planned and observed cases. |

## Resume a port

To choose among independent verification tasks, [order checks for review](docs/check-order.md) with `python3 -IB plan_checks.py examples/maintenance/plan-checks.json`. A check can contribute to several units. The planner accounts for the other checks each unit still needs.

If one discrepancy stops yielding new information, preserve the reproducer, first difference, hypotheses tested and next check. Use [`pending` with triage](docs/planning.md#prioritize-investigations) to see how many callers are waiting and which independent groups can proceed. A deferred failure still blocks its dependents and cannot earn verification credit.

Keep independently testable changes in separate output groups. Use `assess` to identify groups whose prerequisites and own checks passed. A failure in one group leaves independent groups available for integration under the project's release rules.

For a correction, [select a small set of inputs](docs/workflow.md#focus-a-verification-run) and build only their targets. A focused report cannot certify a full group. [Measure queue wait separately](docs/performance.md#time-a-correction-cycle) from the work inside an allocation.

Run `python3 -m port2rust pending assessment.json` on the current project and recorded evidence. It lists work that can start now and explains why other groups are blocked. Use `changed.paths` in the [plan](docs/planning.md) to find all owners of a mixed list of input and output paths, including those that occur in both roles. The [incremental driver](docs/regeneration.md#resume-a-complete-workflow) runs only missing or outdated stages through a trusted adapter. Independent requests and verification groups can use a shared worker pool.

For long batches, [save completed cases](docs/workflow.md#recover-an-interrupted-comparison) with `run_cases` and select missing or failed inputs with `select_cases(required, interrupted=record)`. Keep diagnostic retries separate from full verification.

## Use the Python API

```python
from port2rust import Rule, compare_f64

rule = Rule("absolute_relative", atol=2.0**-52, rtol=0.0)
result = compare_f64(0x3FF0000000000000, 0x3FF0000000000001,
                     rule=rule, exact_zero=True)
assert result.passed
assert result.error == 2.0**-52
```

Construct the rule once and reuse it across a stream of values. The JSON interface uses 16 lowercase hexadecimal digits for each binary64 word, including tolerances. The Python interface accepts integer words for the operands and numeric tolerances for the rule.

Use [`execution_coverage`](docs/contracts.md#execution-coverage) to find which lines, branches or functions still need a passing comparison. The report keeps failed cases visible even when another run reaches the same items.

When the original reads an uninitialized value, record the first invalid read, the source evidence and any independent safety checks. [Summarize the full input set](docs/workflow.md#undefined-reference-behavior) before reporting agreement. An accidental match, a safe stop or a successful run against a repaired reference cannot verify the original result.

The [API contracts](docs/contracts.md) explain why two mathematically equivalent expressions can give opposite verdicts near a rounding boundary. The [workflow guide](docs/workflow.md) covers generated and handwritten code, incomplete case matrices and reuse of evidence.

## Agent workflow

Use the optional [Port2Rust skill](skills/port2rust/SKILL.md) from this source tree. It connects the project planner and generation rules to independent verification and progress reporting. Keep the skill with the matching version of the repository so its relative links resolve. No agent or registration is required to use the package.

## Run the tests

```sh
python3 -m unittest discover -s tests
```

The suite uses [synthetic contract vectors](contracts) and runs the command examples. It needs no upstream checkout, credentials, network access or compiler.

The optional [throughput benchmark](docs/performance.md) measures planning and incremental execution with compiled C, Fortran and Rust fixtures.

## Development dependency

For offline use from another port, [prepare a pinned library](docs/dependency.md) in a trusted tool interpreter. The bootstrap works with isolated Python and verifies the archive before import. Use the consumer's declared digest.

When a port exposes a reusable improvement, follow the [feedback and release procedure](docs/feedback.md). Register each new consumer once. The offline checker identifies pending updates without touching running jobs or adding work to the numerical loop.

## Integration status

Read the [consumer survey](docs/survey.md) for the current translation and verification paths and the [development plan](docs/roadmap.md) for priorities and acceptance tests.

The development tools in [openmx-rs](https://github.com/cohsh/openmx-rs/blob/e7b46459207a3f80b49fe163b87dc57bb18240e4/tools/port2rust_pin.py) and [qe-rs](https://github.com/cohsh/qe-rs/blob/f4c79170498f5faef7e9a4451d8833f32dca8d6f/tools/port2rust_pin.py) first adopted the same Port2Rust 0.2.0 archive. Both use the library for binary64 checks and progress counts. OpenMX also uses the connector scheduler. QE uses the case coverage check. The [adoption plan](docs/adoption.md) lists the shared interfaces and the checks each project retains. Port2Rust itself needs neither consumer.

## License

[MIT](LICENSE)
