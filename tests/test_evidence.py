"""Evidence is invalidated by the plan, never by an adapter's freshness flag."""

import unittest

from port2rust import assess, pending, plan
from test_planning import example


def passing_run(group):
    keys = group["keys"]
    return dict(observation=keys["observation"], verdict=keys["verdict"],
                observed=[[case, "pass"] for case in group["required"]], declarations="pass")


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.project = example()
        self.records = {}
        for name, group in plan(self.project)["groups"].items():
            self.records[name] = dict(verification=passing_run(group))
            if group["generation"]:
                self.records[name]["generation"] = dict(
                    key=group["keys"]["generation"], completed=group["requests"], outputs=group["outputs"],
                    success=True, written=False,
                )
        self.generation = self.records["field"]["generation"]
        self.run = self.records["field"]["verification"]

    def report(self):
        return assess(self.project, self.records)["groups"]

    def test_reference_boundaries_keep_independent_work_ready(self):
        case = self.run["observed"][0]
        case.append(dict(undefined="unwritten radius", evidence="read:19", checks={"safe stop": "pass"}))
        rows = self.report()
        self.assertEqual(rows["field"]["comparison"], "incomplete")
        self.assertEqual(rows["field"]["cases"]["boundaries"][0]["case"], case[0])
        self.assertEqual(rows["step"]["blocked_by"], ["field"])
        self.assertTrue(rows["io"]["ready"])
        self.assertIn("field", pending(self.project, self.records)["review"])
        case[2]["checks"]["safe stop"] = "fail"
        self.assertEqual(self.report()["field"]["comparison"], "fail")

    def test_nonprimary_evidence_cannot_make_a_group_ready(self):
        for kind in ("alternate", "modified"):
            self.run["reference_kind"] = kind
            self.assertFalse(self.report()["field"]["ready"])

    def test_dependencies(self):
        self.assertTrue(assess(self.project, self.records)["ready"])
        self.run["observed"][0][1] = "fail"
        rows = self.report()
        self.assertEqual(rows["field"]["comparison"], "fail")
        self.assertTrue(rows["step"]["eligible"])
        self.assertFalse(rows["step"]["ready"])
        self.assertEqual(rows["step"]["blocked_by"], ["field"])
        self.assertTrue(rows["io"]["ready"])

    def test_clean_regeneration_required(self):
        for key, value, expected in (
            ("success", False, "incomplete"), ("written", True, "incomplete"),
            ("completed", ["vector", "scalar"], "incomplete"),
            ("outputs", {"src/field.rs": "c3"}, "incomplete"),
            ("outputs", {"src/field.rs": "c3", "src/limits.rs": "wrong"}, "different"),
            ("key", "old", "incomplete"),
        ):
            with self.subTest(key=key, value=value):
                self.records["field"]["generation"] = {**self.generation, key: value}
                row = self.report()["field"]
                self.assertEqual(row["reproduction"], expected)
                self.assertEqual(row["comparison"], "pass")
                self.assertFalse(row["eligible"])

    def test_focused_attempt_keeps_independent_groups_ready(self):
        self.run["focused"] = True
        rows = self.report()
        self.assertFalse(rows["field"]["eligible"])
        self.assertEqual(rows["step"]["blocked_by"], ["field"])
        self.assertTrue(rows["io"]["ready"])
        self.assertFalse(pending(self.project, self.records)["ready"])

    def test_observations_and_declarations(self):
        self.run["declarations"] = "fail"
        self.assertFalse(self.report()["field"]["eligible"])
        self.run["declarations"] = "pass"
        self.run["observed"][1][0] = "scalar"
        row = self.report()["field"]
        self.assertEqual(row["comparison"], "incomplete")
        self.assertEqual(row["cases"]["missing"], ["vector"])
        self.assertEqual(row["cases"]["repeated"], ["scalar"])
        del self.records["field"]
        self.assertFalse(self.report()["step"]["ready"])
        self.assertFalse(assess(self.project, {})["ready"])

    def test_only_verdict_stale(self):
        self.project["groups"][1]["policy"] = "updated"
        row = self.report()["field"]
        self.assertEqual(row["stale"], ["verdict"])
        self.assertEqual(row["comparison"], "incomplete")
        self.assertEqual(row["reproduction"], "match")

    def test_source_changes_invalidate_consumers(self):
        self.project["sources"]["limits.h"] = "new"
        rows = self.report()
        self.assertEqual(rows["field"]["stale"], ["generation", "observation", "verdict"])
        self.assertEqual(rows["step"]["stale"], ["observation", "verdict"])
        self.assertTrue(rows["io"]["ready"])

    def test_invalid_evidence(self):
        for records in ({"unknown": {}}, {"step": {"generation": self.generation}},
                        {"field": {"generation": dict(self.generation, written=0)}},
                        {"step": {"verification": dict(self.run, current_run=True)}}):
            with self.subTest(records=records), self.assertRaises(ValueError):
                assess(self.project, records)

    def test_work_selection(self):
        def work():
            return pending(self.project, self.records)

        self.assertTrue(work()["ready"])
        self.project["groups"][1]["policy"] = "new"
        self.assertEqual(work()["runnable"], {"field": ["recompare"]})
        self.project["groups"][1]["configuration"] = "new"
        self.assertEqual(work()["runnable"], {"field": ["verify"]})
        self.project["rules"]["join"] = "new"
        self.assertEqual(work()["runnable"], {"field": ["generate", "verify"]})
        self.assertEqual(work()["blocked_by"], {"step": ["field"]})

    def test_review_failed_attempts_without_losing_other_work(self):
        self.run["observed"][0][1] = "fail"
        del self.records["io"]
        self.assertEqual(pending(self.project, self.records),
                         dict(ready=False, runnable={"io": ["verify"]}, review=["field"],
                              blocked_by={"step": ["field"]}))

    def test_written_outputs_require_a_clean_comparison(self):
        self.generation["written"] = True
        work = pending(self.project, self.records)
        self.assertEqual(work["runnable"], {"field": ["generate"]})
        self.generation["success"] = False
        self.assertEqual(pending(self.project, self.records)["review"], ["field"])
