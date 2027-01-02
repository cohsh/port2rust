"""Evidence is invalidated by the plan, never by an adapter's freshness flag."""

from copy import deepcopy
import json
import unittest

from port2rust import assess, pending, plan
from test_planning import example


def passing_run(group):
    keys = group["keys"]
    return dict(observation=keys["observation"], verdict=keys["verdict"],
                observed=[[case, "pass"] for case in group["required"]], declarations="pass")


def passing_evidence(project):
    records = {}
    for name, group in plan(project)["groups"].items():
        records[name] = dict(verification=passing_run(group))
        if group["generation"]:
            records[name]["generation"] = dict(
                key=group["keys"]["generation"], completed=group["requests"], outputs=group["outputs"],
                success=True, written=False,
            )
    return records


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.project = example()
        self.records = passing_evidence(self.project)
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


class TriageTests(unittest.TestCase):
    def setUp(self):
        self.project = example()
        self.group = self.project["groups"][1]
        self.records = passing_evidence(self.project)
        del self.records["io"]
        self.run = self.records["field"]["verification"]
        self.run["observed"][0][1] = "fail"
        self.note = dict(key=self.work()["triage"]["review_keys"]["field"],
                         reproducer="scalar replay", first_difference="step 2, first component",
                         tried={"input order": "indices agree", "rounding mode": "same mode"},
                         next_check="compare the first update", resume_when="a new trace is available")

    def work(self, **settings):
        return pending(self.project, self.records, triage=settings)

    def test_deferral_survives_serialization_without_changing_acceptance(self):
        before = deepcopy(self.records)
        original = pending(self.project, self.records)
        self.assertEqual(self.work()["triage"]["order"], ["field", "io"])
        note = json.loads(json.dumps(self.note))
        result = self.work(deferred={"field": note})
        details = result.pop("triage")
        self.assertEqual(original, result)
        self.assertEqual(details["order"], ["io"])
        self.assertEqual(details["deferred"], ["field"])
        self.assertEqual(details["revisit"], {})
        self.assertFalse(result["ready"])
        self.assertEqual(result["review"], ["field"])
        self.assertEqual(result["blocked_by"], {"step": ["field"]})
        self.assertEqual(self.records, before)

    def test_reopen_on_new_information_and_reuse_existing_stage_decisions(self):
        notes = {"field": self.note}
        self.project["sources"]["io.c"] = "unrelated"
        self.run["observed"].reverse()
        self.assertEqual(self.work(deferred=notes)["triage"]["deferred"], ["field"])
        result = self.work(deferred=notes, signals={"field": "trace-2"})
        self.assertEqual(result["triage"]["revisit"], {"field": "changed"})
        self.assertIn("field", result["review"])
        self.run["results"] = {"scalar": "trace-3", "vector": "unchanged"}
        self.assertEqual(self.work(deferred=notes)["triage"]["revisit"], {"field": "changed"})
        del self.run["results"]
        self.group["policy"] = "changed"
        result = self.work(deferred=notes)
        self.assertEqual(result["triage"]["revisit"], {"field": "changed"})
        self.assertIn("recompare", result["runnable"]["field"])
        self.project["sources"]["field.c"] = "updated"
        self.assertEqual(self.work(deferred=notes)["runnable"]["field"], ["generate", "verify"])

    def test_critical_review_precedes_an_independent_runnable_group(self):
        self.project["groups"].pop(0)
        del self.records["step"]
        self.assertEqual(self.work()["triage"]["order"], ["io", "field"])
        self.assertEqual(self.work(critical=["field"])["triage"]["order"], ["field", "io"])

    def test_generation_failure_does_not_trigger_a_blind_retry(self):
        del self.records["field"]["verification"]
        self.records["field"]["generation"]["success"] = False
        note = dict(self.note, key=self.work()["triage"]["review_keys"]["field"])
        result = self.work(deferred={"field": note})
        self.assertEqual(result["triage"]["order"], ["io"])
        self.assertEqual(result["review"], ["field"])
        self.assertEqual(result["blocked_by"], {"step": ["field"]})

    def test_diamond_counts_each_caller_once_and_propagates_criticality(self):
        base = self.project["groups"][0]
        self.project["groups"].extend((
            dict(base, id="peer", outputs={"peer.rs": "v1"}),
            dict(base, id="join", depends=["step", "peer"], outputs={"join.rs": "v1"}),
        ))
        notes = {"field": self.note}
        impact = self.work(deferred=notes)["triage"]
        self.assertEqual(impact["affected"], {"field": 3, "io": 0})
        self.assertEqual(impact["revisit"], {"field": "changed"})
        self.note["key"] = impact["review_keys"]["field"]
        self.project["groups"].reverse()
        result = self.work(deferred=notes, critical=["join"])["triage"]
        self.assertEqual(result["urgent"], ["field"])
        self.assertEqual(result["revisit"], {"field": "critical"})
        self.assertEqual(result["order"], ["field", "io"])

    def test_no_other_work_returns_one_issue_to_review(self):
        io = passing_run(plan(self.project)["groups"]["io"])
        self.records["io"] = dict(verification=io)
        io["observed"][0][1] = "fail"
        other = dict(self.note, key=self.work()["triage"]["review_keys"]["io"])
        result = self.work(deferred={"field": self.note, "io": other})
        self.assertEqual(result["runnable"], {})
        self.assertEqual(result["triage"]["deferred"], ["io"])
        self.assertEqual(result["triage"]["revisit"], {"field": "no_other_work"})
        self.assertEqual(result["triage"]["order"], ["field"])

    def test_ready_groups_do_not_reopen_from_old_notes(self):
        self.run["observed"][0][1] = "pass"
        self.records["io"] = dict(verification=passing_run(plan(self.project)["groups"]["io"]))
        result = self.work(deferred={"field": self.note})
        self.assertTrue(result["ready"])
        self.assertEqual(result["triage"]["order"], [])
        self.assertEqual(result["triage"]["revisit"], {})

    def test_reject_ambiguous_or_incomplete_notes(self):
        for setting in (dict(critical=["unknown"]), dict(critical=["field", "field"]),
                        dict(signals={"field": ""}), dict(deferred=[]), dict(waive=True)):
            with self.subTest(setting=setting), self.assertRaises(ValueError):
                self.work(**setting)
        for note in ({}, dict(self.note, first_difference=" "), dict(self.note, tried={}),
                     dict(self.note, tried={"input": ""}), dict(self.note, passed=True)):
            with self.subTest(note=note), self.assertRaises(ValueError):
                self.work(deferred={"field": note})
