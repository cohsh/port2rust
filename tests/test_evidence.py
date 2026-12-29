"""Evidence is invalidated by the plan, never by an adapter's freshness flag."""

import unittest

from port2rust import assess, plan
from test_planning import example


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.project = example()
        self.records = {}
        for name, group in plan(self.project)["groups"].items():
            keys = group["keys"]
            run = dict(observation=keys["observation"], verdict=keys["verdict"],
                       observed=[[case, "pass"] for case in group["required"]], declarations="pass")
            self.records[name] = dict(verification=run)
            if group["generation"]:
                self.records[name]["generation"] = dict(
                    key=keys["generation"], completed=group["requests"], outputs=group["outputs"],
                    success=True, written=False,
                )
        self.generation = self.records["field"]["generation"]
        self.run = self.records["field"]["verification"]

    def report(self):
        return assess(self.project, self.records)["groups"]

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
