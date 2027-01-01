"""Select diagnostic work without granting verification credit."""

import json
from pathlib import Path
import unittest

from port2rust import evaluate, select_cases, select_targets, summarize_cases


class SelectionTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        self.example = json.loads((root / "examples/select-cases.json").read_bytes())
        self.required = self.example["required"]
        self.retry = self.example["retry"]

    def test_case_summary_keeps_the_denominator_and_each_raw_outcome(self):
        root = Path(__file__).resolve().parents[1]
        record = json.loads((root / "examples/summarize-cases.json").read_bytes())
        result = summarize_cases(**record)
        self.assertFalse(result["passed"])
        self.assertEqual(result["total"], 3)
        self.assertEqual(result["matched"], ["regular"])
        self.assertEqual(result["undefined"], ["missing-radius"])
        self.assertEqual(result["failed"], ["missing-radius", "iteration"])
        self.assertEqual(result["unresolved"], result["failed"])
        self.assertEqual([(item["configuration"], item["outcome"]) for item in result["boundaries"]],
                         [("scalar", "pass"), ("optimized", "fail")])
        self.assertEqual(select_cases(record["cases"], retry=record)["cases"], result["unresolved"])

    def test_a_safe_stop_never_confirms_an_undefined_value(self):
        detail = dict(undefined="unset output", evidence="producer:4", checks={"safe stop": "pass"})
        key = ("debug", "first")
        for outcome in ("pass", "undefined", "fail"):
            record = dict(cases=["a"], configurations=[key], runs=[(key, [("a", outcome, detail)])])
            summary = summarize_cases(**record)
            self.assertFalse(summary["passed"])
            self.assertEqual(summary["matched"], [])
            self.assertEqual(summary["failed"], ["a"] if outcome == "fail" else [])
            self.assertEqual(select_cases(["a"], interrupted=record)["cases"], ["a"])
        detail["checks"]["safe stop"] = "fail"
        summary = summarize_cases(["a"], [key], [(key, [("a", "pass", detail)])])
        self.assertEqual(summary["failed"], ["a"])

    def test_only_a_complete_primary_matrix_can_pass(self):
        record = dict(cases=["a"], configurations=["one"], runs=[["one", [["a", "pass"]]]])
        self.assertTrue(summarize_cases(**record)["passed"])
        for scope in (dict(reference_kind="alternate"), dict(reference_kind="modified"), dict(focused=True)):
            result = summarize_cases(**record, **scope)
            self.assertEqual(result["matched"], ["a"])
            self.assertFalse(result["passed"])
        for change in (dict(runs=[]), dict(runs=record["runs"] * 2), dict(focused=0), dict(reference_kind="")):
            with self.assertRaises(ValueError):
                summarize_cases(**(record | change))

    def test_undefined_requires_an_explicit_boundary_and_evidence(self):
        detail = dict(undefined="unset output", evidence="writer:8", checks={})
        for extra in ([], [None], [{}], [dict(detail, evidence=" ")], [dict(detail, undefined="")],
                      [dict(detail, checks={"safe stop": True})], [dict(detail, checks={"read": "skip"})],
                      [dict(detail, waive=True)], [detail, detail]):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                summarize_cases(["a"], [1], [(1, [("a", "undefined", *extra)])])

    def test_names_follow_the_registry(self):
        self.assertEqual(select_cases(self.required), dict(cases=self.required, focused=False))
        self.assertEqual(select_cases(self.required, only=["batch", "empty"]),
                         dict(cases=["empty", "batch"], focused=True))
        for names in ([], ["absent"], ["empty", "empty"], "single", [True]):
            with self.subTest(names=names), self.assertRaises(ValueError):
                select_cases(self.required, only=names)
        with self.assertRaises(ValueError):
            select_cases(**self.example, only=["batch"])
        for required in ([], ["a", "a"], ["a", " "], {"x": 1}):
            with self.subTest(required=required), self.assertRaises(ValueError):
                select_cases(required)

    def test_union_includes_failures_unique_to_one_configuration(self):
        expected = dict(cases=["empty", "batch"], focused=True)
        self.assertEqual(select_cases(**self.example), expected)
        self.retry["runs"].reverse()
        self.assertEqual(select_cases(**self.example), expected)
        configuration = ("profile", "options")
        subset = dict(cases=["single"], configurations=[configuration],
                      runs=[(configuration, [("single", "fail")])])
        self.assertEqual(select_cases(self.required, retry=subset)["cases"], ["single"])

    def test_interruption_retries_missing_and_failed_cases_in_registry_order(self):
        record = dict(self.retry, runs=[
            ["second", [["batch", "pass"], ["single", "pass"]]],
            ["first", [["single", "pass"], ["batch", "fail"], ["empty", "pass"]]],
        ])
        self.assertEqual(select_cases(self.required, interrupted=record),
                         dict(cases=["empty", "batch"], focused=True))
        with self.assertRaisesRegex(ValueError, "Incomplete case"):
            select_cases(self.required, retry=record)
        for runs in ([], record["runs"][:1], [["first", []], ["second", []]]):
            self.assertEqual(select_cases(self.required, interrupted=dict(record, runs=runs)),
                             dict(cases=self.required, focused=True))

    def test_interruption_rejects_ambiguous_observations(self):
        first, second = self.retry["runs"]
        for change in (dict(cases=["empty"]), dict(configurations=[]),
                       dict(configurations=["first", "first"]), dict(runs=[first, first]),
                       dict(runs=[["other", []]]), dict(runs=[["first", [["other", "pass"]]]]),
                       dict(runs=[["second", second[1] * 2]])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                select_cases(self.required, interrupted={**self.retry, **change})
        with self.assertRaises(ValueError):
            select_cases(**self.example, interrupted=self.retry)

    def test_invalid_previous_comparison_is_never_a_full_run(self):
        first, second = self.retry["runs"]
        rows = first[1]
        for change in (
            dict(configurations=[]), dict(configurations=["first", "first"]),
            dict(runs=[first]), dict(runs=[first, first]), dict(runs=[first, second, second]),
            dict(runs=[("other", rows), second]), dict(runs=[(True, rows), second]),
            dict(runs=[("first", rows[:-1]), second]), dict(runs=[("first", rows + rows), second]),
            dict(runs=[("first", [("empty", False), *rows[:-1]]), second]),
            dict(runs=[("first", [("foreign", "pass"), *rows[:-1]]), second]),
            dict(runs=[["first"], second]), dict(cases=["empty", "empty"]),
            dict(cases=["absent"]), dict(diagnostics=[]),
            dict(configurations=["one"], cases=["empty"], runs=[("one", [("empty", "pass")])]),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                select_cases(self.required, retry={**self.retry, **change})

    def test_build_union_keeps_the_execution_chain(self):
        chain = ["read", "convert", "read"]
        self.assertEqual(select_targets(["other", "convert", "read"], iter(chain)), ["convert", "read"])
        self.assertEqual(chain, ["read", "convert", "read"])
        for bad in ([], ["unknown"], ["read", "unknown"], "read"):
            with self.assertRaises(ValueError):
                select_targets(["read"], bad)

    def test_selecting_every_name_explicitly_still_needs_an_acceptance_run(self):
        plan = select_cases(self.required, only=self.required)
        group = dict(mode="handwritten", requests=[], completed=[], outputs={}, expected_outputs={},
                     required=self.required, declarations="pass", current_run=True,
                     observed=[[name, "pass"] for name in plan["cases"]])
        self.assertTrue(evaluate(group)["eligible"])
        self.assertEqual(evaluate(dict(group, focused=plan["focused"]))["comparison"], "incomplete")
        with self.assertRaises(ValueError):
            evaluate(dict(group, focused=1))
