# Plan a change

Run `python3 -m port2rust plan examples/plan.json` or call `plan(project, changed=...)`. The [example](../examples/plan.json) changes a lowering rule. Its result has two waves, `[["field"], ["step"]]`. The first group joins two C variants and produces a separate file from a header. The second group owns the handwritten Rust port of a Fortran caller. The unrelated I/O group is absent. Omit `changed` for the whole project.

## Project record

Build the record from the project's native plan for one revision. Resolve conditional compilation, indirect calls, included files, module dependencies, linkage and shared storage first. The planner consumes confirmed edges. Record unresolved edges separately and withhold evidence for the affected scope.

- `sources` maps normalized package-relative source paths to pinned content identities. Include headers, generated inputs and dependency sources that affect the build. `rules` maps each reusable transformation or connector ID to one revision. Changing a shared rule requires changing its identity in just this map.
- `groups` is a nonempty array. Give each group a unique `id`, an array of prerequisite IDs in `depends`, and a nonempty `outputs` map of Rust paths to expected content identities. Each path belongs to one group. Group mutually dependent units under one owner. Split generated and handwritten outputs into separate groups.
- `inputs` lists original paths. Generated groups automatically include the sources of all products. List additional dependencies such as included headers here. Handwritten groups list all original inputs and omit `generation`.
- `configuration` identifies the observation setup, including inputs and data, observer, dependencies, build and execution settings. `required` lists distinct case keys covering the input, configuration and observable. `policy` identifies the comparison implementation and acceptance criteria. Pin both the expressions and their parameters.
- For generated code, `generation.toolchain` identifies the effective translator, parsers, formatter and environment. `generation.rules` contains rule IDs in order with the connector last. Include all transformations that can affect the group. The normalized plan returns the corresponding ordered ID and revision pairs.
- Each row of `generation.products` gives a `source` and an `output`. A frontend row adds a unique `request` ID and a `variant` identifying the frontend and effective options. Several variants can feed one output. A direct product omits both fields and owns a separate path. A generated group needs at least one frontend request. The union of product paths must equal the declared output set.

Use content identities derived from verified bytes or immutable records. Short labels in the example stand in for real identities. Paths follow the [inventory contract](contracts.md#2-source-inventory-and-progress). IDs are case-sensitive. The core never interprets an ID as a command.

## Selection and evidence keys

`changed` can contain any combination of `sources`, `rules` and `outputs` arrays. Every selector must be in use. Supply all changes. If a mapping or edge disappeared, or the extent of a change is uncertain, request a full plan. Only direct owners and their transitive consumers appear in the result. Unchanged prerequisites still contribute to identities. The entire graph must validate, including disconnected groups.

Process `waves` in order. Within a wave the groups are independent according to the supplied edges. Use `groups` for the normalized records. Keep the product order within each group. The planner sorts ready group names for repeatability and leaves the input untouched.

| Key | Included facts |
| --- | --- |
| `generation` | Group ID, original and expected output identities, prerequisite observation keys, ordered recipe and toolchain. Null for handwritten groups. |
| `observation` | Same content and prerequisite identities, generation key, configuration and required case set. |
| `verdict` | Observation key and policy identity. |

Keys use SHA-256 over versioned, sorted-key JSON with explicit stage names. Derive them through the API. A shared input change propagates through the entire dependency chain. A policy change alone preserves the observation key, so retained raw observations with verified run prerequisites can be compared again. No key proves that a program ran. Keep the original records and verify their association with the keys at collection time.
