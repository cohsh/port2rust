"""Exercise the published data contracts and edge cases through the public API."""

import json
import math
from pathlib import Path
import unittest

from port2rust import Rule, check_bindings, compare_f64, evaluate, summarize
from port2rust.cli import dispatch

ROOT = Path(__file__).resolve().parents[1]


def suite(name):
    data = json.loads((ROOT / "contracts" / (name + ".json")).read_bytes())
    if data["version"] != 1 or not data["cases"]:
        raise ValueError("Unknown or empty contract")
    return data


def vector_test(command, inputs, expected):
    def test(self):
        if expected == "invalid" or isinstance(expected, dict) and expected.get("status") == "invalid":
            with self.assertRaises(ValueError):
                dispatch(command, inputs)
        else:
            actual, _ = dispatch(command, inputs)
            self.assertEqual(actual, expected)

    return test


class Contracts(unittest.TestCase):
    pass


def register():
    for name in ("binary64", "inventory", "bindings", "arity", "workflow"):
        data = suite(name)
        for case in data["cases"]:
            method = "test_" + name + "_" + case["id"].replace("-", "_")
            if hasattr(Contracts, method):
                raise ValueError("Repeated case ID")
            inputs = {k: v for k, v in case.items() if k not in ("expected", "id")}
            if "base" in data:
                inputs = {**data["base"], **case["replace"]}
            command = "compare" if name == "binary64" else name
            setattr(Contracts, method, vector_test(command, inputs, case["expected"]))


register()


class BoundaryTests(unittest.TestCase):
    def test_word_validation(self):
        rule = Rule("scaled", tolerance=0)
        for item in (1 << 64, True, -1, 1.5, "0", None):
            with self.subTest(item=item), self.assertRaises(ValueError):
                compare_f64(0, item, rule=rule, exact_zero=False)
        with self.assertRaises(ValueError):
            compare_f64(0, 0, rule=rule, exact_zero=1)

    def test_rule_validation(self):
        for item in (math.nan, math.inf, -1, 10**400, False, "1", None):
            with self.assertRaises(ValueError):
                Rule("absolute_relative", atol=item, rtol=1)

    def test_finite_boundaries(self):
        rule = Rule("scaled", tolerance=0.0)
        self.assertTrue(compare_f64(0, 0, rule=rule, exact_zero=True).passed)
        result = compare_f64(0, 1, rule=rule, exact_zero=False)
        self.assertFalse(result.passed)
        self.assertEqual(result.error, math.ulp(0.0))

    def test_paths(self):
        for path in ("", "/a", "a/./b", "a//b", "a/", "C:/a", "dir\\a", "a/../b"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                summarize([{"path": path, "content": "v1"}], [])

    def test_repeated_rust_path(self):
        unit = dict(path="a.c", content="v1")
        with self.assertRaises(ValueError):
            summarize([unit], [dict(unit, rust=["a.rs", "a.rs"], extent="complete", checked="unit")])

    def test_invalid_late_exception(self):
        decl = dict(id="one", category="local", spelling="size")
        with self.assertRaises(ValueError):
            check_bindings([decl], [decl, dict(decl, exception="other")], approved=[])

    def test_generated_group_requires_outputs(self):
        group = suite("workflow")["base"]
        self.assertFalse(evaluate({**group, "outputs": {}, "expected_outputs": {}})["eligible"])
        with self.assertRaises(ValueError):
            evaluate({**group, "current_run": "true"})
