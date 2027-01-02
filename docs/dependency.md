# Use Port2Rust as a pinned development dependency

The source release supplies one trusted bootstrap and one reproducible ZIP of Python modules and the MIT license. The consumer supplies the release, SHA-256 of the ZIP and contract revision. No network access or installer is needed when a check runs. A normal Cargo build and the compiled application remain independent of this library.

## Prepare the tool interpreter

Obtain the exact Port2Rust source revision named by the consumer. Use a trusted, unmodified source tree with the published line endings. Run the installer from its root. The bootstrap is part of that trusted source. The archive digest covers the library and license.

Use an existing dedicated virtual environment for this dependency set or create one once. Use a Python version supported by every consumer sharing it. For example, with Python 3.12 and an absolute path in `TOOLS_ENV`, create a new environment with

```sh
python3.12 -m venv --without-pip "$TOOLS_ENV"
```

Set `PIN` from the consumer's reviewed dependency declaration. Do not compute it from the installation candidate. From the matching Port2Rust root, run

```sh
"$TOOLS_ENV/bin/python3" -IB port2rust_runtime.py --install "$PIN"
. "$TOOLS_ENV/bin/activate"
```

Use the environment's Python for all porting commands, including child processes and tests. Repeat preparation on a different machine using the same reviewed sources. The loader does not depend on the current working directory or `PYTHONPATH`. Keep the environment outside every consumer checkout. Never commit the generated ZIP, virtual environment or local paths.

## Declare and check the dependency

Each consumer owns a short declaration, for example in `tools/port2rust_pin.py`. The pin for release 0.3.7 is

```python
from port2rust_runtime import require

PIN = "ac308fd778954f106f14614f35ebbaebeddae5a51cd607cbcf942d15f0236f94"
core = require("0.3.7", PIN, contract=1)
```

Use the resulting module directly. The bootstrap selects the archive next to itself by digest, checks the bytes before import and verifies loaded module origins, version and contract. A missing loader, wrong or missing archive, shadowing or an incompatible contract stops the check. No local implementation or unpinned installation takes over. Keep the interpreter, bootstrap and directory trusted and unchanged during a run.

The installer refuses global installation and conflicting files. The same bootstrap can hold multiple reviewed archives side by side. Use separate interpreter processes for different pins. If the bootstrap itself changes, prepare a compatible tool environment and retain the previous one until migration is verified.

## Upgrade and roll back

[Register each consumer](feedback.md) when adopting Port2Rust. Use the same release procedure when returning shared improvements and updating pins.

From a reviewed release, run `python3 -IB port2rust_runtime.py` without arguments to report the proposed digest. Review changes to the code, contract and notices before changing a consumer pin. Compare the earlier and current tools on identical inputs. Test missing and mismatched archives, isolated imports, progress denominators and failure cases. Roll back the consumer adapter and its pin together.

## API for existing runners

For an optional investigation order, pass `triage={}` to [`pending`](planning.md#prioritize-investigations). The two-argument call keeps its original response. Store investigation notes separately from the evidence used by `assess` and `advance`.

- `encode_f64` and `decode_f64` convert binary64 words without a decimal round trip. Use [the existing rules](contracts.md) and `compare_f64` for decisions.
- `tally(rows)` consumes pairs of a hashable bucket and a nonnegative integer weight. It returns each bucket's row count and sum of weights. Group repeated source mappings in the native inventory first.
- `case_coverage(required, observed)` accepts iterable case IDs, including tuples. Its `complete` flag requires a nonempty exact match with no duplicates. It reports missing, unexpected and repeated IDs as sets. Native drivers remain responsible for output validity.
- [`select_cases` and `select_targets`](workflow.md#focus-a-verification-run) plan a diagnostic run and the executables to build. Pass the returned `focused` flag through to verification records and keep the original requirements intact.
- [`summarize_cases`](workflow.md#undefined-reference-behavior) checks one complete comparison matrix. It preserves the original verdict and independent checks at an undefined read. Keep each reference build policy in a separate record.
- [`execution_coverage(required, cases)`](contracts.md#execution-coverage) combines reached item IDs across comparisons for one unit. It separates missing items, items reached only in failures and failed cases. It leaves source status decisions to the adapter.
- [`run_cases(items, run, workers=1, checkpoint=None)`](workflow.md#recover-an-interrupted-comparison) saves individual observations through a project callback and returns the ordered results.
- `connect_ready(requests, work, translate, connect, workers=1)` takes a mapping of targets to nonempty request sequences and an ordered iterable of target and request pairs. Request IDs must be hashable and cannot be null. The function checks exact coverage before executing. `translate(target, request)` writes intermediate artifacts in the project's workspace and raises on failure. `connect(target)` consumes them once ready. Results follow target declaration order. It shares the scheduler used by the [in-memory interface](regeneration.md).
