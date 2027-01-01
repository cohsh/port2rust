"""Reference identities and strict comparison of independent saved attempts."""

from copy import deepcopy
import unittest

from port2rust import assess, compare_runs, plan, reference_reuse
from test_evidence import passing_run
from test_planning import example


def save(project):
    evidence = {}
    for name, group in plan(project)["groups"].items():
        run = passing_run(group)
        run["results"] = {case: "observation-" + case for case in group["required"]}
        evidence[name] = dict(verification=run)
    return dict(project=project, evidence=evidence)


class SavedRunTests(unittest.TestCase):
    def setUp(self):
        self.project = example()
        step, field, io = self.project["groups"]
        del field["generation"]
        field["inputs"] = ["field.c", "limits.h"]
        for row in (step, field, io):
            row["reference"] = dict(build="compiler-1", run="inputs-1")
        self.base = save(deepcopy(self.project))
        self.field = field
        self.keys = plan(self.project)["groups"]["field"]["keys"]
        self.receipt = dict(build=self.keys["reference_build"], binary="executable",
                            observation=self.keys["reference_observation"],
                            outputs={"scalar": "o1", "vector": "o2"})

    def reuse(self, **changes):
        group = plan(self.project)["groups"]["field"]
        args = dict(binary="executable", observations=deepcopy(self.receipt["outputs"]))
        args.update(changes)
        return reference_reuse(group, self.receipt, **args)

    def test_original_can_survive_rust_change(self):
        self.field["outputs"]["src/field.rs"] = "revised"
        self.assertEqual(self.reuse(), "observations")
        self.assertFalse(assess(self.project, self.base["evidence"])["ready"])
        self.assertTrue(compare_runs(self.base, save(self.project))["ready"])
        self.assertEqual(self.reuse(binary="different"), "none")
        self.assertEqual(self.reuse(observations={"scalar": "o1"}), "build")
        self.assertEqual(self.reuse(observations={"scalar": "o1", "vector": "wrong"}), "build")

    def test_original_invalidation(self):
        self.field["required"].reverse()
        self.assertEqual(self.reuse(), "build")
        self.field["required"].reverse()
        self.field["reference"]["run"] = "another-input"
        self.assertEqual(self.reuse(), "build")
        self.field["reference"]["build"] = "another-compiler"
        self.assertEqual(self.reuse(), "none")

    def test_upstream_change_reaches_callers(self):
        self.project["sources"]["limits.h"] = "new"
        self.assertEqual(self.reuse(), "none")
        pair = compare_runs(self.base, save(self.project))
        self.assertFalse(pair["ready"])
        self.assertEqual(pair["groups"]["field"]["status"], "incomparable")
        self.assertEqual(pair["groups"]["step"]["status"], "incomparable")
        self.assertEqual(pair["groups"]["io"]["status"], "unchanged")

    def test_changed_numeric_records_and_matching_failures(self):
        candidate = save(self.project)
        run = candidate["evidence"]["field"]["verification"]
        run["results"]["vector"] = "new"
        changed = compare_runs(self.base, candidate)
        self.assertFalse(changed["ready"])
        self.assertEqual(changed["groups"]["field"], dict(status="changed", changed_cases=["vector"]))
        run["observed"][0][1] = "fail"
        same = compare_runs(candidate, candidate)
        self.assertEqual(same["groups"]["field"]["status"], "unchanged_failure")
        self.assertFalse(same["ready"])

    def test_focused_records_cannot_certify_identical_results(self):
        current = save(self.project)
        current["evidence"]["field"]["verification"]["focused"] = True
        result = compare_runs(self.base, current)
        self.assertFalse(result["ready"])
        self.assertEqual(result["groups"]["field"]["status"], "incomparable")

    def test_identical_undefined_results_are_incomparable(self):
        run = self.base["evidence"]["field"]["verification"]
        row = run["observed"][0]
        row.append(dict(undefined="missing result", evidence="source:12", checks={}))
        for status in ("pass", "fail", "undefined"):
            row[1] = status
            result = compare_runs(self.base, self.base)
            self.assertEqual(result["groups"]["field"]["status"], "incomparable")
            self.assertFalse(result["ready"])

    def test_missing_or_incompatible_records(self):
        candidate = save(self.project)
        del candidate["evidence"]["field"]["verification"]["results"]
        self.project["groups"].pop()
        del candidate["evidence"]["io"]
        self.project["groups"][0]["policy"] = "changed"
        pair = compare_runs(self.base, candidate)
        self.assertEqual({row["status"] for row in pair["groups"].values()}, {"incomparable"})
        self.assertFalse(pair["ready"])

    def test_reject_partial_result_identities(self):
        candidate = save(self.project)
        del candidate["evidence"]["field"]["verification"]["results"]["scalar"]
        with self.assertRaises(ValueError):
            compare_runs(self.base, candidate)
