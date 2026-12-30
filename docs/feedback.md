# Improve Port2Rust while porting

Use a release checkpoint to distribute shared improvements. Keep an active translation or verification run on its original pin. Continue independent work on that release during evaluation of the next one.

## Join once

Use the [development dependency](dependency.md) and the [shared skill](../skills/port2rust/SKILL.md). Choose a local project name and a trusted checkout with a `tools` directory. From the Port2Rust source directory run

```sh
python3 -IB sync_ports.py --register "$NAME" "$CHECKOUT"
```

The registry contains a local path per project, outside source control. By default it resides under the current user’s local data directory. Use a private `--registry` directory for a separate access scope. Register only projects authorized for the same workflow. Registration never searches for repositories, imports consumer code or grants permission to change a project.

For a new port, the first check reports `previous` as `new`. Use the release procedure below to create the declaration. Connect a real call site, remove any superseded implementation and link the shared skill from the project's porting guide. A declaration alone does not implement an integration.

## Return an improvement from any port

1. At the first reproducible bottleneck or discrepancy, capture the minimal input, expected result and affected operation. Attribute elapsed time to planning, translation, connection, builds or comparisons. Preserve the original conditions.
2. Search the shared implementation and the local adapter. Fix generic behavior once in Port2Rust with a focused regression. Keep language, build and scientific rules with the port. Bring only cleared, independently distributable material into the shared package. Use synthetic examples for restricted cases.
3. Combine related improvements at a natural checkpoint. Check the shared contracts and affected entry points. Preserve failures and numerical tolerances. Compare elapsed time for the same completed work when optimizing. Commit and publish verified changes through the authorized project workflow. Promote a tested release before distributing pins.

## Adopt the latest checked release

One agent coordinates a rollout. Work from the trusted source revision already verified on the stable branch. Confirm its identity through the project's release procedure. The script works on local files and does not determine branch or publication status.

```sh
python3 -IB sync_ports.py
python3 -IB sync_ports.py --check "$NAME"
```

Use the first command once per shared release. Use the second at the start of a consumer work session or when resuming a deferred update. The result includes the archive SHA-256, version, contract and local status per port. A documentation-only commit with unchanged library bytes leaves every matching pin current. A bootstrap change requires a separate compatibility review of the tool environment.

For each pending port, use the reported previous digest or `new`, the full reviewed release revision and the approved archive digest. Prepare the [tool environment](dependency.md) once for compatible consumers. In an available checkout with no conflicting edit to the declaration, run

```sh
python3 -IB sync_ports.py --prepare "$NAME" "$PREVIOUS" "$REVISION" "$PIN"
```

- `current` means the local declaration already matches. Check publication separately when finishing an update.
- `pending` identifies a missing or older pin. Several queued changes can move directly to the latest compatible stable release.
- `prepared` means a local declaration was created or updated. Review the diff and update version links or adapter calls where required. Run the affected consumer checks on this fixed candidate. Commit and publish each verified adoption through that project's authorized route. Confirm the published pin and return to the development branch.
- `review` isolates an unavailable checkout, unexpected declaration or conflicting update. Resolve it before changing that port. Preserve its previous working version. Continue other ports and unrelated work. A staged failure must be recorded separately or rolled back with its adapter before the next check.

A pending update does not block unrelated work. A review item returns exit 1, and malformed command arguments return 2. Check the individual results. Keep active jobs and their files unchanged. Reuse evidence only for unchanged identities and conditions. Update failed or missing stages in the next available allocation. Do not impose a full suite on every routine. Follow the consumer's required checks for changes to shared code.

There is no background polling, network access, publication or dependency installation in the sync command. Keep it outside generation, compiler and solver loops. Use each project's normal review and publishing controls. Never update an active environment in place when it conflicts with a new loader.
