# Measuring porting throughput

Use the elapsed time to obtain the same checked results. Count actual frontend requests, connector invocations and verification runs as well as accepted groups. A shorter run with missing cases, different output identities or relaxed tolerances is a regression.

## Time a correction cycle

Record submission, start and finish times separately. Report queue wait, compilation, reference execution, Rust execution and comparison time when those measurements are available. Overlapping tasks contribute to elapsed time only once. Use [the incremental driver's timings](regeneration.md) for orchestration stages and the project's scheduler records for time outside the job.

Compare the time to reproduce a discrepancy with a named input, then to recheck all previous failures, and finally to finish the required matrix. State the inputs and configurations for each measurement. A few long cases can dominate a retry even when most inputs are skipped. A smaller diagnostic run says nothing about the speed of a full verification.

Batch compatible work in one allocation when the wait dominates. Reuse checked builds and save independent case results as they finish. If one long case exceeds the available window, keep the completed observations and identify missing cases explicitly. Check their identities and coverage before reuse. Do not count an interrupted run as complete.

## Avoid losing a short run behind a long one

Measure the delay between a case finishing and its result reaching persistent storage. An ordered result iterator can hide every later completion behind its first unfinished case. Use [completion checkpoints](workflow.md#recover-an-interrupted-comparison) and keep the final report in registry order. Persist the artifacts needed to validate each result before discarding the case directory. A shared coverage total cannot identify the observations of an interrupted case.

If a build consumes the entire allocation, time the build separately and reuse its verified artifacts where possible. A faster solver can still lengthen the correction cycle if compilation dominates. Record each optimization level as a distinct configuration. For an interrupted numerical run, the last complete iteration with matching observations can help locate a difference. Keep the remaining steps unverified.

## Reproduce the comparison

The [benchmark](../benchmarks/pipeline.py) needs Python 3.10 or later, GCC, GNU Fortran and rustc. It builds small programs under the process temporary directory. Use a private build area with execution enabled. Use only a trusted baseline because the benchmark imports its Python package.

From the repository root, with `BASELINE_DIR` set to an empty directory outside the checkout, extract the earlier package and run the comparison.

```sh
git archive 9970f0a47ba0f31a4449a6c36d19b491caa497d3 LICENSE port2rust | tar -x -C "$BASELINE_DIR"
python3 -B -m benchmarks.pipeline "$BASELINE_DIR/port2rust" --workers 4
```

- **Sparse plan.** Select the owner of one changed rule from 10,000 independent generated groups. Both versions still validate the complete graph. The current planner computes keys only for affected groups and the prerequisites needed for those keys. Compare the entire returned plan on each of five runs.
- **Full workflow.** Use eight independent groups with distinct inputs. A fixed Rust fixture stands in for a frontend. Each group builds a C function linked to a Fortran caller and a separate Rust program, runs both and compares the binary64 words with zero tolerance and strict signed zeros. The declaration outcome is synthetic. The baseline uses its public plan, regeneration and assessment interfaces with the same verification adapter. The current driver uses one worker or four workers.
- **Shared build.** Use four workers for the same inputs. Prepare one pair of executables for the entire wave. All eight groups in this fixture use identical build inputs. Recheck the executable digests and run the original and Rust independently in a fresh working directory per case. The benchmark requires exactly one preparation call.
- **One changed rule.** Keep the prior evidence, change the rule identity of one group and require exactly that group to regenerate and verify. Give the earlier planner the exact selector. The current driver derives the work from the records. Both versions must retain the other seven groups.
- **Unchanged revision.** Resume the checked eight-group project five times. Require an empty execution list, current evidence and a passing report. This measures the cost of checking for pending work.

The build workloads alternate the order of implementations over four repetitions. The timer includes planning, snapshot checks, adapter work, independent execution and final assessment. It excludes initial fixture preparation, interpreter startup and scheduler wait. The benchmark compares all evidence and assessment results and checks the names and stages executed by the incremental driver.

These workloads measure orchestration, compilation and execution of synthetic examples. They do not measure a production translator, declaration analysis, the time spent writing a port or either scientific application. For a consumer, also measure the actual input selection, native plan export, generation, verification and inventory update with the same supported configurations. Keep failed attempts and the cost of rework visible.

## Partial regeneration across dependency levels

To measure how the [selected waves](planning.md#selection-and-evidence-keys) affect elapsed time, use a trusted 0.3.0 baseline with the same worker count. Set `BASELINE_DIR` to a fresh empty directory outside the checkout. This mode requires Python and GCC only.

```sh
git archive 34b3e3bb0a07be10b4d8e8cbd72469d2fadf1df7 LICENSE port2rust | tar -x -C "$BASELINE_DIR"
python3 -B -m benchmarks.pipeline "$BASELINE_DIR/port2rust" --selected-waves --workers 4
```

Seven unchanged prerequisites form a chain. Eight changed outputs occur at different depths in the full project. Each is independent of the other seven. One final group depends on all eight. Filtering the full schedule leaves nine waves. Scheduling the selected groups directly takes two.

The benchmark checks that both versions produce the same normalized groups and keys as the corresponding full plan. Each timed run regenerates nine groups and assesses their generation records. Each group preprocesses one C fixture and connects one fixed Rust product. The benchmark checks every callback count, output identity and generation record. It reports wave counts, four alternating wall-time samples per version and their medians. Repeat with `--workers 1` to measure the serial cost. No numerical verification runs in this workload.

On Linux x86-64 with Python 3.12.13 and GCC 8.5.0, the median of four runs was 69.8 ms in 0.3.0 and 69.5 ms in 0.3.1 with one worker. With four workers it was 69.2 ms and 34.6 ms respectively. Both versions executed all nine requests and nine connectors with identical results. The twofold improvement applies to this partial regeneration workload.

## Initial comparison with separate builds

The following medians compare the [baseline](https://github.com/cohsh/port2rust/commit/9970f0a47ba0f31a4449a6c36d19b491caa497d3) with the [incremental driver](https://github.com/cohsh/port2rust/commit/6f747adfce686a1fa3ba48edc53100b1584ca29f) on one Linux x86-64 CPU allocation with Python 3.12.14, GCC and GNU Fortran 8.5.0 and rustc 1.98.1. The programs used the compiler defaults with GCC as the Rust linker. All plans, evidence and verdicts matched for the compared workloads.

| Workload | Earlier API | One worker | Four workers |
| --- | ---: | ---: | ---: |
| Select one of 10,000 groups | 440.2 ms | 289.3 ms | Planning is serial |
| Build and verify eight groups | 2.297 s | 2.250 s | 0.667 s |
| Recheck one changed group | 276.5 ms | 276.3 ms | 275.1 ms |
| Resume without changes | Unmeasured | Unmeasured | 1.36 ms |

The first full baseline run took 11.76 s and was included in the median. The other three took 2.20 to 2.38 s. Four-worker runs took 0.62 to 1.02 s. Parallel work accounted for most of the improvement in the eight-group batch. The one-group workload showed little difference. On an unchanged project the driver performed no translation, connection, compilation or numerical comparison.

## Grouped verification

The extended benchmark checks executable identities in both modes. In the same run with the same four workers, the only change between the two columns was whether the adapter shared a build across compatible cases. The tool versions and comparison policy were the same as above.

| Workload | Separate builds | Shared build |
| --- | ---: | ---: |
| Eight groups, median of four runs | 629.0 ms | 300.1 ms |
| One changed group, median of four runs | 286.0 ms | 284.9 ms |

The eight-group workload used eight build pairs separately and one pair when grouped. Both modes still executed all eight original and candidate pairs. The full run took 623–635 ms separately and 298–304 ms when grouped. The resulting 2.10-fold speedup applies to this build-heavy fixture. A single changed group did not benefit appreciably. Different build configurations require separate artifacts.
