"""Measure a repeatable synthetic workflow against a trusted previous package."""

import argparse
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

import port2rust as current

# Independent reference executable. C and Fortran communicate through the C ABI.
C = b"""double scale_value(double x) { return x * 0.25; }
"""
FORTRAN = b"""program probe
  use iso_c_binding
  implicit none
  interface
    function scale_value(x) bind(c) result(y)
      import c_double
      real(c_double), value :: x
      real(c_double) :: y
    end function
  end interface
  real(c_double) :: value
  read (*,*) value
  value = scale_value(value) + 1.0_c_double
  print '(Z16.16)', transfer(value, 0_c_int64_t)
end program
"""
# A fixed translation fixture isolates orchestration and actual build/run costs.
RUST = b"""fn scale_value(x: f64) -> f64 { x * 0.25 }
fn main() {
    let value: f64 = std::env::args().nth(1).unwrap().parse().unwrap();
    println!("{:016x}", (scale_value(value) + 1.0).to_bits());
}
"""


def digest(data):
    return sha256(data).hexdigest()


class Probe:
    def __init__(self, size):
        groups, sources, rules = [], {}, {}
        for i in range(size):
            name = f"g{i}"
            source, caller, output = f"{name}/scale.c", f"{name}/probe.f90", f"{name}/main.rs"
            sources.update({source: digest(C), caller: digest(FORTRAN)})
            rules[name] = "fixture-1"
            product = dict(source=source, output=output, request="scale", variant="default")
            groups.append(dict(
                id=name, depends=[], inputs=[caller], outputs={output: digest(RUST)},
                generation=dict(toolchain="fixture", rules=[name], products=[product]),
                configuration=f"input-{i}", policy="exact", required=["scalar"],
            ))
        self.project = dict(groups=groups, sources=sources, rules=rules)

    def snapshot(self):
        return deepcopy(self.project)

    def translate(self, name, product):
        return RUST

    def connect(self, name, recipe, raw):
        return {recipe["products"][0]["output"]: raw["scale"]}

    def verify(self, name, group, *, reuse_observation):
        if reuse_observation:
            raise ValueError("No retained observations in this workload")
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for path, data in (("scale.c", C), ("probe.f90", FORTRAN), ("main.rs", RUST)):
                (root / path).write_bytes(data)

            def run(*cmd, data=None):
                return subprocess.check_output(cmd, cwd=root, input=data)

            run("gcc", "-c", "scale.c")
            run("gfortran", "probe.f90", "scale.o", "-o", "original")
            run("rustc", "-C", "linker=gcc", "main.rs", "-o", "candidate")
            value = str(int(name[1:]) + 1)
            left = int(run("./original", data=(value + "\n").encode()), 16)
            right = int(run("./candidate", value), 16)
        comparison = current.compare_f64(left, right, rule=current.Rule("scaled", tolerance=0),
                                         exact_zero=True)
        keys = group["keys"]
        return dict(observation=keys["observation"], verdict=keys["verdict"], declarations="pass",
                    observed=[["scalar", "pass" if comparison.passed else "fail"]])


def earlier(package, project, adapter, existing, change):
    """The predecessor's public calls, with the same known change and full assessment."""
    records = deepcopy(existing)
    groups = package.plan(project, changed=change)["groups"]
    records.update(package.regenerate(project, adapter, changed=change))
    for name, group in groups.items():
        records[name]["verification"] = adapter.verify(name, group, reuse_observation=False)
    return records, package.assess(project, records)


def measure(label, methods, repetitions):
    samples = {key: [] for key in methods}
    expected = None
    for index in range(repetitions):
        for key in (reversed(methods) if index % 2 else methods):
            start = perf_counter()
            result = methods[key]()
            samples[key].append(perf_counter() - start)
            if expected is None:
                expected = result
            if result != expected:
                raise ValueError(f"Different result for {label} in {key}")
    print(json.dumps(dict(workload=label, seconds=samples,
                          medians={k: median(v) for k, v in samples.items()})), flush=True)
    return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="Trusted previous port2rust package directory")
    parser.add_argument("--workers", type=int, required=True)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("previous", args.baseline / "__init__.py")
    previous = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = previous
    spec.loader.exec_module(previous)

    large = Probe(10000).project
    change = {"rules": ["g0"]}
    measure("plan one of 10000", {
        "previous": lambda: previous.plan(large, changed=change),
        "current": lambda: current.plan(large, changed=change),
    }, 5)

    adapter = Probe(8)
    project = adapter.snapshot()

    def execute(workers):
        result = current.advance(project, records, adapter, workers=workers)
        if not result["report"]["ready"] or result["executed"] != expected_stages:
            raise ValueError("Unexpected work or numerical mismatch")
        return result["evidence"], result["report"]

    records = {}
    for label, scope in (("full", None), ("one rule", change)):
        names = ["g0"] if scope else [f"g{i}" for i in range(8)]
        expected_stages = {name: ["generate", "verify"] for name in names}
        if scope:
            adapter.project["rules"]["g0"] = "fixture-2"
            project = adapter.snapshot()
        records, _ = measure(label, {
            "previous": lambda: earlier(previous, project, adapter, records, scope),
            "serial": lambda: execute(1),
            "parallel": lambda: execute(args.workers),
        }, 4)
    expected_stages = {}
    measure("unchanged", {"resume": lambda: execute(args.workers)}, 5)


if __name__ == "__main__":
    main()
