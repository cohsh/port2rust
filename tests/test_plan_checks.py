"""A schedule must not count partial coverage or replace a verdict."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest

from plan_checks import plan_checks

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "maintenance" / "plan-checks.json"


def request(weights, checks, **extra):
    return dict(snapshot="build-1", cost_unit="review steps",
                units=[dict(id=k, lines=n, needs=list(items)) for k, n, items in weights],
                checks=[dict(id=k, cost=c, covers=list(items)) for k, c, items in checks], **extra)


class CheckPlans(unittest.TestCase):
    def test_example_cli(self):
        data = json.loads(EXAMPLE.read_text())
        report = plan_checks(data)
        self.assertEqual(report["batches"], [
            dict(checks=["edge", "paired"], cost=4, units=["assemble", "report"], lines=1500),
            dict(checks=["open"], cost=1, units=["reader"], lines=120)])
        self.assertEqual(report["review"], ["export"])
        self.assertEqual(report["waiting"], {"solver": ["restart"]})
        self.assertEqual(report["unused"], ["full"])
        raw = subprocess.check_output([sys.executable, "-IB", ROOT / "plan_checks.py", EXAMPLE])
        self.assertEqual(json.loads(raw), report)

    def test_shared_check_beats_two_separate_checks(self):
        data = request([("left", 12, "a"), ("right", 12, "b")],
                       [("a", 2, "a"), ("b", 2, "b"), ("ab", 3, "ab")])
        self.assertEqual(plan_checks(data)["batches"], [
            dict(checks=["ab"], cost=3, units=["left", "right"], lines=24)])

    def test_reprice_shared_work_and_count_each_file_once(self):
        data = request([("one", 60, "a"), ("two", 20, "ab"), ("three", 15, "c")],
                       [("first", 2, "a"), ("second", 1, "b"), ("third", 1, "c")])
        untouched = deepcopy(data)
        result = plan_checks(data)
        self.assertEqual(data, untouched)
        self.assertEqual([b["lines"] for b in result["batches"]], [60, 20, 15])
        self.assertEqual([b["cost"] for b in result["batches"]], [2, 1, 1])
        data["checks"].reverse()
        data["units"].reverse()
        self.assertEqual(plan_checks(data), result)

    def test_active_blocked_unknown_and_review_are_not_completions(self):
        data = request([("a", 99, "xy"), ("b", 900, "x"), ("c", 5, "z"), ("d", 1, "")],
                       [("live", 2, "x"), ("other", 1, "x")], active=["live"], blocked=["b"])
        result = plan_checks(data)
        self.assertEqual(result["batches"], [])
        self.assertEqual(result["waiting"], {"a": ["x"], "b": ["x"]})
        self.assertEqual(result["missing"], {"a": ["y"], "c": ["z"]})
        self.assertEqual(result["review"], ["d"])
        self.assertEqual(result["blocked"], ["b"])
        self.assertNotIn("passed", result)

    def test_high_impact_risk_first(self):
        data = request([("huge", 12000, "a"), ("critical", 1, "bc")],
                       [("a", 1, "a"), ("b", 2, "b"), ("c", 3, "c")], critical=["critical"])
        self.assertEqual(plan_checks(data)["batches"][0]["units"], ["critical"])

    def test_no_huge_partial_credit_or_float_rounding(self):
        data = request([("a", 2**64, "a"), ("b", 2**64 + 1, "b"), ("c", 2**90, "ax")],
                       [("a", 1, "a"), ("b", 1, "b")])
        report = plan_checks(data)
        self.assertEqual(report["missing"], {"c": ["x"]})
        self.assertEqual(report["batches"][0]["units"], ["b"])

    def test_drop_redundant_choice(self):
        data = request([("one", 20, "abc")], [("a", 1, "a"), ("all", 4, "abc")])
        self.assertEqual(plan_checks(data)["batches"][0]["checks"], ["all"])

    def test_invalid_snapshot(self):
        for data in (request([("u", True, "a")], []),
                     request([("u", 1, "aa")], []),
                     request([("u", 1, "a")], [("x", 0, "a")]),
                     request([("u", 1, "a")], [("x", 2, "b")]),
                     request([("u", 1, "a")], [("x", 2, "a"), ("x", 3, "a")]),
                     request([("u", 1, "a"), ("u", 2, "a")], []),
                     request([], [], critical=["unknown"]),
                     request([], [], active=["unknown"]),
                     request([], [], blocked=["unknown"]),
                     request([], [], passed=True)):
            with self.subTest(data=data), self.assertRaises(ValueError):
                plan_checks(data)
