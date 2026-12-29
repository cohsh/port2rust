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

The driver checks the selected plan before and after generation, calls the frontend in declared order, skips direct products during translation and skips handwritten groups entirely. It hashes final bytes once per path. It never edits the expected identities. The project must provide a stable snapshot throughout execution. Endpoint checks cannot detect a transient modification that was reversed.

`regenerate` returns generation evidence. A successful call means the stages returned. Inspect `assess` for the actual outcome. `products` separates missing, unexpected and different files. `cases` reports missing, unexpected, repeated and failed comparisons. An incomplete set takes precedence over content differences. Even a perfect match needs declaration and numerical verification before integration.

For a partial run, replace only the affected generation records in the evidence for the full project. Keep the keys attached to existing verification results. Recheck stale records and failures before updating any inventory. See the [in-memory adapter and tests](../tests/test_regeneration.py) for a synthetic example of the complete call sequence.
